# Kurulum rehberi (bir kez yapılır)

Anahtarları **hiçbir zaman sohbete yapıştırma.** YouTube ve Instagram anahtarları GitHub'ın şifre deposuna girilir:
GitHub → bu depo → **Settings → Secrets and variables → Actions**.
- **Secrets** sekmesi: gizli değerler (anahtarlar).
- **Variables** sekmesi: açma/kapama ayarları.

---

## 1. ElevenLabs (seslendirme)
1. https://elevenlabs.io adresinden giriş yap. Günde 3 video ayda ~45 bin karakter eder, bu yüzden **ücretli bir plan** gerekiyor.
2. Profil → **API Keys** → **Create API Key**. İzinlerde en az "Text to Speech" açık olsun.
3. Claude oturumunda karşına çıkan **güvenli formda** anahtarı kaydet. Anahtar GitHub'a değil, Claude bulut ortamına kaydedilir.
4. İstersen sesi değiştir: Voice Library'den bir anlatıcı sesi seç, "Voice ID" değerini kopyala ve `config.json` → `tts.voice_id` alanına yaz
   (ya da Claude'a "ses kimliği şu olsun" de). Varsayılan ses: "George", sıcak bir hikâye anlatıcısı.

## 2. YouTube

### 2a. Google Cloud projesi
1. https://console.cloud.google.com adresinde yeni bir proje aç (örneğin adı `shorts-otomasyon` olsun).
2. **APIs & Services → Library** → "YouTube Data API v3" → **Enable**.
3. **Google Auth Platform** (eski adı "OAuth consent screen") bölümüne git:
   - **Branding:** uygulama adını ve e-postanı yaz.
   - **Audience:** "External" seç, kendi Gmail adresini **Test users** listesine ekle.
   - **Data Access → Add or remove scopes:** `https://www.googleapis.com/auth/youtube.upload` kapsamını ekle.
   - **Audience → Publish app → "In production"** yap. Bu adımı atlarsan anahtar her 7 günde bir geçersiz olur.
     "Doğrulanmamış uygulama" uyarısı çıkarsa kendi hesabın için "Advanced → Go to …" ile devam edebilirsin.
4. **Clients → Create client:**
   - Tür olarak "Web application" seç.
   - **Authorized redirect URIs** alanına `https://developers.google.com/oauthplayground` ekle.
   - Client ID ve Client secret değerlerini not al.

### 2b. Yenileme anahtarı (refresh token)
1. https://developers.google.com/oauthplayground adresini aç.
2. Sağ üstteki ⚙️ simgesine bas → **Use your own OAuth credentials** → Client ID ve secret değerlerini gir.
3. Soldaki kutuya `https://www.googleapis.com/auth/youtube.upload` yaz → **Authorize APIs**.
   Videoların yükleneceği YouTube kanalının hesabıyla giriş yap.
4. **Exchange authorization code for tokens** düğmesine bas ve **Refresh token** değerini kopyala.

### 2c. GitHub'a gir
- **Secrets:** `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`

### 2d. Denetim (çok önemli)
Google'ın denetiminden geçmemiş bir projeyle yüklenen videolar **kalıcı olarak "gizli" kilitlenir.**
1. https://support.google.com/youtube/contact/yt_api_form adresindeki formu doldur. Projeyi "kendi kanalıma kendi ürettiğim videoları
   yükleyen kişisel bir araç" olarak anlat ve 2a'daki proje numarasını yaz.
2. **Onay gelene kadar `YOUTUBE_ENABLED` değişkenini oluşturma.** Bu sürede videolar kuyrukta birikir ve hiçbiri kaybolmaz.
3. Onay gelince **Variables** sekmesinde `YOUTUBE_ENABLED` = `true` oluştur.

## 3. Instagram
1. Instagram uygulaması → Ayarlar → **Hesap türü ve araçlar → Profesyonel hesaba geç → İçerik Üretici**.
2. https://developers.facebook.com → **My Apps → Create app**. Kullanım amacı olarak Instagram'daki içerik ve mesajları yönetmeyi seç.
3. Uygulamada **Instagram → API setup with Instagram login** bölümünü aç:
   - **Generate access tokens → Add account** ile kendi Instagram hesabını ekle.
     Instagram'da bir "test kullanıcısı daveti" gelirse kabul et: Ayarlar → Uygulamalar ve web siteleri → Test kullanıcısı davetleri.
   - **Generate token** düğmesine bas. Bu, 60 gün geçerli uzun ömürlü bir anahtar verir.
     İzinlerde `instagram_business_basic` ve `instagram_business_content_publish` açık olsun.
4. GitHub'a gir:
   - **Secrets:** `IG_ACCESS_TOKEN`
   - **Variables:** `INSTAGRAM_ENABLED` = `true`
5. Uygulama "Development" modunda kalabilir. Sadece kendi hesabına paylaşım yapacağın için uygulama incelemesine (App Review) gerek yok.
   Günde 3 video, Instagram API'nin 24 saatlik paylaşım sınırının çok altında kalıyor.

### 3a. Anahtarın kendiliğinden yenilenmesi (önerilir)
Instagram anahtarı her pazartesi otomatik yenilenir, ama yeni anahtarı GitHub'a yazabilmek için bir erişim anahtarı gerekiyor:
1. GitHub → Settings → Developer settings → **Fine-grained tokens → Generate new token**.
2. **Repository access** bölümünde sadece `shorts-otomasyon` deposunu seç.
3. **Permissions → Secrets: Read and write** iznini ver.
4. Oluşan anahtarı depoda **Secrets** → `GH_SECRETS_PAT` olarak kaydet.

Bu adımı yapmazsan Instagram anahtarını 60 günde bir 3. adımdaki gibi elle yenilemen gerekir.

## 4. Deneme
GitHub → **Actions → Yayinla → Run workflow** → "Deneme" kutusunu işaretle.
Hiçbir şey yüklenmez, sadece neyin yayınlanacağı yazılır. Her şey yolundaysa kutuyu işaretlemeden çalıştırıp gerçek yayını dene.

## Nasıl çalışıyor
| Adım | Nerede | Ne zaman |
|---|---|---|
| Fikir → senaryo → ses → animasyon → kuyruk | Claude zamanlanmış görevi (`PRODUCTION.md`) | Günde 3 kez |
| Kuyruktan YouTube + Instagram'a yayın | GitHub Actions (`.github/workflows/publish.yml`) | Türkiye saatiyle 12:07, 17:07 ve 21:07 |
| Instagram anahtarı yenileme | GitHub Actions | Her pazartesi |

- Kuyruk: `queue/*.json`. Her dosya bir videodur; içinde platform başına `pending`, `done` veya `failed` durumu tutulur.
- Bir videoyu yayından önce iptal etmek için `queue/` içindeki dosyasını sil.
- Not: depo **herkese açık**, yani kuyruktaki videolar yayından önce de görülebilir. Anahtarlar Secrets'ta durduğu için güvende.
