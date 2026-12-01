#!/usr/bin/env python3
"""ElevenLabs ile seslendirme üretir (kelime zamanlarıyla birlikte).

Kullanım:  python3 pipeline/tts.py <proje>
Girdi : <proje>/script.txt   (okunacak metin)
Çıktı : <proje>/work/voice.mp3 + <proje>/work/alignment.json  (kit/tools/timing.py bunu otomatik kullanır)

API anahtarı: bulut oturumunda ağ vekili `xi-api-key` başlığını kendisi ekler, bu yüzden
anahtar kodda ya da depoda tutulmaz. Kendi bilgisayarında çalıştırırken ELEVENLABS_API_KEY ortam değişkenini kullan.
Ses ve model ayarları: config.json -> "tts".
"""
import base64, json, os, sys, time, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    proj = os.path.abspath(sys.argv[1])
    cfg = json.load(open(os.path.join(ROOT, "config.json"), encoding="utf-8"))["tts"]
    text = open(os.path.join(proj, "script.txt"), encoding="utf-8").read().strip()
    if not text:
        sys.exit("script.txt boş")
    body = {
        "text": text,
        "model_id": cfg.get("model_id", "eleven_multilingual_v2"),
        "language_code": cfg.get("language_code", "tr"),
        "voice_settings": cfg.get("voice_settings", {"stability": 0.5, "similarity_boost": 0.75, "speed": 1.05}),
    }
    url = (f"https://api.elevenlabs.io/v1/text-to-speech/{cfg['voice_id']}/with-timestamps"
           f"?output_format={cfg.get('output_format', 'mp3_44100_128')}")
    key = os.environ.get("ELEVENLABS_API_KEY", "proxy-injects-this")
    data = None
    for attempt in range(4):
        req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                     headers={"xi-api-key": key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                data = json.load(r)
            break
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:500]
            # model language_code'u desteklemiyorsa bir kez onsuz dene
            if e.code == 400 and "language_code" in msg and "language_code" in body:
                body.pop("language_code"); continue
            if e.code in (429, 500, 502, 503) and attempt < 3:
                time.sleep(10 * (attempt + 1)); continue
            sys.exit(f"ElevenLabs HTTP {e.code}: {msg}")
    if data is None:
        sys.exit("ElevenLabs yanıt vermedi")
    work = os.path.join(proj, "work"); os.makedirs(work, exist_ok=True)
    with open(os.path.join(work, "voice.mp3"), "wb") as f:
        f.write(base64.b64decode(data["audio_base64"]))
    al = data.get("normalized_alignment") if cfg.get("use_normalized_alignment") else None
    al = al or data.get("alignment")
    json.dump(al, open(os.path.join(work, "alignment.json"), "w", encoding="utf-8"), ensure_ascii=False)
    dur = al["character_end_times_seconds"][-1] if al and al.get("character_end_times_seconds") else 0
    print(f"seslendirme hazır: work/voice.mp3 · ~{dur:.1f} sn · {len(text.split())} kelime")


if __name__ == "__main__":
    main()
