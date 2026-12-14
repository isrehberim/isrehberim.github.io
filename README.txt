İŞREHBERİM (v1.0.5) - KURULUM VE GÜNCELLEME REHBERİ
====================================================

1. BU PAKETTEKİ GÜNCEL DOSYALAR
- index.html: Canlı özel sektör ilanlarını (data/ozel_ilanlar.json) ve onaylı işveren ilanlarını otomatik okur; "+ İşveren İlanı Ver (Ücretsiz)" modalı eklendi.
- sw.js: Çevrimdışı önbellek sürümü v1.0.5'e güncellendi.
- scripts/canli_veri_cek.py: ÖSYM, Kariyer Kapısı, Resmî Gazete, Engelsiz İŞKUR durum kontrolü + Jooble TR, Careerjet TR, Remotive ve Remote OK ilan toplayıcı (çift ilan engelleme ve güvenlik filtreli).
- .github/workflows/guncelle.yml: Her sabah 08:00 (TSİ) otomatik çalışan GitHub Actions görevi.

2. TELEFONDAN GITHUB'A GÜNCELLEME
- index.html, sw.js ve scripts/canli_veri_cek.py dosyalarını GitHub deponuza yükleyin.
- Android telefonda ".github" klasörü gizli görünebileceği için, .github/workflows/guncelle.yml dosyasını GitHub üzerinde "+ -> Create new file" deyip dosya adına ".github/workflows/guncelle.yml" yazarak içeriği yapıştırıp kaydedebilirsiniz.

3. İSTEĞE BAĞLI API ANAHTARLARI (JOOBLE & CAREERJET)
- Remotive, Remote OK ve Kamu kaynak kontrolleri hiçbir anahtar olmadan hemen çalışır.
- Jooble Türkiye veya Careerjet Türkiye anahtarı aldığınızda GitHub deponuzda:
  Ayarlar (Settings) -> Secrets and variables -> Actions -> New repository secret
  ekranından JOOBLE_API_KEY ve CAREERJET_AFFID adıyla ekleyebilirsiniz.

4. MAKSİMUM GÜVENLİ İŞVEREN İLAN SİSTEMİ
- Uygulamadaki "+ İşveren İlanı Ver" butonu doğrudan yayın yapmaz; onay talebi e-posta olarak size gelir.
- İsterseniz bir Google Form + Google E-Tablo oluşturup "Web'de Yayınla (CSV)" linkini index.html içindeki EMPLOYER_CONFIG.approvedSheetCsvUrl alanına yapıştırabilirsiniz. Yalnızca "Durum" sütununda "Onaylandı" yazan ve güvenlik filtresinden geçen ilanlar sitede görünür.
