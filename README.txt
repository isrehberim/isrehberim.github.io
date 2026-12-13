İşRehberim — Kurulum ve Yayınlama Özeti
========================================

1) Paket İçeriği:
- index.html : İşRehberim ana web & telefon uygulaması (ekpss_kpss_app.html ile birebir)
- manifest.json : Telefon ana ekranı adı ("İşRehberim"), yeşil tema (#033c35) ve ikon tanımları
- sw.js : Çevrimdışı çalışma ve yeni ilanları otomatik önbelleğe alma servisi
- icons/ : Onayladığınız logodan üretilen 5 boyutta uygulama ikonu (192, 512, maskable, Apple, favicon)
- data/osym_kadrolar.json : 555 gerçek ÖSYM kadro kaydı
- scripts/osym_kilavuz_donusturucu.py : Yeni ÖSYM PDF kılavuzunu JSON'a çeviren araç
- scripts/canli_veri_cek.py + .github/workflows/guncelle.yml : Her sabah 08:00'de kaynakları kontrol eden günlük güncelleyici

2) Ücretsiz Yayınlama ve Telefona Kurma (3 Dakika):
- GitHub'da ücretsiz bir depo (repository) açıp bu klasörün içindeki tüm dosyaları yükleyin.
- Settings -> Pages bölümünden "Deploy from a branch (main)" seçeneğini açın.
- Oluşan HTTPS adresini telefonda Chrome (Android) veya Safari (iPhone) ile açın.
- Android'de üstteki "Telefona Kur" butonuna (veya menü -> Ana ekrana ekle), iPhone'da Paylaş -> "Ana Ekrana Ekle"ye dokunun.

3) Google Play Store'a Yükleme:
- Yayınladığınız HTTPS adresini PWABuilder.com adresine yapıştırıp Android TWA (.aab) paketini tek tıkla oluşturabilirsiniz.
