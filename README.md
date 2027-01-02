# HimsEV

HIMS Charge için bağımsız, resmi olmayan Home Assistant entegrasyonu. HCDK-22-S ile bulut API üzerinden çalışır.

## HACS kurulumu
HACS > Özel depolar > `https://github.com/hakanceviz/HimsEV` > Integration. HimsEV entegrasyonunu indirip Home Assistant'ı yeniden başlatın. Ayarlar > Cihazlar ve Hizmetler > Entegrasyon Ekle > HIMS Charge.

## Özellikler
Voltaj, akım, güç, oturum enerjisi, sıcaklık, süre, şarj başlatma/durdurma ve akım ayarı. Cihaz aralığı 6–32 A; varsayılan yazılımsal sınır 20 A. Tek faz ve tek cihaz desteklenir.

## Uyarılar
Deneysel sürüm: Home Assistant/HACS üzerinde henüz doğrulanmamıştır. Akım komutunun bulut tarafından kabul edilmesi fiziksel akım doğrulaması değildir; kayıtlı akım gecikmeli olabilir. Yazılımsal sınır elektriksel koruma veya dinamik yük dengeleme değildir. Tesisatınıza uygun sınırı belirleyin. Bulut hizmeti ve internet gerekir. HIMS ile resmi bağlantısı yoktur. Kimlik bilgilerini veya tokenları hata bildirimlerinde paylaşmayın.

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
