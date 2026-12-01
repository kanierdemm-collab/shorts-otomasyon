# shorts-otomasyon

Otomatik çizgi film Short'u hattı: fikir → senaryo → ElevenLabs sesi → animasyon (kit/) → GitHub Release + `queue/` → GitHub Actions ile YouTube Shorts + Instagram Reels.

- "Video üret" / zamanlanmış üretim görevi: **`PRODUCTION.md` dosyasındaki adımları sırayla uygula.**
- Animasyon kiti: `kit/` (cizgi-short, Burak Özer @burakozerweb, MIT). Kurallar: `kit/REHBER.md`.
- `pipeline/`: tts.py (ElevenLabs), render.py (paralel, süre sınırlı render), enqueue.py (release + kuyruk).
- `publish/publish.py`: Actions içinde çalışır, sırlar GitHub Secrets'ta durur. Bu oturumlarda YouTube ve Instagram anahtarı **yoktur ve gerekmez**.
- Ayarlar: `config.json` (ses kimliği, YouTube kategorisi, yayın saatleri).
- Kullanıcı Türkçe konuşur, yanıtlar Türkçe olmalı.
- Render için kendi oturum ortamında bekleyen bir arka plan süreci bırakma. `pipeline/render.py` komutunu ön planda, tekrar tekrar çalıştır.
