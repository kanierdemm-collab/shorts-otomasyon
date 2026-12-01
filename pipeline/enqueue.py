#!/usr/bin/env python3
"""Bitmiş videoyu yayın kuyruğuna ekler.

Kullanım:  python3 pipeline/enqueue.py <proje>
Girdi : <proje>/out/*.mp4  +  <proje>/meta.json:
        {"title": "...", "description": "...", "tags": ["..."], "ig_caption": "...", "topic": "...", "facts": "documented|disputed|legend"}
Yapılanlar:
  1) MP4 bir GitHub Release'e yüklenir (tag: v-<id>)  -> Instagram videoyu bu herkese açık bağlantıdan alır
  2) queue/<id>.json yazılır, commit + push edilir   -> GitHub Actions sıradaki boş saatte yayınlar
"""
import datetime, glob, json, os, re, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sh(*cmd, **kw):
    return subprocess.run(cmd, check=True, text=True, capture_output=True, cwd=ROOT, **kw).stdout.strip()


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
    vid = datetime.datetime.utcnow().strftime("%Y%m%d-%H%M%S") + "-" + slugify(meta["title"])
    tag = "v-" + vid
    repo = sh("gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner")
    asset_name = "video.mp4"
    tmp = os.path.join(os.path.dirname(mp4), asset_name)
    if mp4 != tmp:
        os.replace(mp4, tmp)
    sh("gh", "release", "create", tag, tmp, "--title", meta["title"][:100],
       "--notes", f"Yayın kuyruğu: queue/{vid}.json", "--latest=false")
    url = f"https://github.com/{repo}/releases/download/{tag}/{asset_name}"
    dur = None
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", tmp],
                             capture_output=True, text=True).stdout.strip()
        dur = round(float(out), 2)
    except Exception:
        pass
    item = {
        "id": vid, "created_utc": datetime.datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "title": meta["title"], "description": meta["description"], "tags": meta["tags"],
        "ig_caption": meta["ig_caption"], "topic": meta["topic"], "facts": meta.get("facts", ""),
        "duration_sec": dur, "release_tag": tag, "video_url": url,
        "youtube": {"status": "pending", "attempts": 0},
        "instagram": {"status": "pending", "attempts": 0},
    }
    path = os.path.join(ROOT, "queue", vid + ".json")
    json.dump(item, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    sh("git", "add", path)
    sh("git", "commit", "-m", f"Kuyruğa eklendi: {meta['title']}")
    for i in range(4):
        try:
            sh("git", "pull", "--rebase", "origin", "main"); sh("git", "push", "origin", "HEAD:main"); break
        except subprocess.CalledProcessError as e:
            if i == 3:
                sys.exit("push başarısız: " + (e.stderr or ""))
            time.sleep(2 ** (i + 1))
    print(f"kuyruğa eklendi: queue/{vid}.json\nvideo: {url}")


if __name__ == "__main__":
    main()
