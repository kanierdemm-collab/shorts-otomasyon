#!/usr/bin/env python3
"""Bitmiş videoyu yayın kuyruğuna ekler.

Kullanım:  python3 pipeline/enqueue.py <proje>
Girdi : <proje>/out/*.mp4  +  <proje>/meta.json:
        {"title": "...", "description": "...", "tags": ["..."], "ig_caption": "...", "topic": "...", "facts": "documented|disputed|legend"}
Yapılanlar:
  1) MP4 + kuyruk kaydı geçici `claude/inbox-<id>` dalına push edilir
  2) .github/workflows/ingest.yml MP4'ü GitHub Release'e yükler (Instagram videoyu bu herkese açık bağlantıdan alır),
     queue/<id>.json dosyasını main'e yazar ve geçici dalı siler
  3) .github/workflows/publish.yml sıradaki yayın saatinde yayınlar
"""
import datetime, glob, json, os, re, shutil, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sh(*cmd, **kw):
    return subprocess.run(cmd, check=True, text=True, capture_output=True, cwd=ROOT, **kw).stdout.strip()


def repo_name():
    url = sh("git", "remote", "get-url", "origin")
    m = re.search(r"github\.com[/:]([^/]+/[^/.]+?)(?:\.git)?/?$", url)
    if not m:
        sys.exit("GitHub deposu bulunamadı: " + url)
    return m.group(1)


def slugify(s):
    tr = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    return re.sub(r"[^a-z0-9]+", "-", s.translate(tr).lower()).strip("-")[:40] or "video"


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    proj = os.path.abspath(sys.argv[1])
    meta = json.load(open(os.path.join(proj, "meta.json"), encoding="utf-8"))
    for k in ("title", "description", "tags", "ig_caption", "topic"):
        if not meta.get(k):
            sys.exit(f"meta.json eksik alan: {k}")
    if len(meta["title"]) > 100:
        sys.exit("YouTube başlığı 100 karakteri geçemez")
    if len(meta["ig_caption"]) > 2200:
        sys.exit("Instagram açıklaması 2200 karakteri geçemez")
    mp4s = sorted(glob.glob(os.path.join(proj, "out", "*.mp4")), key=os.path.getmtime)
    if not mp4s:
        sys.exit("out/ içinde MP4 yok: önce finish.py çalıştır")
    mp4 = mp4s[-1]
    vid = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None).strftime("%Y%m%d-%H%M%S") + "-" + slugify(meta["title"])
    tag = "v-" + vid
    repo = repo_name()
    asset_name = "video.mp4"
    url = f"https://github.com/{repo}/releases/download/{tag}/{asset_name}"
    dur = None
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp4],
                             capture_output=True, text=True).stdout.strip()
        dur = round(float(out), 2)
    except Exception:
        pass
    item = {
        "id": vid, "created_utc": datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds") + "Z",
        "title": meta["title"], "description": meta["description"], "tags": meta["tags"],
        "ig_caption": meta["ig_caption"], "topic": meta["topic"], "facts": meta.get("facts", ""),
        "duration_sec": dur, "release_tag": tag, "video_url": url,
        "youtube": {"status": "pending", "attempts": 0},
        "instagram": {"status": "pending", "attempts": 0},
    }
    # Bulut oturumları Release oluşturamaz: video geçici bir inbox/ dalına push edilir,
    # .github/workflows/ingest.yml onu Release'e taşır, queue/ dosyasını main'e yazar ve dalı siler.
    branch = f"claude/inbox-{vid}"
    wt = os.path.join("/tmp", "inbox-" + vid)
    sh("git", "fetch", "origin", "+main:refs/remotes/origin/main")
    sh("git", "worktree", "add", "-b", branch, wt, "origin/main")
    try:
        d = os.path.join(wt, "inbox", vid); os.makedirs(d, exist_ok=True)
        shutil.copy(mp4, os.path.join(d, asset_name))
        json.dump(item, open(os.path.join(d, "item.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        subprocess.run(["git", "add", "inbox"], cwd=wt, check=True)
        subprocess.run(["git", "-c", "user.name=shorts-bot", "-c", "user.email=shorts-bot@users.noreply.github.com",
                        "commit", "-qm", f"Gelen video: {meta['title']}"], cwd=wt, check=True)
        for i in range(4):
            r = subprocess.run(["git", "-c", "http.postBuffer=524288000", "push", "origin", f"HEAD:refs/heads/{branch}"],
                               cwd=wt, capture_output=True, text=True)
            if r.returncode == 0:
                break
            if i == 3:
                sys.exit("push başarısız: " + r.stderr[-800:])
            time.sleep(2 ** (i + 1))
    finally:
        subprocess.run(["git", "worktree", "remove", "--force", wt], cwd=ROOT)
        subprocess.run(["git", "branch", "-D", branch], cwd=ROOT, capture_output=True)
    print(f"gönderildi: {branch}\nbirkaç dakika içinde GitHub Actions bunu queue/{vid}.json olarak kuyruğa ekler.\nvideo adresi: {url}")

if __name__ == "__main__":
    main()
