# KASA Mirror — Gizlilik Politikası

Sürüm 3.2 | KASA Mirror 1.0.0 | 1 Aralık 2026

## 1. Gizlilik yaklaşımımız

KASA Mirror, Android cihazınızın ekranını Windows bilgisayarınızda görüntülemenizi ve kontrol etmenizi sağlayan ücretsiz, açık kaynaklı bir uygulamadır.

KASA Mirror, geliştirici adına hiçbir kullanıcı verisi toplamaz. Ekranınız, sesiniz, dosyalarınız, yazdığınız metinler, cihaz bilgileriniz ve kullanım alışkanlıklarınız geliştiriciye gönderilmez. Hesap açmanız gerekmez. Uygulamada reklam, takip, kullanım analizi veya telemetri yoktur. Geliştirici, KASA Mirror için sunucu ya da bulut hizmeti işletmez.

Uygulama, seçtiğiniz işlevleri yerine getirmek için verilerinizi kendi cihazlarınızda işler. Verileriniz sizin kontrolünüzde kalır.

## 2. Uygulama verilerinizi nasıl işler?

Ekran, ses ve kontrol. Ekranınız ve açıksa sesiniz, USB veya yerel ağ üzerinden bilgisayarınıza iletilir. Siz ekran görüntüsü almadıkça veya kayıt başlatmadıkça saklanmaz. Fare, klavye ve yazdığınız metin telefona iletilir; uygulama yazdıklarınızı kaydetmez. Yansıtılan ekranda özel içerikler ve bildirimler de görünebilir. Android'in koruduğu ekranlar görüntülenemeyebilir; KASA Mirror bu korumaları aşmaz. Yalnızca kullanmaya yetkili olduğunuz cihazları bağlayın.

Pano. Bilgisayarınızdan telefona metin yapıştırdığınızda telefonun mevcut pano içeriği değişebilir ve yeni metin orada kalabilir.

Cihaz bilgileri. Cihaz adı, model, seri numarası, Android sürümü, cihaz türü ve ekran ölçüleri cihazları listelemek ve bağlantıyı yönetmek için yerel olarak kullanılır.

Kablosuz bağlantı. Android 11 ve üzerindeki kablosuz bağlantı, Android'in şifreli kablosuz hata ayıklama özelliğini kullanır. Eşleştirme kodları saklanmaz. Uygulama yerel ağda daha önce bu bilgisayarla eşleştirilen cihazları arayabilir ve yeniden bağlanabilir. Google'ın Android bağlantı aracı (ADB) ile şifresiz kablosuz bağlantı kurulmaz.

Dosya aktarımı. Dosyalar telefon ile bilgisayar arasında veya bilgisayarınız üzerinden iki telefon arasında doğrudan aktarılır. Dosya bütünlüğü kontrol edilir. Onayınız olmadan mevcut dosyalar silinmez veya değiştirilmez. Dosyalar ve dosya bilgileri geliştiriciye gönderilmez.

Ekran görüntüleri ve kayıtlar. Aldığınız ekran görüntüleri veya seçtiğiniz ekran bölgeleri bilgisayarınızın panosuna kopyalanır ve seçtiğiniz klasöre PNG olarak kaydedilir. Dosya adında cihaz adı ve zaman bilgisi bulunur. Başlattığınız video kayıtları, desteklenen cihazlarda sesle birlikte MP4 olarak seçtiğiniz klasöre kaydedilir.

Telefon ayarları. Ekranı açık tutma ve döndürme özellikleri ilgili telefon ayarlarını değiştirebilir. Uygulama önceki değerleri hatırlar ve bağlantı mümkün olduğunda geri yükler. Bağlantı kesilirse veya uygulama beklenmedik biçimde kapanırsa değişiklik bir sonraki bağlantıya kadar kalabilir. Android'in izin vermediği değişiklikler yapılmaz; sizin sonradan yaptığınız ayarlar korunur.

## 3. Yerel veriler ve tercihler

Dil, tema, pencere ve ekran tercihleri, kayıt ve aktarım klasörleri, güncelleme ayarları ve telefon başına tercihler bilgisayarınızdaki uygulama veri klasöründe saklanır. Eşleştirilmiş cihazların adları ve seri numaralarının kendisi yerine tek yönlü özetleri yerel olarak hatırlanır. Uygulama günlük dosyası oluşturmaz ve kendi bulut eşitlemesini kullanmaz.

Google'ın bağlantı aracını indirmeyi kabul ederseniz araç ve lisans kabulünüzün kaydı da bilgisayarınızda saklanır. Kaydettiğiniz dosyalar seçtiğiniz konumlarda kalır.

## 4. Cihazda kalan bileşenler

Yansıtma için telefonunuzun geçici klasörüne kişisel veri içermeyen bir yardımcı program kopyalanır. Bağlantı izninizle çalışır ve oturum sonunda durur; dosya otomatik silinmez. ADB, uygulama kapandıktan sonra bilgisayarınızda çalışmaya devam edebilir. Windows, Android ve ADB kendi bağlantı izinlerini ve eşleştirme kayıtlarını tutabilir. Bunlar KASA Mirror'ın denetiminde değildir.

## 5. İnternet bağlantıları ve üçüncü taraflar

Güncellemeler. Microsoft Store dışından edinilen KASA Mirror, yeni sürümleri kontrol etmek için GitHub'a bağlanır. Otomatik kontrol varsayılan olarak günde bir kez yapılır; sıklığını ve saatini değiştirebilir, kapatabilir veya istediğiniz zaman elle kontrol edebilirsiniz. GitHub'a hesap, cihaz kimliği veya kullanıcı içeriği gönderilmez; GitHub bağlantının IP adresini ve zamanını görebilir. KASA'nın kendi güncelleme sistemi otomatik indirme veya kurulum yapmaz. Yeni sürüm varsa güncelleme düğmesi resmi yayın sayfasını açar. Microsoft Store sürümünün güncellemelerini Store kendi ayarlarına göre yönetir; bu sürüm GitHub'a güncelleme sorgusu göndermez.

Google bağlantı aracı. Bilgisayarınızda uyumlu ve güvenilir bir ADB varsa yeniden indirilmez. Aksi hâlde Google'ın Android SDK Lisans Sözleşmesi'ni kabul ederek kurulum sırasında veya daha sonra indirebilirsiniz. KASA Mirror bu amaçla Google'a yalnızca indirmeyi başlattığınızda bağlanır. İndirilen aracın bütünlüğü ve Google LLC dijital imzası doğrulanır. Google bağlantı bilgilerinizi, örneğin IP adresinizi, işleyebilir.

Yerel bağlantılar ve diğer hizmetler. Ekran, ses ve dosya aktarımı kendi cihazlarınız arasında kalır. Bağlantıları korumaya yönelik önlemler vardır; güvenlik cihazlarınızın ve ağınızın güvenliğine de bağlıdır. Üçüncü taraf bileşenlerin lisansları kurulumla birlikte sunulur. Microsoft Store, WinGet, GitHub ve diğer indirme siteleri kendi gizlilik politikalarını uygular. Politika GitHub Pages üzerinden sunulursa ziyaret bağlantı bilgileri GitHub tarafından işlenebilir; politika sayfasında reklam veya analiz betiği bulunmaz.

Windows pano eşitlemesi, OneDrive veya benzer hizmetleri kendiniz etkinleştirdiyseniz panoya kopyalanan içerik ya da seçtiğiniz klasörlere kaydedilen dosyalar bu hizmetler tarafından eşitlenebilir. KASA Mirror bu eşitlemeyi başlatmaz veya yönetmez.

## 6. Verileriniz sizin kontrolünüzde

Ekran görüntüleri, kayıtlar ve kopyaladığınız dosyalar siz silene kadar seçtiğiniz konumlarda kalır. Uygulamanın kaldırılması bunları silmez.

KASA Mirror'ı kaldırdığınızda uygulamanın ayarları ve tercihleri, önbelleği ve geçici dosyaları, indirdiği ADB aracı ve lisans kabulünüzün kaydı silinir. Bunları saklama seçeneği yoktur. Kurulum dosyasıyla (Setup) kurulan sürümde bunları kaldırıcı siler; indirilen ADB kopyası hâlâ çalışıyorsa önce kapatır. Uygulama veri klasöründe uygulamaya ait olduğunu tanıyamadığı dosyaları yerinde bırakır. Microsoft Store sürümü bu verileri kendi uygulama veri alanında tutar; uygulamayı kaldırdığınızda Windows bu alanı siler. Bir sürümün kaldırılması diğer sürümün verilerini silmez.

Diğer ADB kurulumları, ADB'nin kendi bağlantı anahtarları ve kayıtları, Windows'un tuttuğu kayıtlar ve telefonunuzdaki yardımcı dosya silinmez.

Bağlantı izinlerini telefonunuzdan istediğiniz zaman iptal edebilir; ses, ekran görüntüsü, kayıt, klasör tercihleri ve güncelleme kontrollerini kendiniz yönetebilirsiniz.

## 7. İletişim

Geliştirici: Emre Doğan

Destek: kasafamilyapps@gmail.com

Destek, öneri ve şikâyetleriniz için bize e-posta gönderebilirsiniz. Paylaştığınız bilgiler, mesajınızı değerlendirmek ve yanıtlamak amacıyla kullanılır.

Bu politika, uygulamanın veri işleme biçimi değiştiğinde güncellenir. Türkçe ve İngilizce metinler aynı içeriği açıklar.
