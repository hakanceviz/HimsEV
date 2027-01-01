# HimsEV

HIMS Charge için bağımsız, resmi olmayan Home Assistant entegrasyonu. HCDK-22-S ile bulut API üzerinden çalışır.

## HACS kurulumu
HACS > Özel depolar > `https://github.com/hakanceviz/HimsEV` > Integration. HimsEV entegrasyonunu indirip Home Assistant'ı yeniden başlatın. Ayarlar > Cihazlar ve Hizmetler > Entegrasyon Ekle > HIMS Charge.

## Özellikler
Voltaj, akım, güç, oturum enerjisi, sıcaklık, süre, şarj başlatma/durdurma ve akım ayarı. Cihaz aralığı 6–32 A; varsayılan yazılımsal sınır 20 A. Tek faz ve tek cihaz desteklenir.

## Uyarılar
Deneysel sürüm: Home Assistant/HACS üzerinde henüz doğrulanmamıştır. Akım ayarı aktif şarjda doğrulanır; kayıtlı akım gecikmeli olabilir. Yazılımsal sınır elektriksel koruma veya dinamik yük dengeleme değildir. Tesisatınıza uygun sınırı belirleyin. Bulut hizmeti ve internet gerekir. HIMS ile resmi bağlantısı yoktur. Kimlik bilgilerini veya tokenları hata bildirimlerinde paylaşmayın.
