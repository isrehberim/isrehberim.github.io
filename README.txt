İŞREHBERİM (v1.0.18) - KURULUM VE GÜNCELLEME REHBERİ
=====================================================

1. BU PAKETTEKİ GÜNCEL DOSYALAR
- index.html: Robot (robotIds) ve Favorilerim (savedIds) ayrıldı; KPSS/EKPSS uygunluk motoru, Yüksek Kontrast modu, Kıyasla çevrimdışı koruması, Resmî Gazete canlı işçi/sözleşmeli alım desteği ve 50+ hata/UX iyileştirmesi eklendi.
- sw.js: Önbellek sürümü v1.0.18'e güncellendi (HTML ve /data/ için network-first).
- scripts/canli_veri_cek.py: Jooble hız sınırı/kota koruması, 81 il dönüşümlü tarama, 7 günlük taze ilan koruma havuzu, Türkçe büyük/küçük harf düzeltmeleri (KILAVUZ, YERLEŞTİRME, ENGELLİ, HOME OFFICE, IBAN) ve Resmî Gazete sürekli işçi/sözleşmeli alım toplayıcısı (data/canli_kamu_ilanlari.json).
- scripts/osym_kilavuz_donusturucu.py: Yeni kılavuz PDF'lerini dönüştürürken --onceki-taban ile yalnızca birebir eşleşen kadrolara geçmiş taban puanını aktarma desteği.
- .github/workflows/guncelle.yml: Günde 3 kez (TSİ 08:00, 14:00, 20:00) otomatik çalışan GitHub Actions görevi.

2. YÖNETİCİ KONTROL LİSTESİ (KISA HATIRLATMA)
- Yeni ÖSYM Kılavuzu Çıktığında: Kılavuz PDF'ini dönüştürüp data/osym_kadrolar.json olarak GitHub'daki data/ klasörüne yükleyin.
- İşveren İlanı Geldiğinde: Google Form e-posta bildirimi geldiğinde bağlantıyı kontrol edip Google E-Tablo'da "Durum" sütununa "Onaylandı" yazın (tarihi geçenler otomatik gizlenir).
- Aylık Sağlık Kontrolü: GitHub'da "Actions" sekmesinde son çalışmaların yeşil tikli olduğunu kontrol edin.

3. İSTEĞE BAĞLI API ANAHTARLARI (JOOBLE & CAREERJET)
- GitHub deponuzda Settings -> Secrets and variables -> Actions -> New repository secret ekranından JOOBLE_API_KEY ve CAREERJET_AFFID adıyla ekleyebilirsiniz.
