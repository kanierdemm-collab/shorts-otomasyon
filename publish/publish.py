#!/usr/bin/env python3
"""Kuyruktaki sıradaki videoyu YouTube Shorts ve Instagram Reels'e yayınlar (GitHub Actions çalıştırır).

Her platform kuyruğu kendi sırasıyla tüketir: o platformda henüz yayınlanmamış en eski video seçilir.
Bir platform kapalıysa (repo değişkeni YOUTUBE_ENABLED / INSTAGRAM_ENABLED != "true") ona dokunulmaz.

Ortam değişkenleri (GitHub Secrets / Variables):
  YOUTUBE_ENABLED, YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN
  INSTAGRAM_ENABLED, IG_ACCESS_TOKEN, IG_USER_ID (boşsa /me'den okunur)
  DRY_RUN=true  -> hiçbir şey yüklemeden ne yapılacağını yazar
Bayraklar:  --only youtube|instagram   --id <kuyruk-id>   --check (yüklemeden anahtarları doğrula)
"""
import argparse, glob, json, os, sys, time, urllib.error, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = json.load(open(os.path.join(ROOT, "config.json"), encoding="utf-8"))
MAX_ATTEMPTS = 3
IG_API = "https://graph.instagram.com/v23.0"


class PublishError(Exception):
    pass


def http(method, url, data=None, headers=None, timeout=120, raw=False):
    headers = dict(headers or {})
    if isinstance(data, dict):
        data = json.dumps(data).encode(); headers.setdefault("Content-Type", "application/json; charset=UTF-8")
    elif isinstance(data, str):
        data = data.encode()
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read()
            return (r, body) if raw else (json.loads(body) if body else {})
    except urllib.error.HTTPError as e:
        raise PublishError(f"{method} {url.split('?')[0]} -> HTTP {e.code}: {e.read().decode(errors='replace')[:800]}")


def download(url, dst):
    for i in range(4):
        try:
            urllib.request.urlretrieve(url, dst); return dst
        except Exception as e:
            if i == 3:
                raise PublishError(f"video indirilemedi: {e}")
            time.sleep(5 * (i + 1))


# ------------------------------------------------------------------ YouTube
def yt_token_response():
    body = urllib.parse.urlencode({
        "client_id": os.environ["YT_CLIENT_ID"].strip(), "client_secret": os.environ["YT_CLIENT_SECRET"].strip(),
        "refresh_token": os.environ["YT_REFRESH_TOKEN"].strip(), "grant_type": "refresh_token"}).encode()
    return http("POST", "https://oauth2.googleapis.com/token", body, {"Content-Type": "application/x-www-form-urlencoded"})


def yt_token():
    return yt_token_response()["access_token"]


def yt_description(item):
    d = item["description"].strip()
    if "#shorts" not in d.lower():
        d += "\n\n#shorts"
    return d[:5000]


def publish_youtube(item, path):
    c = CFG["youtube"]; tok = yt_token()
    meta = {
        "snippet": {"title": item["title"][:100], "description": yt_description(item),
                    "tags": [t.lstrip("#") for t in item["tags"]][:30], "categoryId": c.get("category_id", "24"),
                    "defaultLanguage": c.get("default_language", "tr"), "defaultAudioLanguage": c.get("default_language", "tr")},
        "status": {"privacyStatus": c.get("privacy", "public"), "selfDeclaredMadeForKids": bool(c.get("made_for_kids", False)),
                   "embeddable": True},
    }
    size = os.path.getsize(path)
    r, _ = http("POST", "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                meta, {"Authorization": f"Bearer {tok}", "X-Upload-Content-Type": "video/mp4",
                       "X-Upload-Content-Length": str(size)}, raw=True)
    loc = r.headers["Location"]
    with open(path, "rb") as f:
        data = f.read()
    _, body = http("PUT", loc, data, {"Authorization": f"Bearer {tok}", "Content-Type": "video/mp4"}, timeout=900, raw=True)
    res = json.loads(body)
    vid = res["id"]
    return {"video_id": vid, "url": f"https://www.youtube.com/shorts/{vid}",
            "privacy": res.get("status", {}).get("privacyStatus")}


# ------------------------------------------------------------------ Instagram
def ig_user_id(tok):
    if os.environ.get("IG_USER_ID"):
        return os.environ["IG_USER_ID"]
    r = http("GET", f"{IG_API}/me?fields=user_id,username&access_token={urllib.parse.quote(tok)}")
    return r.get("user_id") or r["id"]


def resolve_redirect(url):
    """GitHub release bağlantısı imzalı bir CDN adresine yönlenir; Instagram yönlenmeyi takip etmezse diye son adresi bul."""
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k): return None
    op = urllib.request.build_opener(NoRedirect)
    try:
        op.open(urllib.request.Request(url, method="HEAD"), timeout=30)
    except urllib.error.HTTPError as e:
        if e.code in (301, 302, 303, 307, 308):
            return e.headers.get("Location", url)
    return url


def ig_container(uid, tok, item, video_url):
    q = urllib.parse.urlencode({"media_type": "REELS", "video_url": video_url, "caption": item["ig_caption"][:2200],
                                "share_to_feed": "true" if CFG["instagram"].get("share_to_feed", True) else "false",
                                "access_token": tok})
    cid = http("POST", f"{IG_API}/{uid}/media", q, {"Content-Type": "application/x-www-form-urlencoded"})["id"]
    for _ in range(60):                              # en fazla ~10 dk
        time.sleep(10)
        st = http("GET", f"{IG_API}/{cid}?fields=status_code,status&access_token={urllib.parse.quote(tok)}")
        code = st.get("status_code")
        if code == "FINISHED":
            return cid
        if code in ("ERROR", "EXPIRED"):
            raise PublishError(f"Instagram konteyner hatası: {st}")
    raise PublishError("Instagram videoyu 10 dakikada işleyemedi")


def publish_instagram(item, _path):
    tok = os.environ["IG_ACCESS_TOKEN"].strip(); uid = ig_user_id(tok)
    try:
        cid = ig_container(uid, tok, item, item["video_url"])
    except PublishError as e:
        print("  doğrudan bağlantı olmadı, CDN adresiyle tekrar deneniyor:", str(e)[:200])
        cid = ig_container(uid, tok, item, resolve_redirect(item["video_url"]))
    q = urllib.parse.urlencode({"creation_id": cid, "access_token": tok})
    mid = http("POST", f"{IG_API}/{uid}/media_publish", q, {"Content-Type": "application/x-www-form-urlencoded"})["id"]
    link = None
    try:
        link = http("GET", f"{IG_API}/{mid}?fields=permalink&access_token={urllib.parse.quote(tok)}").get("permalink")
    except PublishError:
        pass
    return {"media_id": mid, "url": link}


# ------------------------------------------------------------------ ana akış
PLATFORMS = {"youtube": publish_youtube, "instagram": publish_instagram}
NEEDS = {"youtube": ["YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"], "instagram": ["IG_ACCESS_TOKEN"]}


def yt_shape():
    """Secret'ların değerini göstermeden biçimini raporlar (boşluk, uzunluk, başlangıç/bitiş, yer değişikliği)."""
    cid = os.environ["YT_CLIENT_ID"]; sec = os.environ["YT_CLIENT_SECRET"]; rt = os.environ["YT_REFRESH_TOKEN"]
    def ws(v): return "boşluk/satır sonu VAR" if v != v.strip() or any(c.isspace() for c in v) else "boşluk yok"
    num = cid.split("-")[0] if "-" in cid else ""
    return ("  biçim: "
            f"CLIENT_ID uzunluk={len(cid)}, .apps.googleusercontent.com ile bitiyor={cid.strip().endswith('.apps.googleusercontent.com')}, "
            f"proje no={num if num.isdigit() else 'rakam değil'}, GOCSPX ile başlıyor={cid.strip().startswith('GOCSPX')}, {ws(cid)}\n"
            f"  biçim: CLIENT_SECRET uzunluk={len(sec)}, GOCSPX- ile başlıyor={sec.strip().startswith('GOCSPX-')}, {ws(sec)}\n"
            f"  biçim: REFRESH_TOKEN uzunluk={len(rt)}, 1// ile başlıyor={rt.strip().startswith('1//')}, {ws(rt)}")


def check_credentials(only):
    """Hiçbir şey yüklemeden anahtarların geçerli olduğunu doğrular (YOUTUBE_ENABLED/INSTAGRAM_ENABLED gerekmez)."""
    ok = True; out = []
    if only in (None, "youtube"):
        if not all(os.environ.get(k) for k in NEEDS["youtube"]):
            out.append(f"youtube: eksik secret {[k for k in NEEDS['youtube'] if not os.environ.get(k)]}"); ok = False
        else:
            out.append(yt_shape())
            try:
                r = yt_token_response()
                scope = r.get("scope", "?")
                good = "youtube.upload" in scope
                out.append(f"youtube: anahtar GEÇERLİ · izin: {scope} · {'yükleme izni var' if good else 'UYARI: youtube.upload izni yok'}")
                ok = ok and good
            except Exception as e:  # noqa: BLE001
                out.append(f"youtube: anahtar GEÇERSİZ -> {str(e)[:400]}"); ok = False
    if only in (None, "instagram"):
        tok = (os.environ.get("IG_ACCESS_TOKEN") or "").strip()
        if not tok:
            out.append("instagram: IG_ACCESS_TOKEN yok (henüz eklenmedi)")
        else:
            try:
                r = http("GET", f"{IG_API}/me?fields=user_id,username&access_token={urllib.parse.quote(tok)}")
                out.append(f"instagram: anahtar GEÇERLİ · hesap: @{r.get('username', '?')}")
            except Exception as e:  # noqa: BLE001
                out.append(f"instagram: anahtar GEÇERSİZ -> {str(e)[:400]}"); ok = False
    return ok, "\n".join(out)


def load_queue():
    items = []
    for p in sorted(glob.glob(os.path.join(ROOT, "queue", "*.json"))):
        items.append((p, json.load(open(p, encoding="utf-8"))))
    return items


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--only"); ap.add_argument("--id"); ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        ok, text = check_credentials(a.only); print(text)
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            open(os.environ["GITHUB_STEP_SUMMARY"], "a").write("### Anahtar kontrolü\n```\n" + text + "\n```\n")
        sys.exit(0 if ok else 1)
    dry = os.environ.get("DRY_RUN", "").lower() == "true"
    queue = load_queue(); failed = False; summary = []
    for plat, fn in PLATFORMS.items():
        if a.only and a.only != plat:
            continue
        if os.environ.get(f"{plat.upper()}_ENABLED", "").lower() != "true":
            summary.append(f"{plat}: kapalı ({plat.upper()}_ENABLED değişkeni 'true' değil)"); continue
        missing = [k for k in NEEDS[plat] if not os.environ.get(k)]
        if missing:
            summary.append(f"{plat}: eksik secret {missing}"); failed = True; continue
        pick = next(((p, it) for p, it in queue
                     if (not a.id or it["id"] == a.id)
                     and it[plat]["status"] != "done" and it[plat].get("attempts", 0) < MAX_ATTEMPTS), None)
        if not pick:
            summary.append(f"{plat}: kuyrukta bekleyen video yok"); continue
        p, it = pick
        if dry:
            summary.append(f"{plat}: [deneme] yayınlanacaktı -> {it['title']}"); continue
        local = os.path.join("/tmp", it["id"] + ".mp4")
        try:
            if not os.path.exists(local):
                download(it["video_url"], local)
            res = fn(it, local)
            it[plat] = {"status": "done", "attempts": it[plat].get("attempts", 0) + 1,
                        "published_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **res}
            summary.append(f"{plat}: yayınlandı -> {it['title']} {res.get('url') or ''}")
        except Exception as e:  # noqa: BLE001
            failed = True
            n = it[plat].get("attempts", 0) + 1
            it[plat] = {"status": "failed" if n >= MAX_ATTEMPTS else "pending", "attempts": n, "last_error": str(e)[:1000]}
            summary.append(f"{plat}: HATA ({n}/{MAX_ATTEMPTS}) -> {it['title']}: {str(e)[:300]}")
        json.dump(it, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    left = {pl: sum(1 for _, it in queue if it[pl]["status"] not in ("done", "failed")) for pl in PLATFORMS}
    summary.append(f"kuyrukta bekleyen: YouTube {left['youtube']}, Instagram {left['instagram']}")
    text = "\n".join(summary); print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        open(os.environ["GITHUB_STEP_SUMMARY"], "a").write("### Yayın özeti\n```\n" + text + "\n```\n")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
