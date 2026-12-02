# Otomatik video üretimi (zamanlanmış Claude oturumu bu dosyayı izler)

Görev: **bir** yeni çizgi film Short'u üret ve yayın kuyruğuna ekle. Kimse izlemiyor, bu yüzden:
- Kullanıcıya soru sorma, onay bekleme. Karar gereken yerde bu dosyadaki varsayılanı uygula.
- Bozuk ya da yarım bir videoyu **asla** kuyruğa ekleme. Kurtarılamayan bir hata olursa dur ve ne olduğunu özetle.
- Görsel ve hikâye kuralları için `kit/REHBER.md` dosyasının tamamını oku (Aşama 2, 3 ve 4). O kurallar burada da geçerli.
  Aşama 1 ve kullanıcıya önizleme göndermek gibi etkileşimli adımları atla. Kontak sayfasına kendin bak ve sorunları kendin düzelt.

## 0. Hazırlık
```bash
cd <depo kökü>        # bu dosyanın bulunduğu klasör
python3 -c "import playwright, numpy, PIL" 2>/dev/null || pip install -q playwright numpy pillow
which ffmpeg || pip install -q imageio-ffmpeg
git pull --rebase origin main
```
Chromium hazır. `playwright install` çalıştırma. Kitin kendi `tools/render.py` aracı (önizleme kareleri) için tarayıcı yolunu her komutta ver:
```bash
export CHROME=$(ls -d /opt/pw-browsers/chromium-*/chrome-linux*/chrome | tail -1)
```
`pipeline/render.py` yolu kendisi bulur.

## 1. Konu seç
- `queue/*.json` içindeki `topic` ve `title` alanlarını oku. Daha önce işlenmiş bir konuyu ya da olayı **tekrar etme**.
- Son 6 videodan farklı bir dönem veya tema seç (antik, Osmanlı, 1800'ler, modern, bilim, hayvanlar, icatlar, garip yasalar, şans eseri buluşlar, deniz, uzay…).
- REHBER Aşama 2'deki ölçütleri kullan: gösterilebilir sebep-sonuç, sıradan bir kahraman, tırmanan gerilim, son satırda ters köşe.
- Kendi içinde 3 aday düşün, en güçlü kancası olanı seç.
- **Gerçek diye anlatılan her bilgiyi web aramasıyla doğrula.** Belgelenmemişse "rivayete göre" de ya da başka konu seç.
- Siyaset, kan, yaşayan gerçek kişi, marka ve logo kullanma.

## 2. Senaryo
REHBER Aşama 3'e uy: 70–95 kelime (25–37 sn), kanca → zemin → tırmanış → dönüş → ters köşe.
Rakamları yazıyla yaz. Yabancı adları seslendirme motorunun doğru okuyacağı şekilde Türkçe yazımla yaz (ör. "Şekspir").

```bash
P=~/cizgi/<kisa-ad>
python3 kit/tools/new_project.py $P
# senaryoyu $P/script.txt dosyasına yaz (sadece okunacak metin)
python3 pipeline/tts.py $P              # ElevenLabs -> work/voice.mp3 + work/alignment.json
python3 $P/tools/timing.py $P           # kelime zamanları; P00.. parçaları çekim iskeleti
```
`tts.py` 401/403 verirse ElevenLabs anahtarı eksik ya da geçersiz demektir. Dur ve bunu raporla.

## 3. Çekim planı + story.js
REHBER 4.2 ve 4.3'e uy. Önce `kit/example/story.js` dosyasına bak, sonra `$P/story.js` dosyasını baştan yaz.
Her videoda farklı mekân, ışık ve müzik stili kullan ki kanal "seri üretim" gibi görünmesin.

Görünüm kontrolü (zorunlu):
```bash
python3 $P/tools/render.py $P stills <her çekimin ortası, virgülle>
python3 $P/tools/sheet.py $P/stills $P/stills/sheet.jpg
```
`sheet.jpg` dosyasını **Read ile aç ve bak**. Kontrol et: kamera duvarın içinde mi, yüz kadrajda mı, yazı ters mi, kadraj boş mu, karakter bir şeyin arkasında mı kalmış.
Düzelt ve tekrar bak. En fazla 3 tur.

## 4. Ses
REHBER 4.5'e göre `$P/sound.json` yaz, sonra `python3 $P/tools/audio.py $P` çalıştır.

## 5. Render (parça parça, durmadan)
```bash
python3 pipeline/render.py $P --budget 540
```
"Devam ediyor" yazdığı sürece **aynı komutu tekrar çalıştır** (her çağrı ~9 dk sürer; komut zaman aşımını 600000 ms ver).
"Bitti" yazınca:
```bash
python3 $P/tools/finish.py $P "<Başlık>"
```
`out/qa_sheet.jpg` dosyasına bak. 0,4 sn veya daha uzun donma ya da siyah kare varsa düzeltip ilgili kareleri yeniden render et.

## 6. Kuyruğa ekle
`$P/meta.json` dosyasını yaz:
```json
{
  "title": "YouTube başlığı: merak uyandıran, en fazla 70 karakter, Türkçe",
  "description": "2-3 cümle: hikâyenin kancası + 'Rivayete göre' notu (gerekiyorsa) + 3-5 hashtag (#shorts dahil)",
  "tags": ["8-12 etiket", "konuya özgü", "tarih", "ilginç bilgiler"],
  "ig_caption": "İlk satır kanca. 2-3 cümle. Sonda 5-8 hashtag (#reels #tarih ...)",
  "topic": "tek satır: olay / kişi / dönem (tekrarı önlemek için)",
  "facts": "documented | disputed | legend"
}
```
```bash
python3 pipeline/enqueue.py $P
```
Bu komut videoyu geçici bir `claude/inbox-<id>` dalına push eder. `.github/workflows/ingest.yml` birkaç dakika içinde videoyu
GitHub Release'e taşır ve `queue/<id>.json` dosyasını main'e ekler. Bu oturumdan Release oluşturmaya çalışma (izin yok).
Yayını `.github/workflows/publish.yml` yapar (Türkiye saatiyle 12:07, 17:07 ve 21:07).
İstersen `gh api "repos/<sahip>/<depo>/actions/runs?per_page=1"` ile ingest görevinin başarılı olduğunu kontrol et.

Push 403 verirse (depo bu oturumun yetkili depoları arasında değil) dur. Bitmiş videoyu `git add` ile depoya **koyma**,
`main` dalına commit'leme; sadece nedenini raporla.

## 7. Rapor
En sonda kısa bir özet yaz: başlık, süre, konu, doğruluk durumu, kuyrukta bekleyen video sayısı ve varsa sorunlar.
