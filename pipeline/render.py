#!/usr/bin/env python3
"""Kareleri paralel render eder, verilen süre dolunca durur (kaldığı yerden devam eder).

Kullanım:  python3 pipeline/render.py <proje> [--budget 480] [--workers 2]
Her çağrı en fazla --budget saniye sürer; böylece tek bir komut zaman aşımına uğramaz.
"Bitti" yazana kadar aynı komutu tekrar çalıştır. Çıktı: <proje>/frames/f00000.jpg ...
"""
import argparse, glob, json, os, re, signal, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def chrome():
    if os.environ.get("CHROME"):
        return os.environ["CHROME"]
    c = sorted(glob.glob("/opt/pw-browsers/chromium-*/chrome-linux*/chrome"))
    return c[-1] if c else None


def total_frames(proj, env):
    """Kare sayısını kit render.py'nin yazdığı satırdan öğren (tek kare render ederek)."""
    r = subprocess.run([sys.executable, os.path.join(proj, "tools", "render.py"), proj, "stills", "0", "--out",
                        os.path.join(proj, "stills", "_probe")], capture_output=True, text=True, env=env)
    m = re.search(r"kare: (\d+)", r.stdout)
    if not m:
        sys.exit("kare sayısı okunamadı:\n" + r.stdout[-2000:] + r.stderr[-2000:])
    return int(m.group(1))


def valid(path):
    try:
        from PIL import Image
        with Image.open(path) as im:
            im.load()
        return True
    except Exception:
        return False


def clean(fdir):
    """en son yazılan kareleri kontrol et, yarım kalanı sil (iş parçacığı başına bir tane olabilir)"""
    for p in sorted(glob.glob(os.path.join(fdir, "f*.jpg")), key=os.path.getmtime)[-8:]:
        if not valid(p):
            os.remove(p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("proj"); ap.add_argument("--budget", type=int, default=480); ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    proj = os.path.abspath(a.proj); env = dict(os.environ)
    if chrome():
        env["CHROME"] = chrome()
    fdir = os.path.join(proj, "frames"); os.makedirs(fdir, exist_ok=True)
    meta_p = os.path.join(proj, "work", "render_meta.json")
    n = json.load(open(meta_p))["frames"] if os.path.exists(meta_p) else None
    if n is None:
        n = total_frames(proj, env); json.dump({"frames": n}, open(meta_p, "w"))
    # yarım yazılmış kareleri temizle
    clean(fdir)
    todo = [f for f in range(n) if not os.path.exists(os.path.join(fdir, f"f{f:05d}.jpg"))]
    if not todo:
        print(f"Bitti: {n}/{n} kare hazır."); return
    k = max(1, min(a.workers, len(todo)))
    parts = [todo[i * len(todo) // k:(i + 1) * len(todo) // k] for i in range(k)]
    procs = []
    for p in parts:
        rng = f"{p[0]}-{p[-1]}"
        procs.append(subprocess.Popen([sys.executable, os.path.join(proj, "tools", "render.py"), proj, "frames", rng, "--resume"],
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env, start_new_session=True))
    t0 = time.time()
    while time.time() - t0 < a.budget and any(pr.poll() is None for pr in procs):
        time.sleep(3)
    for pr in procs:
        if pr.poll() is None:
            try: os.killpg(pr.pid, signal.SIGTERM)   # Chromium alt süreçleri de kapansın
            except ProcessLookupError: pass
    for pr in procs:
        try:
            out = pr.communicate(timeout=20)[0]
        except subprocess.TimeoutExpired:
            os.killpg(pr.pid, signal.SIGKILL); out = pr.communicate()[0]
        errs = [l for l in out.splitlines() if "HATA" in l]
        if errs:
            print("\n".join(errs[-5:]))
    clean(fdir)
    done = len(glob.glob(os.path.join(fdir, "f*.jpg")))
    el = time.time() - t0
    if done >= n:
        print(f"Bitti: {n}/{n} kare hazır ({el/60:.1f} dk).")
    else:
        print(f"Devam ediyor: {done}/{n} kare ({el/60:.1f} dk). Aynı komutu tekrar çalıştır.")


if __name__ == "__main__":
    main()
