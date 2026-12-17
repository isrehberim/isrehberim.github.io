İşRehberim — Kurulum ve Güncelleme Notu (v1.0.20)
================================================
Tarih: 17 Aralık 2026

BU SÜRÜMDE NELER DEĞİŞTİ?
1. KPSS-2026/2 Tercih Kılavuzu Tam Entegrasyonu (17–24 Aralık 2026, son saat 23:59)
   - Tablo-1 (Ortaöğretim / P94): 184 kadro, 568 kontenjan
   - Tablo-2 (Ön Lisans / P93): 656 kadro, 1.030 kontenjan
   - Tablo-3 (Lisans / P3): 982 kadro, 2.180 kontenjan
   - Toplam aktif KPSS-2026/2: 1.822 kadro, 3.778 kontenjan
   - KPSS-2026/1 ile birebir eşleşen 533 kadronun geçmiş taban puanı aktarıldı (uydurma/tahmini puan yok).
   - 2026-EKPSS (978 kadro, 36 Kura dahil) korundu -> Toplam: 2.800 kadro.
   - Nitelik kodları güncellendi: 1.190 -> 1.226 (+36 yeni, 34 güncellenen).

2. v1.0.20 İyileştirmeleri ve Hata Düzeltmeleri
   - Kamu sekmesinde aktif KPSS-2026/2 uyarı kartı (17–24 Aralık 2026).
   - Service Worker v1.0.20 ve çevrimdışı 503 güvenli yanıt yedeği.
   - manifest.json kısayolları (Robot, Kıyasla, Özel İş).
   - Canonical SEO etiketi ve geliştirici/bilgilendirme metin düzeltmeleri.
   - Nitelik Kodu Bulucu: Escape tuşuyla kapanma, yeniden açılışta sıfırlama ve aria-label.
   - Bildirim kutusu (toast) katman önceliği z-[70] (Nitelik Kodu Bulucu üstünde).
   - Mobil kayıt rozeti (2 haneli sayılarda rahat görünüm).
   - Virgüllü puan girişlerinde parseScore() desteği.
   - Canlı Resmî Gazete kayıtlı ilanlarının rozet sayımına dahil edilmesi.
   - Sağlık kategorisinde "att" yanlış eşleşmesi düzeltildi.
   - Yüksek kontrast modunda eksik arka plan/metin kuralları eklendi.
   - GitHub Actions workflow: concurrency, timeout-minutes ve git pull --rebase.

GITHUB'A YÜKLENECEK DEĞİŞEN DOSYALAR:
- index.html
- sw.js
- manifest.json
- README.txt
- data/osym_kadrolar.json
- data/nitelik_kodlari.json
- .github/workflows/guncelle.yml

Not: Güncellemeden sonra telefonda sayfayı aşağı çekip yenileyin veya tarayıcı sekmesini kapatıp tekrar açın.
