İşRehberim — v1.0.26 Sürüm Notu
Tarih: 22 Aralık 2026

Doğrulanmış Veri Kaynağı (değişmedi, GitHub'da kalıcı):
- KPSS-2026/2: 1.822 kadro (Tablo-1: 184, Tablo-2: 656, Tablo-3: 982 — resmî PDF'lerle 0 fark)
- 2026-EKPSS: 978 kadro (Lisans: 555, Ön Lisans: 164, Ortaöğretim: 223, Kura: 36)
- Doğrulanmış ÖSYM taban puanı: 2.398 / 2.800 (9 resmî minmax PDF'den)

v1.0.26'da Yapılan Düzeltmeler:
1. computeEligibility genel kod düzeltmesi: 1001/2001/3001/4001 otomatik eklenir (612 genel kadronun yanlış elenmesi bitti).
2. getRobotDraftProfile senkronizasyonu: Profil kaydedildiğinde Robot artık eski kutu değerlerini değil state.profile verisini okur.
3. Robot final sıralama + uyarı: Strateji seçilen 30 kadroyu belirler; diziliş yüksek taban üstte olacak şekilde yapılır.
4. SSS #1 (6225): Resmî KPSS-2026/2 Madde 3.9'a göre düzeltildi; tüm SSS maddelerine resmî PDF bağlantısı eklendi.
5. guncelle.yml düzeltmesi: Eksik eski test komutları yerine python3 tests/kontrol.py çalıştırılır.
6. tests/kontrol.py: Gerçek data/osym_kadrolar.json üzerinde 1001/2001/3001/4001 uygunluk testi eklendi.
7. guvenliUrl(): 6 harici bağlantı noktasında yalnızca https:// kabul edilir.
8. Dinamik KPSS-2026/2 tarihi: Üst kart tarih dolunca otomatik Arşiv Referansı moduna geçer.
9. Erişilebilirlik & temizlik: legalModal odak yönetimi, feedbackModal Esc, E-posta etiketi, saveState hata uyarısı, kullanılmayan 2 yardımcı fonksiyon temizlendi.
10. sw.js önbellek sürümü: isrehberim-v1.0.26.

Yüklenecek Dosyalar (data/ klasörüne dokunmayın):
- Kök dizine: index.html, sw.js, README.txt
- tests/: kontrol.py
- .github/workflows/: guncelle.yml
