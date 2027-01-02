from homeassistant.components.sensor import SensorEntity
from .entity import Base
SENSORS=[('voltage','Voltaj','V','voltage'),('current','Akım','A','current'),('current_l2','L2 Akım','A','current'),('current_l3','L3 Akım','A','current'),('power','Güç','kW','power'),('energy','Oturum enerjisi','kWh','energy'),('temperature','Sıcaklık','°C','temperature'),('duration','Şarj süresi','min','duration'),('status','Durum kodu',None,None),('configured','Kayıtlı akım','A','current'),('current_command_status','Akım komutu durumu',None,None),('requested_current','İstenen akım','A','current')]
class Sensor(Base,SensorEntity):
    def __init__(self,c,key,name,unit,dc):
        super().__init__(c,key,name); self._attr_native_unit_of_measurement=unit; self._attr_device_class=dc
        if key not in ('status','energy','duration','configured','current_command_status','requested_current') and not key.startswith('smart_'): self._attr_state_class='measurement'
    @property
    def extra_state_attributes(self):
        if self.key == "voltage":
            return {k:self.coordinator.data.get(k) for k in ("last_device_poll","voltage_raw")}
        return None
    @property
    def native_value(self): return self.coordinator.data.get(self.key)
class SmartSensor(Sensor):
    @property
    def native_value(self): return self.coordinator.smart.values().get(self.key)
async def async_setup_entry(hass,entry,add):
    c=hass.data['hims_charge'][entry.entry_id]
    add([Sensor(c,*s) for s in SENSORS]+[SmartSensor(c,*s) for s in [('smart_soc','Tahmini doluluk','%',None),('smart_required','Hedef enerji','kWh','energy'),('smart_remaining','Kalan enerji','kWh','energy'),('smart_used','Plan tüketimi','kWh','energy'),('smart_minutes','Kalan süre','min','duration'),('smart_end','Tahmini bitiş',None,'timestamp'),('smart_phase','Akıllı şarj durumu',None,None)]])
