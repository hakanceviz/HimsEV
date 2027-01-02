# HimsEV

<img src="hims-logo.webp" alt="HIMS cihaz markası" width="120">

HIMS Charge için bağımsız, resmi olmayan Home Assistant entegrasyonu. HCDK-22-S ile bulut API üzerinden çalışır.

## HACS kurulumu
HACS > Özel depolar > `https://github.com/hakanceviz/HimsEV` > Integration. HimsEV entegrasyonunu indirip Home Assistant'ı yeniden başlatın. Ayarlar > Cihazlar ve Hizmetler > Entegrasyon Ekle > HIMS Charge.

## Özellikler
Voltaj, akım, güç, oturum enerjisi, sıcaklık, süre, şarj başlatma/durdurma ve akım ayarı. Cihaz aralığı 6–32 A; varsayılan yazılımsal sınır 20 A. Tek faz ve tek cihaz desteklenir.

## Uyarılar
Günlük kullanıma yönelik bağımsız entegrasyon. Her yeni sürümü kurulumdan sonra kendi cihazınızda doğrulayın. Akım komutunun bulut tarafından kabul edilmesi fiziksel akım doğrulaması değildir; kayıtlı akım gecikmeli olabilir. Yazılımsal sınır elektriksel koruma veya dinamik yük dengeleme değildir. Tesisatınıza uygun sınırı belirleyin. Bulut hizmeti ve internet gerekir. HIMS ile resmi bağlantısı yoktur. Kimlik bilgilerini veya tokenları hata bildirimlerinde paylaşmayın.

## 1.1.0 – Akıllı şarj (deneme sürümü)
Normal şarjı başlatın, net kapasiteyi, o andaki gerçek doluluğu ve hedefi girin. Hedefli şarj takibini başlat düğmesine basın. Sayaç başlangıcı bu anda alınır. İlk verim tahmini %90. Hedefe ulaşıldığında durdurma komutu gönderilir. Gerçek bitiş yüzdesini girip Verimliliği öğren düğmesine basarak sonraki oturum için tahmini güncelleyin. Araç profilini isimle kaydedip yükleyebilirsiniz. Planı iptal etmek fiziksel şarjı durdurmaz. Sayaç sıfırlanırsa veya şarj kesilirse plan belirsiz olarak işaretlenir; manuel kontrol gerekir. İnternet kesintisinde durdurma garanti değildir. Araç içi şarj sınırını ayrıca kullanın. Gerçek SOC okunmaz. 20 A varsayılan yazılımsal sınırdır.

## 1.2.0 test release
Automatic tracking starts on a charging transition; baseline is first observed energy. Automatic stop defaults off and requires manual confirmation via the existing arm button. Plug-and-charge write is not implemented pending physical verification.


## 1.2.2 – Akım komutu
Akım değişikliği sunucu tarafından kabul edilince işlem tamamlanır; fiziksel doğrulama normal sensör sorgularında devam eder. Komut otomatik tekrarlanmaz. Yeni sensörler: İstenen akım ve Akım komutu durumu.
- no_request: Henüz akım değişikliği istenmedi.
- pending: HIMS komutu kabul etti; doğrulama bekleniyor.
- measured_near_target: Aktif şarjda ölçülen akım istenen değere ±1 A yakın (bu, ayar değerinin kesin doğrulaması değildir).
- setting_confirmed: Aktif şarj yokken bulutun ayar cevabı istenen değerle eşleşti.
- unverified: 60 saniye sonra ölçüm/ayar doğrulaması yok; araç daha az akım çekebilir.
- over_target: 60 saniye sonrasında ölçüm istenen değerin 1 A üzerinde.
- over_limit: Doğrulama sırasında ölçüm yazılımsal sınırın üzerinde; şarjı kontrol edin.

Doğrulama durumu son komut içindir, sürekli bir elektriksel koruma değildir. Mevcut 6–32 A ve yapılandırılmış maksimum sınır denetimleri korunur. Anlık akım sensörü gerçek ölçümü gösterir; komut durumu bunu değiştirmez. Fiziksel doğrulama yoksa HIMS uygulamasını ve araç durumunu kontrol edin.


## 1.3.0 – Şarj raporları ve akım aralığı

- Cihazın 6–32 A aralığı Home Assistant'a bildirilir. Mevcut kurulum sınırı (varsayılan 20 A) komut gönderilmeden önce uygulanır. Entegrasyon seçeneklerinde yalnızca tesisatınızın uygunluğu doğrulanmışsa sınırı değiştirin. Voltaj birimi V, akım birimi A'dır.
- İstenen akım ile gerçek akım ayrı tutulur. Ayar alanı en son gönderilen isteği gösterirken anlık akım sensörü ölçülen akımı gösterir; istenen değer cihazın fiilen uyguladığı değerle eş anlamlı değildir.
- Şarj geçmişi `.storage/hims_history_<entry_id>` alanında yerel olarak saklanır (son 3000 biten oturum ve aktif oturum). Gözlenen başlangıç/bitiş, şebekeden alınan enerji, cihaz sayaç süresi, tepe güç, maksimum akım, maksimum cihaz sıcaklığı, örneklerin ortalama voltajı/akımı ve seçili profil kaydedilir. Başlangıç/bitiş ölçüm aralığına bağlıdır; bataryaya giren net enerji değildir.
- Tarih filtresi oturum başlangıcına göre işler; tarih aralığını aşan oturumun tamamı seçilen başlangıç tarihine dahil edilir. Sayaç sıfırlanması veya uzun telemetri boşluğu (90 s) kısmi kayıt oluşturur. İlk kurulumda sürmekte olan şarjın yalnızca gözlenen kısmı sayılır. Eski bulut geçmişi aktarılmaz.
- Rapor sorgusu Home Assistant'ın kimlik doğrulamalı WebSocket bağlantısı (hims_charge/history) üzerinden, ilgili enerji sensörünün okuma yetkisiyle yapılır. Panel için verilen V24 YAML kullanılabilir.
- Mevcut cihaz ve varlık kimlikleri ile akıllı şarj ayarları korunur.

### Kontrol listesi
1. Güncelleme öncesi Home Assistant yedeği alın.
2. HACS üzerinden yükleyip Home Assistant'ı yeniden başlatın.
3. Aktif şarj sırasında 6–20 A aralığından güvenli bir değer seçin, uygulamadan ve gerçek akımdan kontrol edin.
4. Bir oturumun bitmesini bekleyin ve raporlar bölümünde doğru tarih/enerji gösterildiğini kontrol edin.
5. Otomatik durdurma ve internet kopması davranışını kontrollü olarak doğrulayın. Yalnızca yazılım denetimine güvenmeyin; cihaz/araç ve tesisat korumaları gereklidir.


## 1.4.0 – Tek anahtarla hedefli şarj
- Panel V26 ile **Hedefli şarj** anahtarı (mevcut `auto_stop` / Hedefte otomatik durdur varlığı) bir sonraki oturumu kurar. Şarjdan önce araçtaki gerçek başlangıç yüzdesini, hedefi ve net kapasiteyi girin; anahtarı açın, ister kullanıcı başlatsın ister cihaz kendiliğinden başlasın.
- Plan açıldığında değerler sabitlenir. Her oturum bittiğinde, iptal edildiğinde veya güvenilir takip kesildiğinde plan otomatik kapanır; sonraki oturum için başlangıç yüzdesini yeniden girin. Planı kapatmak fiziksel şarjı durdurmaz; manuel durdurma her zaman mümkündür.
- Mevcut eski planlar yükseltmede otomatik olarak silahlandırılmaz. Devam eden eski bir plan varsa kontrol gerekli olarak işaretlenir; şarj cihazına yükseltme sırasında yeni bir durdurma komutu gönderilmez.
- Yeni oturumun başlangıcı yakın tarihli boşta ölçümü ve yeni sayaçla doğrulanır. Sayaç sıfırlanması, akım/faz uygunsuzluğu veya 90 saniyeden uzun ölçüm kesintisinde otomatik durdurma devre dışı kalır ve bildirim gösterilir. Fiziksel stop doğrulanamazsa komut otomatik tekrarlanmaz.
- 6–32 A aralığı panelde seçilebilir. 20 A üstü panel onayı ister; **mevcut yapılandırılmış maksimum akımı aşan komutlar gönderilmez**. Bu sınır ayrıca entegrasyon ayarlarında, ancak tesisat uygunluğu uzman tarafından doğrulandığında değiştirilebilir. Onay elektriksel koruma değildir.
- Paylaşılan marka logosu cihazın tanınması için panel başlığında ve bu belgede kullanılır. HimsEV bağımsız bir projedir, marka tarafından onaylanmış resmi uygulama değildir.

### Tak ve Şarj Et
- Yeni `switch` varlığı: Tak ve Şarj Et. Cihazın `insertPunch` ayarını okur; orijinal HIMS uygulamasından tespit edilen ayar komutunu kullanır. Yalnızca şarj aktif değilken değiştirilir. Açıkken araç kablosu bağlandığında cihazın kendi otomatik başlatma işlevi devrededir; hedefli plan ayrı anahtardır.
- Ayar gönderilmeden önce mevcut şarj akımı/sınır ve cihaz durumu kontrol edilir. İlgisiz topraklama ayarına dokunulmaz. Komut tek kez gönderilir; ayar geri okunur, doğrulanmazsa kullanıcı bilgilendirilir. Gerçek otomatik başlama davranışı cihaz üzerinde ayrıca kontrol edilmelidir.

### Entegrasyon logosu

Home Assistant Core 2026.3 ve üzeri sürümlerde yerel marka görselleri `custom_components/hims_charge/brand/` içinden yüklenebilir. Güncellemeden sonra Home Assistant’ı yeniden başlatın ve tarayıcıyı yenileyin. Eski HACS katalog arayüzü yerel görselleri göstermeyebilir.

## 1.4.2 – Tesisat akım sınırı
Panel V35: Şarj yönetiminde yöneticiye özel **Sınırı düzenle** seçeneği.
6–32 A tam sayı sınırı, mevcut sınır ve açık kullanıcı onayı ile
`hims_charge/set_installation_limit` komutuna gönderilir. Sunucuda yönetici
yetkisi ve cihaz kimliği kontrol edilir. Şarjın boşta olduğu ve kayıtlı akımın
yeni sınırla uyumu doğrulanmadan kaydedilmez. Entegrasyonun mevcut `limit`
seçeneği kalıcı olarak güncellenir; cihazın şarj akımı kendiliğinden değişmez.
Yeni sınır yalnızca elektrik tesisatının uygunluğu uzman tarafından
doğrulandıktan sonra belirlenmelidir. Varsayılan değer 20 A olarak kalır.
20 A üzeri şarj akımı seçimi ayrıca onay gerektirir.
