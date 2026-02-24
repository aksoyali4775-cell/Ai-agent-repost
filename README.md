# AI Model Swap MVP

Bu proje, kullanıcının gönderdiği videoda **sadece hedef kişiyi** seçilen hazır modele dönüştürmek için hazırlanmış bir başlangıç (MVP) API + web arayüzü iskeletidir.

## Özellikler (MVP)

- Hazır model kataloğu (`female_01`, `male_01`, `female_02`)
- Video yükleme + model seçimi ile iş oluşturma
- İş durumunu sorgulama
- Web arayüzünden (tarayıcı) iş oluşturma ve durum görüntüleme
- Ürün görseli düzenleme (takı, bardak vb.)
- Tamamlanan videoyu/görseli önizleme ve indirme
- Giriş yap / üye ol / çıkış yap (oturum yönetimi)
- Basit admin paneli (kullanıcı/iş istatistiği)
- Owner hesabı + admin için 2FA doğrulama
- Demo amaçlı `simulate-complete` uç noktası

## Admin Yetki Politikası

- Adminlik otomatik verilmez.
- Adminlik sadece senin manuel belirlediğin e-postalara verilir.
- Admin e-posta listesi dosyası: `storage/auth/admins.json`
- Owner hesabı dosyası: `storage/auth/owner.json`
- Owner e-postası admin adayıdır; admin paneline girişte ek olarak 2FA kodu zorunludur.
- Örnek içerik:

```json
[
  "seninmailin@example.com"
]
```

`storage/auth/owner.json` örneği:

```json
{
  "owner_email": "seninmailin@example.com"
}
```

- Bu listedeki kullanıcı giriş yapınca `/admin` erişimi alır; listede yoksa erişim alamaz (`403`).
- Aday adminler (owner veya listedekiler) giriş yaptıktan sonra `/auth/2fa` ekranında 6 haneli kodu girmeden `/admin` açamaz.

## Kurulum

1. Python 3.11+ kurulu olsun.
2. Bağımlılıkları yükle:

```bash
pip install -r requirements.txt
```

1. Sunucuyu başlat:

```bash
uvicorn app.main:app --reload
```

1. Dokümantasyon:

- Swagger UI: `http://127.0.0.1:8000/docs`

1. Web test ekranı:

- Ana sayfa: `http://127.0.0.1:8000/`

## API Uçları

- `GET /api/health`
- `GET /api/models`
- `POST /api/jobs`
  - form-data alanları:
    - `model_id` (ör: `female_01`)
    - `product_brief` (ürün açıklaması)
    - `style_brief` (opsiyonel)
    - `video` (mp4/mov/webm/mkv)
- `GET /api/jobs/{job_id}`
- `POST /api/jobs/{job_id}/simulate-complete`

## Web Uçları

- `GET /auth/register` (kayıt sayfası)
- `POST /auth/register` (üyelik oluştur)
- `GET /auth/login` (giriş sayfası)
- `POST /auth/login` (giriş yap)
- `GET /auth/2fa` (admin ikinci doğrulama sayfası)
- `POST /auth/2fa` (admin ikinci doğrulamayı tamamla)
- `POST /auth/logout` (çıkış yap)
- `GET /admin` (kullanıcı, oturum ve iş istatistik paneli)
- `GET /` (video yükleme ve model seçme ekranı)
- `POST /web/jobs` (form ile iş oluşturma)
- `GET /web/jobs/{job_id}` (iş durum ekranı)
- `POST /web/jobs/{job_id}/simulate-complete` (demo amaçlı işi tamamla)
- `GET /web/jobs/{job_id}/preview` (tamamlanan videoyu tarayıcıda aç)
- `GET /web/jobs/{job_id}/download` (tamamlanan videoyu indir)
- `POST /web/images/edit` (ürün görselini tarzına göre düzenle)
- `GET /web/images/{image_id}/download` (düzenlenen görseli indir)

## Kod Telaffuzu ve Ne İşe Yarar?

Aşağıdaki başlıklar bu MVP’de yazdığım kodların kısa telaffuzu ve amacıdır:

- `app/main.py`  
  - Telaffuz: **"ep meyn nokta pay"**  
  - Görev: FastAPI uygulamasını başlatır ve route’ları `/api` ile web route’larını bağlar.

- `app/api/routes.py`  
  - Telaffuz: **"ep eypiay rayss nokta pay"**  
  - Görev: API uç noktalarını tanımlar (`health`, `models`, `jobs`).

- `app/core/models_catalog.py`  
  - Telaffuz: **"ep kor modıls ketılok nokta pay"**  
  - Görev: Kullanılabilir hazır modelleri listeler ve model doğrulaması yapar.

- `app/core/job_store.py`  
  - Telaffuz: **"ep kor cob stor nokta pay"**  
  - Görev: İş oluşturma, JSON olarak saklama, durum güncelleme ve demo çıktı üretimini yönetir.

- `app/schemas.py`  
  - Telaffuz: **"ep skiimız nokta pay"**  
  - Görev: API istek/yanıt veri şemalarını (Pydantic) tanımlar.

- `requirements.txt`  
  - Telaffuz: **"rikuayırmınts nokta ti eks ti"**  
  - Görev: Projenin Python paket bağımlılıklarını listeler.

- `app/web/routes.py`  
  - Telaffuz: **"ep web ravts nokta pay"**  
  - Görev: Tarayıcıdan video/görsel form alma, iş oluşturma, önizleme ve indirme işlemlerini yönetir.

- `app/core/image_editing.py`  
  - Telaffuz: **"ep kor imıc editing nokta pay"**  
  - Görev: Ürün görselini stile göre düzenler, yüz tespit edilirse işlemi reddeder ve güvenlik için AI etiketi ekler.

- `app/core/auth_store.py`  
  - Telaffuz: **"ep kor oth stor nokta pay"**  
  - Görev: Üyelik oluşturma, şifre hash doğrulama, oturum token yönetimi ve admin istatistik verilerini sağlar.

- `templates/index.html`  
  - Telaffuz: **"templeyts indeks eyç ti em el"**  
  - Görev: Model seçimi + video yükleme formunun olduğu ana web sayfası.

- `templates/job_result.html`  
  - Telaffuz: **"templeyts cob rizalt eyç ti em el"**  
  - Görev: Oluşan video işinin durumu, önizleme ve indirme bağlantılarını gösteren sonuç sayfası.

- `templates/image_result.html`  
  - Telaffuz: **"templeyts imıc rizalt eyç ti em el"**  
  - Görev: Düzenlenen ürün görselinin önce/sonra karşılaştırmasını, önizleme ve indirme bağlantısını gösterir.

- `templates/login.html`  
  - Telaffuz: **"templeyts login eyç ti em el"**  
  - Görev: Kullanıcının e-posta ve şifre ile giriş yaptığı sayfa.

- `templates/register.html`  
  - Telaffuz: **"templeyts rejistır eyç ti em el"**  
  - Görev: Yeni kullanıcı üyelik kaydı oluşturduğu sayfa.

- `templates/admin_2fa.html`  
  - Telaffuz: **"templeyts admin tu ef ey eyç ti em el"**  
  - Görev: Admin/owner kullanıcıların 6 haneli ikinci doğrulama kodunu girdiği sayfa.

- `templates/admin.html`  
  - Telaffuz: **"templeyts admin eyç ti em el"**  
  - Görev: Toplam kullanıcı, aktif oturum, iş durumu dağılımı ve son işleri gösteren yönetim sayfası.

## Sonraki Adım

Bir sonraki aşamada gerçek video dönüşüm hattı eklenebilir:

- kişi segmentasyonu,
- yüz kimliği dönüşümü,
- kareler arası tutarlılık (temporal consistency),
- düşük görünürlükte AI işareti,
- güvenlik/izin kontrol katmanı.

## Anasayfa ve Animasyon Nerede?

Bu projede anasayfa ve akış şu dosyalarda:

- Anasayfa route’u: `app/web/routes.py`
  - `@router.get("/")` fonksiyonu login olan kullanıcıyı `index.html` sayfasına gönderir.
- Anasayfa şablonu: `templates/index.html`
  - Sayfadaki form alanları, başlıklar, butonlar burada.
- Uygulama giriş noktası: `app/main.py`
  - API ve web route’ları burada birleştirilir.

### Animasyon konusu

- Şu an projede ayrı bir CSS/JS animasyon dosyası yok.
- `templates/index.html` dosyası sade bir MVP ekranı olarak yazıldı.
- Yani “animasyon nerede?” sorusunun cevabı: Bu sürümde henüz eklenmiş bir animasyon katmanı bulunmuyor.

> İstersen bir sonraki adımda `static/` klasörü açıp (ör. `static/css/site.css`, `static/js/site.js`) anasayfaya geçiş, hover ve yükleme animasyonları eklenebilir.

## Sıfırdan Yayınlama Rehberi (Kod Bilmeyen İçin)

Aşağıdaki adımları sırayla yaparsan projeyi internete açarsın.

### 1) Gerekli hesaplar

1. GitHub hesabı aç.
2. Render hesabı aç: https://render.com
3. GitHub ile Render’ı bağla (Render ilk girişte zaten sorar).

### 2) Projeyi GitHub’a yükle

Bu adımı bir kere yaparsın.

1. Proje klasöründe terminal aç.
2. Sırayla çalıştır:

```bash
git init
git add .
git commit -m "ilk yukleme"
git branch -M main
git remote add origin https://github.com/KULLANICI_ADIN/REPO_ADI.git
git push -u origin main
```

> `KULLANICI_ADIN` ve `REPO_ADI` kısmını kendi bilginle değiştir.

### 3) Render’da servisi oluştur

Bu repoda `render.yaml` dosyası eklendi. Bu dosya Render’a şunları otomatik söyler:

- Python servis aç
- `requirements.txt` kur
- `uvicorn app.main:app --host 0.0.0.0 --port $PORT` ile başlat
- Sağlık kontrolünü `/api/health` ile yap

Adımlar:

1. Render paneline gir.
2. **New +** → **Blueprint** seç.
3. GitHub’daki bu repoyu seç.
4. Onayla ve deploy başlat.

Render birkaç dakika içinde bir URL verir. Örnek:

- `https://ai-model-swap-mvp.onrender.com`

### 4) Yayında kontrol edeceğin adresler

Deploy bittikten sonra şunları tek tek aç:

1. `https://SENIN-URL/api/health`  
   Beklenen: `{"status":"ok"}`
2. `https://SENIN-URL/auth/register`
3. `https://SENIN-URL/auth/login`
4. `https://SENIN-URL/`

### 5) Admin erişimi nasıl çalışır?

Admin paneline girmek için 2 şey gerekir:

1. Kullanıcının e-postası admin listesinde olmalı (`storage/auth/admins.json`) veya owner olmalı (`storage/auth/owner.json`).
2. Giriş sonrası 2FA kodunu doğru girmeli (`/auth/2fa`).

### 6) Önemli gerçek: dosya saklama

Bu proje dosyaları diske yazıyor (`storage/...`).

- Yerelde sorun yok.
- Bulutta (Render free) sunucu yeniden başlarsa dosyalar sıfırlanabilir.

Kalıcı saklama için:

1. Render Persistent Disk ekle **veya**
2. S3 benzeri bulut depolama kullan.

MVP test için mevcut hali yeterlidir.

### 7) Güncelleme yayınlama (en kolay)

Koda değişiklik yaptıktan sonra:

```bash
git add .
git commit -m "guncelleme"
git push
```

`autoDeploy: true` olduğu için Render otomatik yeni sürümü yayınlar.

## Tek Cümle Özet

- Anasayfa: `templates/index.html`
- Anasayfayı açan route: `app/web/routes.py` içindeki `GET /`
- Bu sürümde animasyon katmanı yok (MVP sade arayüz)
- `render.yaml` ile tek adımda Render’a yayınlanabilir hale getirildi.
