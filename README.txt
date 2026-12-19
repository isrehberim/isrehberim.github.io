İşRehberim — Kurulum ve Güncelleme Notu (v1.0.23)
================================================
Tarih: 18 Aralık 2026

BU SÜRÜMDE NELER DEĞİŞTİ?
1. Ön Şart / Kart / Ehliyet Doğruluğu (KPSS + EKPSS)
   - Özel Güvenlik Kimlik Kartı (6551 / 7303 / 7304): Profilde yeni onay kutusu (varsayılan kapalı). Kart yoksa 37 kadro elenir.
   - Gerçek ÖSYM ehliyet kodları: 6506=B, 6510=C, 6514=D, 6516=G.
   - Kalorifer / Doğalgaz Ateşçiliği (6251 / 6297) & Avukatlık Ruhsatı (7205) sert elemeleri.
2. AİS'e Hazır Robot Satırı, Kopyalama ve Yazdırma
   - Kalın 9 haneli ÖSYM Kadro Kodu + tek tıkla "Kopyala" butonu.
   - Kağıt baskıda her satırda [ ] işaret kutusu; kesilmeyen kurum/nitelik metinleri.
   - "Tüm Listeyi Kopyala" çıktısından internal "osym-" öneki temizlendi.
3. Dinamik Kontenjan Dağılımı & Atama Analizi (Kıyasla sekmesi)
   - Chart.js halka grafiği, düzey bazlı kartlar ve canlı KPSS-2026/2 takvim şeridi.
   - Din Hizmetleri ve Mimar kategorileri eklendi.
4. Performans, Tutarlılık ve Hata Düzeltmeleri
   - osym_kadrolar.json ve nitelik_kodlari.json minify edildi (~470 KB tasarruf).
   - #liveGuideAlert aktif KPSS-2026/2 tarihini gösterecek şekilde düzeltildi.
   - Puansız (0) robot çalıştırma ve özet sayacı düzeltildi.
   - Arama kutusunda ÖSYM kodu / SBB Kayıt No + Türkçe karaktersiz (asciiFoldTr) arama.
   - manifest.json "Tercih Robotu" kısayolu #simulator olarak düzeltildi.
   - scripts/canli_veri_cek.py kalıcı hashlib.md5() ID'lere geçirildi + minify çıktı.
   - 2 ilçe yazımı, A.Ş. / T.C. kısaltmaları ve 162 kesik nitelik başlığı temizlendi.
   - robots.txt, sitemap.xml ve viewport-fit=cover + inputmode="decimal" eklendi.
   - sw.js: isrehberim-v1.0.23

GITHUB'A YÜKLENECEK DOSYALAR:
- index.html
- sw.js
- manifest.json
- robots.txt (yeni)
- sitemap.xml (yeni)
- README.txt
- data/osym_kadrolar.json
- data/nitelik_kodlari.json
- scripts/canli_veri_cek.py
- scripts/osym_kilavuz_donusturucu.py

v1.0.23 Yenilikleri:
- Kırık resmî bağlantılar güncellendi: ÖSYM Duyurular (https://osym.gov.tr/) ve Kariyer Kapısı (https://kariyerkapisi.gov.tr/isealim).
- Özel Sektör sekmesine belirgin "Ara ve Listeyi Yenile" ve "Temizle" butonları eklendi; Enter tuşu ve buton sonuç listesine kaydırıyor.
- Akıllı Tercih Robotu (Öncelikli Şehirler), Profil (Tercih Edilen İller), Özel Sektör arama, Kamu arama ve İşveren şehir alanlarına tıklanabilir otomatik tamamlama öneri listeleri eklendi.
- Nitelik Kodu Bulucu Türkçe karakter/yazım toleranslı aramaya geçirildi (dökümantasyon ↔ dokümantasyon dahil).
- Küçük imla ve tutarlılık düzeltmeleri (Resmî) yapıldı.

v1.0.22 Yenilikleri:
- İmza İşRehberim açılış animasyonu (hızlı açılışta 1,5 sn, yavaş internette kesintisiz döngü, Hareketi Azalt destekli).
- Her yeni açılışta varsayılan olarak Kamu İlanları sekmesinden başlama (manifest kısayolları hariç).
- Kıyasla sekmesinde EKPSS / KPSS / Tümü seçimine göre dinamik takvim şeridi.
- Service Worker ağ zaman aşımı (4,5 sn) ve çevrimdışı yedek ekran iyileştirmesi.
- Dinamik son başvuru tarihi sıralaması (getRemainingDays), #robot hash yönlendirmesi ve manifest kısayol ikonları.
