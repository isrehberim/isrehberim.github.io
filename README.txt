İşRehberim v1.0.24
==================

Bu paket masaüstü ve mobil tarayıcılarda çalışan, telefona kurulabilen bir web uygulamasıdır (PWA). Android ve iOS için ayrı mağaza uygulaması içermez.

Kurulum
-------
1. Mevcut GitHub deposunun bir yedeğini alın. Özellikle data klasöründeki kendi güncel kayıtlarınızı koruyun.
2. ZIP içeriğini deponun köküne çıkarın. .github, assets, data, icons, scripts ve tests klasörlerini de ekleyin.
3. GitHub Pages ayarlarında yayın kaynağını ve dalı kontrol edin. Değişiklikleri kaydedip yayın tamamlandıktan sonra siteyi açın.
4. İlk açılışı internet bağlantısıyla yapın. Tarayıcı destekliyorsa uygulama menüsünden telefona kurabilirsiniz. Eski sürüm görünürse sayfayı yenileyin ve açık uygulamayı yeniden başlatın.

Yerelde çalıştırma
------------------
Paket klasöründe Python 3 ile python -m http.server 8000 komutunu çalıştırın.
Tarayıcıda http://localhost:8000 adresini açın. Çevrimdışı özellikler HTTPS veya localhost gerektirir. HTML dosyasını doğrudan açmak tüm özellikleri çalıştırmaz.

Kontroller
----------
Node.js 18+ ve Python 3.11 ile paket kökünde aşağıdakileri çalıştırın.
  node --test tests/quality.test.cjs tests/worker.test.cjs
  python -m unittest discover -s tests -p "test_*.py"
GitHub Actions aynı testleri otomatik çalıştırır. PDF dönüştürme için ayrıca pdfplumber gerekir.

Puanlar ve koşullar
-------------------
Profilde öğrenim düzeyinizi, puan türünüzü ve nitelik kodlarınızı girin. Beyanla uyumlu sonucu yalnızca girilen bilgilerle yapılan ön değerlendirmedir. Eksik veya bilinmeyen koşullar kontrol gerektirir. Robot otomatik olarak yalnızca beyanla uyumlu kayıtları ekler. Kontrol gerektiren kayıtları elle eklerken uyarı gösterilir. Başvuru öncesinde resmî kılavuzu ve tüm özel koşulları mutlaka okuyun.

Eski taban değerleri kaynakları doğrulanıncaya kadar karşılaştırma ve robot sıralamasında kullanılmaz. Bunlar listelerde doğrulanmamış eski kayıt olarak işaretlenir. Doğrulanan geçmiş puanlar bile gelecek yerleştirmeyi garanti etmez. Geçmiş sonuçların kurum, unvan, il, ilçe, nitelik, sınav ve puan türü bakımından eşleşmesini kontrol edin.

Doğrulanmış taban kaydı ekleme
-----------------------------
İlgili kadro nesnesinin cutoffEvidence alanına resmî sonuç incelendikten sonra verified, source, period, sourceJobCode, targetJobId, matchMethod, exam, eduLevel, scoreType ve score alanlarını ekleyin. source HTTPS ÖSYM adresi olmalı, sourceJobCode sonuçtaki 9 haneli kodu taşımalı, targetJobId kadronun id değeriyle eşleşmeli, matchMethod reviewed olmalıdır. Dönüştürücüyle taşımak için kurum, unvan, city, district ve qualCodes alanlarını da birebir eşleştirin. Her kaydı tek tek doğrulayın.

Veri güncelleme
---------------
GitHub Actions içindeki İşRehberim Canlı İlan Güncellemesi zamanlanmış olarak çalışır. Depoya yazma izni ve gerekiyorsa JOOBLE_API_KEY ile CAREERJET_AFFID gizli değerlerini ayarlayın. Kaynak taraması başarısız veya eksikse son başarılı kamu verisi korunur ve eski olduğu belirtilir. Özel ilan kaynaklarının erişimi ve kullanım koşulları sağlayıcıya bağlıdır.

ÖSYM PDF dönüştürücüsünün kullanım bilgisi scripts/osym_kilavuz_donusturucu.py dosyasının başındadır. Yeni kılavuzu yayımlamadan önce çıktıyı ve nitelikleri resmî belgeyle kontrol edin. Dönüştürme bir resmî doğrulama işlemi değildir.

Sınırlamalar
------------
Gerçek Android ve iPhone cihazlarında kurulum, bildirim ve ekran okuyucu testleri ayrıca yapılmalıdır. Canlı kaynakların erişimi, zamanlanmış işlerin çalışması ve tarayıcıların bildirim desteği dış koşullara bağlıdır. Uygulama bağımsız bir bilgilendirme aracıdır. Resmî ilan ve kılavuzlar bağlayıcıdır.


Bu Sürümde Öne Çıkanlar (v1.0.24)
---------------------------------
- Canlı v1.0.23 düzeltmelerinin tamamı ve yerel Tailwind CSS / Chart.js varlıkları korundu.
- Şehir kutularındaki varsayılan "Tümü" yazısı kaldırıldı (boş = tüm Türkiye; tıklandığında 81 il hemen açılır).
- Öğrenim düzeyi değişince EKPSS/KPSS puan türü otomatik güncellenir, eski düzeyin puan ve sıralamaları kutudan temizlenir.
- Kelime bazlı + Türkçe karakter/tire/eş anlamlı toleranslı arama (Nitelik Kodu Bulucu, öneri kutuları ve Bölümüne Göre Öner).
- Bölümüne Göre Öner yalnızca öğrenim/bölüm kodlarını ekler (6xxx belge kodlarını otomatik eklemez).
- Kalan 5 öneri kutusu eklendi (Mezuniyet Bölümü, Meslek Lisesi Alan/Dal, Profil/Robot Nitelik Kodları, İşveren Pozisyon Başlığı).
- Kaydedilenler sekmesinin ilk geçişte yenilenme hatası giderildi.
- Yapışkan başlık dışına "Tanıtım (Nasıl Çalışır?)" ve "Öneri / Şikâyet Bildir" şeridi eklendi.
- 24 Aralık 2026 sonrası KPSS-2026/2 durumu ve Robot Prova Modu bildirimi otomatikleşti.
- "Faz 3 — Gerçek Veri" ve "Geliştirici: Veri İçe Aktar" ifadeleri sadeleştirildi; sitemap lastmod 2026-12-21 olarak güncellendi.
