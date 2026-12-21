İşRehberim — v1.0.24 Final (Temiz v1.0.23 Tabanı + Doğrulanmış Resmî ÖSYM Taban Puanları)
Güncelleme: 21 Aralık 2026

Bu paket, v1.0.23'ün sorunsuz çalışan Robot ve arayüz tabanı üzerine yalnızca:
- İstenen işlevsel ve görünüm iyileştirmelerini,
- 9 resmî ÖSYM "En Küçük ve En Büyük Puanlar" PDF'inden doğrulanmış taban puan verilerini
ekleyerek hazırlanmıştır. Hiçbir kadro tahminî puanla doldurulmamış, hiçbir kadro Robot'tan çıkarılmamıştır.

Resmî PDF Veri Özeti (Toplam 3.856 satır, 3.761 dolu puan):
- 2026-EKPSS (02.02.2026): Lisans 555 (461 dolu, 94 boş), Ön Lisans 164 (164 dolu), Ortaöğretim 223 (223 dolu)
- KPSS-2026/1: Lisans 555 (554 dolu, 1 boş), Ön Lisans 410 (410 dolu), Ortaöğretim 141 (141 dolu)
- KPSS-2025/2 (07.01.2026): Lisans 990 (990 dolu), Ön Lisans 570 (570 dolu), Ortaöğretim 248 (248 dolu)

data/osym_kadrolar.json Eşleşme Özeti (Toplam 2.800 kadro):
- Doğrulanmış resmî taban puanlı kadro: 2.398 / 2.800
  * Resmî Birebir Kod (2026-EKPSS): 848
  * Aynı Kurum + İl + Unvan (KPSS-2026/1 & 2025/2): 981 (627 + 354)
  * Benzer İl + Unvan (KPSS-2026/1 & 2025/2): 569 (373 + 196)
- Boş Kalan Kontenjan (2026-EKPSS Lisans, '--'): 94 (puan atanmadı)
- Sınavsız / Kura (2026-EKPSS/Kura): 36
- Yeni Açılan Kadro (eşleşme yok): 272 (lastCutoff: null, Robot'ta "Yeni Açılan Kadro" olarak korunur)

Yüklenecek Dosyalar:
- Kök dizine: index.html, sw.js, sitemap.xml, README.txt
- data/ klasörüne: osym_kadrolar.json, taban_puan_kaynaklari.json

Not: Önceki GPT tabanlı denemeden kalan quality.js, storage.js, accessibility.js, assets/, tests/ ve .github/workflows/quality.yml silinebilir.
data/, icons/, scripts/, manifest.json, robots.txt ve .github/workflows/guncelle.yml mutlaka korunmalıdır.
