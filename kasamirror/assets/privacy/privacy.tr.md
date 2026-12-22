# KASA Mirror — Gizlilik Politikası

Sürüm 3.4 | KASA Mirror 1.3.0 | KASA Mirror 1.3.0 yayımlandığında yürürlüğe girer

## 1. Gizlilik yaklaşımımız

KASA Mirror, Android cihazınızın ekranını Windows bilgisayarınızda görüntülemenizi ve kontrol etmenizi sağlayan ücretsiz, açık kaynaklı bir uygulamadır.

KASA Mirror, geliştirici adına hiçbir kullanıcı verisi toplamaz. Ekranınız, sesiniz, dosyalarınız, yazdığınız metinler, cihaz bilgileriniz ve kullanım alışkanlıklarınız geliştiriciye gönderilmez. Hesap açmanız gerekmez. Uygulamada reklam, takip, kullanım analizi veya telemetri yoktur. Geliştirici, KASA Mirror için sunucu ya da bulut hizmeti işletmez.

Uygulama, seçtiğiniz işlevleri yerine getirmek için verilerinizi kendi cihazlarınızda işler. Harici bir yapay zekâ ajanı kullanıldığında ajana dönen bilgiler aşağıda açıklandığı şekilde cihazlarınız dışında da işlenebilir.

## 2. Uygulama verilerinizi nasıl işler?

Ekran, ses ve kontrol. Ekranınız ve açıksa sesiniz, USB veya yerel ağ üzerinden bilgisayarınıza iletilir. Ekran görüntüsü veya kayıt istemediğiniz sürece kayıt olarak saklanmaz. Geçici ajan inceleme görüntüleri aşağıda ayrıca açıklanmıştır. Fare, klavye ve yazdığınız metin telefona iletilir; uygulama yazdıklarınızı kaydetmez. Yansıtılan ekranda özel içerikler ve bildirimler de görünebilir. Android'in koruduğu ekranlar görüntülenemeyebilir; KASA Mirror bu korumaları aşmaz. Yansıtma sırasında telefonun fiziksel ekranını karartabilir, yansıtılan ekranı bilgisayarınızda görmeye devam edebilirsiniz. Bu işlem Android’in ekran korumasını aşmaz veya ekran kapanma süresi ayarını değiştirmez. Yalnızca kullanmaya yetkili olduğunuz cihazları bağlayın.

Pano. Bilgisayarınızdan telefona metin yapıştırdığınızda telefonun mevcut pano içeriği değişebilir ve yeni metin orada kalabilir. Telefondan metin istediğinizde bilgisayarın pano içeriği değişebilir. Uygulama iki panoyu sürekli izlemez veya eşitlemez. Ajanın inceleme ve yakalama komutları ilgili araçla açıkça istenmedikçe bilgisayarın panosunu değiştirmez.

Cihaz bilgileri. Cihaz adı, model, seri numarası, Android sürümü, cihaz türü ve ekran ölçüleri cihazları listelemek ve bağlantıyı yönetmek için yerel olarak kullanılır.

Kablosuz bağlantı. Android 11 ve üzerindeki kablosuz bağlantı, Android'in şifreli kablosuz hata ayıklama özelliğini kullanır. Eşleştirme kodları saklanmaz. Uygulama yerel ağda daha önce bu bilgisayarla eşleştirilen cihazları arayabilir ve yeniden bağlanabilir. Google'ın Android bağlantı aracı (ADB) ile şifresiz kablosuz bağlantı kurulmaz.

Dosya aktarımı. Dosyalar telefon ile bilgisayar arasında veya bilgisayarınız üzerinden iki telefon arasında doğrudan aktarılır. Dosya bütünlüğü kontrol edilir. Elle yapılan dosya silme ve değiştirme işlemleri onay sorar; kesme, yalnız başarıyla doğrulanmış aktarım sonrasında dosyayı taşır. Ajan bağlantısını kullanan yerel bir program da bu dosya kontrollerini, onay pencereleri dahil, sizden ayrı bir onay almadan kullanabilir. Dosyalar ve dosya bilgileri geliştiriciye gönderilmez.

Ekran görüntüleri ve kayıtlar. Elle aldığınız ekran görüntüleri ve seçtiğiniz ekran bölgeleri bilgisayarınızın panosuna kopyalanır ve seçtiğiniz klasöre PNG olarak kaydedilir. Ajan aracılığıyla istediğiniz görüntüler de bu klasöre kaydedilir, ancak istemediğiniz sürece bilgisayarın panosunu değiştirmez. Tek cihazdan alınan ekran görüntülerinin ve kayıtların dosya adında cihaz adı ve zaman bilgisi bulunur. Yansıtılan tüm cihazlardan birlikte görüntü veya kayıt aldığınızda ekranları tek bir PNG veya MP4 dosyasında birleştirilir; toplu dosyanın adında ayrı ayrı cihaz adları bulunmaz. Başlattığınız video kayıtları seçtiğiniz klasöre MP4 olarak kaydedilir. Tek cihaz kayıtları desteklenen cihazlarda ses içerebilir; toplu video kayıtları sessizdir.

APK kurulumu. Bilgisayarınızdaki bir Android uygulama paketini (APK) kurmak istediğinizde KASA Mirror onayınızı ister ve paketi ADB aracılığıyla seçilen telefona kurulum için gönderir. Kurulu uygulamanın sürümünü okuyabilir ve istediğinizde uygulamayı açabilir. Kurulum mevcut bir uygulamayı güncelleyebilir; Mirror bu özelliği uygulamaların sürümünü düşürmek veya uygulamaları kaldırmak için kullanmaz. Paket geliştiriciye gönderilmez.

Telefon ayarları. Döndürme özelliği ilgili telefon ayarlarını değiştirebilir. Uygulama önceki değerleri hatırlar ve bağlantı mümkün olduğunda geri yükler. Bağlantı kesilirse veya uygulama beklenmedik biçimde kapanırsa döndürme ayarındaki değişiklik bir sonraki bağlantıya kadar kalabilir. Android’in izin vermediği değişiklikler yapılmaz; sizin sonradan yaptığınız ayarlar korunur.

Ekranı açık tutma. Bu özellik etkinleştirildiğinde uygulama, yansıtma yapılmasa bile USB veya yerel ağ üzerinden bağlı telefonunuza düzenli olarak kullanımda olduğu sinyalini gönderir. Sinyallerin gönderilme sıklığını belirlemek için telefonun o anda geçerli ekran kapanma süresini okur. Ekran kapanma süresi ayarını veya şarj sırasında ekranı açık tutan geliştirici ayarını değiştirmez; telefonun kilidini açmaz veya uyku durumundaki telefonu uyandırmaz. Sinyaller kesildiğinde telefon kendi ekran kapanma süresine ve güç ayarlarına göre çalışır. Mirror’ın önceki bir sürümünden güncelleme yapıldığında uygulama, önceki sürümün kaydettiği özgün ekran kapanma süresini yalnızca geçerli değer hâlâ Mirror’ın önceden ayarladığı değerle aynıysa geri yükleyebilir. Sonradan sizin değiştirdiğiniz sürenin üzerine yazılmaz. Telefona ulaşılamıyorsa geri yükleme kaydı ulaşılana kadar yerel olarak saklanır.

Yapay zekâ ajanları. Bağlantı yönetimi, bilgisayarınızda zaten kurulu veya yapılandırılmış desteklenen ajan programlarını algılar. Bağla seçeneğini kullandığınızda seçtiğiniz programın ayarlarına yerel bir araç kaydı ekler. KASA Mirror hesap bağlamaz, sağlayıcı girişi veya API anahtarı istemez, ajan programı kurmaz ve yapay zekâ sağlayıcılarına doğrudan bağlanmaz. KASA Mirror, diğer programların kendi pencerelerini ve bağlı telefonları inceleyip kullanabilmesi için yerel bir bağlantı sunar. Bu programlar görüntüleri, görünür kontrolleri ve metinleri, pano metnini, kullanılabilir telefon uygulamalarını, cihaz bilgilerini, dosya listelerini ve dosya işlemlerini isteyebilir; giriş yapabilir ve normal Mirror işlevlerini kullanabilir. Ekrandaki kontrollerin listesi yalnızca gerektiğinde istenir. Uygulama Android'in ekran korumasını kontrol eder, korunan ekranlarda listeyi döndürmez ve parola alanlarının metnini listeden çıkarır. Diğer görünür içerik ve pano metni, Android'in hassas olarak işaretlediği pano metni dahil, yine de hassas bilgi içerebilir. Yerel bağlantı aynı Windows kullanıcı hesabında çalışan programlar için tasarlanmıştır ve uzak bağlantıları reddeder. Bu hesapta çalışan her yerel program bağlantıyı kullanabilir, KASA Mirror'ı başlatabilir ve sizden ayrı bir onay almadan normal işlevlerini kullanabilir. Ajanları ayrı ayrı doğrulamaz veya ajana özel izinler uygulamaz; bu erişimi kapatan bir anahtar yoktur. Bağlantı yönetimi desteklenen ajan programlarına Mirror kaydını ekler veya kaldırır; alttaki bağlantıya erişim iznini vermez ya da iptal etmez. Yalnızca güvendiğiniz yazılımları kullanın.

Ajan inceleme görüntüleri. Sürekli MCP bağlantısı üzerinden dönen görüntüler bellekten gönderilir; Mirror bunları dosyaya yazmaz. Tek komutlu konsol kullanımı kendi yerel klasöründe geçici görüntü dosyaları oluşturur; bunlar Mirror çalışırken normalde beş dakika içinde veya ajan işi bitirdiğinde kaldırılır. Kalan inceleme dosyaları açılışta ve normal kapanışta temizlenir; bağımsız kaldırıcı da bunları temizler. Silinemeyen dosyalar yeniden denenir. Store sürümü kaldırıldığında bu ayrı inceleme klasörünün temizlenmesi doğrulanmamıştır. Açıkça istediğiniz ve kaydedilen ekran görüntüleri ile kayıtlar bu otomatik temizliğe dahil değildir. Ajan, Mirror'dan bağımsız olarak kendi kopyalarını tutabilir.

## 3. Yerel veriler ve tercihler

Dil, tema, pencere ve ekran tercihleri, kayıt ve aktarım klasörleri, güncelleme ayarları ve telefon başına tercihler bilgisayarınızdaki uygulama veri klasöründe saklanır. Eşleştirilmiş cihazların adları ve seri numaralarının kendisi yerine tek yönlü özetleri yerel olarak hatırlanır. Uygulama günlük dosyası oluşturmaz ve kendi bulut eşitlemesini kullanmaz.

Bir ajan için Bağla veya Bağlantıyı kes seçeneğini kullandığınızda Mirror o programın ayarlarındaki kendi kaydını okur ve günceller. Yerel yardım veya kullanım rehberi dosyaları oluşturabilir ve sonraki temizlik için kendi eklediği kayıtların bilgisini tutar. Ajanları taramak yalnızca kurulum ve yapılandırma durumunu okur. Diğer ayarlar kasıtlı olarak değiştirilmez.

Google'ın bağlantı aracını indirmeyi kabul ederseniz araç ve lisans kabulünüzün kaydı da bilgisayarınızda saklanır. Kaydettiğiniz dosyalar seçtiğiniz konumlarda kalır.

## 4. Cihazda kalan bileşenler

Yansıtma için veya ekranı açık tutma özelliği etkinleştirildiğinde telefonunuzun geçici klasörüne kişisel veri içermeyen bir yardımcı program kopyalanır. Bağlantı izninizle çalışır. Yansıtma yapılmadığında ekranı açık tutma özelliği, video iletmeyen geçici bir kontrol oturumu kullanabilir. Yardımcı program oturumu sona erdiğinde durdurulur; yalnızca kontrol amaçlı oturum ayrıca 60 saniye boyunca kontrol mesajı gelmediğinde sona erer. Yardımcı programın dosyası otomatik silinmez. ADB, uygulama kapandıktan sonra bilgisayarınızda çalışmaya devam edebilir. Windows, Android ve ADB kendi bağlantı izinlerini ve eşleştirme kayıtlarını tutabilir. Bunlar KASA Mirror'ın denetiminde değildir.

## 5. İnternet bağlantıları ve üçüncü taraflar

Güncellemeler. Microsoft Store dışından edinilen KASA Mirror, yeni sürümleri kontrol etmek için GitHub'a bağlanır. Otomatik kontrol varsayılan olarak günde bir kez yapılır; sıklığını ve saatini değiştirebilir, kapatabilir veya istediğiniz zaman elle kontrol edebilirsiniz. GitHub'a hesap, cihaz kimliği veya kullanıcı içeriği gönderilmez; GitHub bağlantının IP adresini ve zamanını görebilir. KASA'nın kendi güncelleme sistemi otomatik indirme veya kurulum yapmaz. Yeni sürüm varsa güncelleme düğmesi resmi yayın sayfasını açar. Microsoft Store sürümünün güncellemelerini Store kendi ayarlarına göre yönetir; bu sürüm GitHub'a güncelleme sorgusu göndermez.

Google bağlantı aracı. Bilgisayarınızda uyumlu ve güvenilir bir ADB varsa yeniden indirilmez. Aksi hâlde Google'ın Android SDK Lisans Sözleşmesi'ni kabul ederek kurulum sırasında veya daha sonra indirebilirsiniz. KASA Mirror bu amaçla Google'a yalnızca indirmeyi başlattığınızda bağlanır. İndirilen aracın bütünlüğü ve Google LLC dijital imzası doğrulanır. Google bağlantı bilgilerinizi, örneğin IP adresinizi, işleyebilir.

Yerel bağlantılar ve diğer hizmetler. Mirror'ın kendi ekran, ses ve dosya aktarımları cihazlarınız arasında kalır. Harici yapay zekâ ajanları bilgileri kendi yazılımları veya çevrimiçi hizmetlerinde işleyebilir; sağlayıcılarına gönderebilir ve geçmişlerinde, günlüklerinde veya dosyalarında saklayabilir. Bu, Mirror'ın kendi internet bağlantılarından ayrıdır. Mirror bu hizmetleri, onların gizlilik politikalarını veya saklama sürelerini denetleyemez. Bağlantıları korumaya yönelik önlemler vardır; güvenlik cihazlarınızın ve ağınızın güvenliğine de bağlıdır. Üçüncü taraf bileşenlerin lisansları kurulumla birlikte sunulur. Microsoft Store, WinGet, GitHub ve diğer indirme siteleri kendi gizlilik politikalarını uygular. Politika GitHub Pages üzerinden sunulursa ziyaret bağlantı bilgileri GitHub tarafından işlenebilir; politika sayfasında reklam veya analiz betiği bulunmaz.

Windows pano eşitlemesi, OneDrive veya benzer hizmetleri kendiniz etkinleştirdiyseniz panoya kopyalanan içerik ya da seçtiğiniz klasörlere kaydedilen dosyalar bu hizmetler tarafından eşitlenebilir. KASA Mirror bu eşitlemeyi başlatmaz veya yönetmez.

## 6. Verileriniz sizin kontrolünüzde

Ekran görüntüleri, kayıtlar ve kopyaladığınız dosyalar siz silene kadar seçtiğiniz konumlarda kalır. Uygulamanın kaldırılması bunları silmez.

KASA Mirror'ı kaldırdığınızda uygulamanın ayarları ve tercihleri, önbelleği ve geçici dosyaları, indirdiği ADB aracı ve lisans kabulünüzün kaydı silinir. Bunları saklama seçeneği yoktur. Kurulum dosyasıyla (Setup) kurulan sürümde bunları kaldırıcı siler; indirilen ADB kopyası hâlâ çalışıyorsa önce kapatır. Uygulama veri klasöründe uygulamaya ait olduğunu tanıyamadığı dosyaları yerinde bırakır. Microsoft Store sürümü olağan uygulama verilerini ayrı paket veri alanında tutar; uygulamayı kaldırdığınızda Windows bu alanı siler. Geçici ajan inceleme dosyaları ayrı bir yerel klasör kullanır; Store sürümünün kaldırılması sırasında bu klasörün ve harici ajan kayıtlarının otomatik temizlenmesi doğrulanmamıştır. Bir sürümün kaldırılması diğer sürümün verilerini silmez.

Bağımsız kurulum ve kaldırma aracı kendi görünmez ajan yardımcı işlemlerini kapatır. Bağımsız sürüm kaldırılırken Mirror, kendisinin eklediği ajan kayıtlarını ve uygun olduğunda değiştirilmemiş kullanım rehberi dosyalarını kaldırmaya çalışır. Başka şekilde eklenen kayıtlar, değiştirilmiş dosyalar ve ajanın kendi geçmişi veya kopyaları otomatik silinmez. Ajanın ayarlarından Mirror kaydını kaldırabilirsiniz; bu, diğer yerel programlar için erişim kısıtlaması değildir.

Diğer ADB kurulumları, ADB'nin kendi bağlantı anahtarları ve kayıtları, Windows'un tuttuğu kayıtlar ve telefonunuzdaki yardımcı dosya silinmez.

Bağlantı izinlerini telefonunuzdan istediğiniz zaman iptal edebilir; ses, ekran görüntüsü, kayıt, klasör tercihleri ve güncelleme kontrollerini kendiniz yönetebilirsiniz. Harici ajan kullanmamayı seçebilir, ajanları durdurabilir veya bağlantılarını kesebilir ve telefonun hata ayıklama iznini iptal edebilirsiniz. Ajan bağlantısını kesmek yerel ajan arayüzünü kapatmaz; diğer yerel yazılımların Mirror üzerinden telefonu kullanmasını önlemek için telefonun bağlantı iznini iptal edin ve güvenilir bir Windows ortamı kullanın.

## 7. İletişim

Geliştirici: Emre Doğan

Destek: kasafamilyapps@gmail.com

Destek, öneri ve şikâyetleriniz için bize e-posta gönderebilirsiniz. Paylaştığınız bilgiler, mesajınızı değerlendirmek ve yanıtlamak amacıyla kullanılır.

Bu politika, uygulamanın veri işleme biçimi değiştiğinde güncellenir. Türkçe ve İngilizce metinler aynı içeriği açıklar.
