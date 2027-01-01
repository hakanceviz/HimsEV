from homeassistant.components.sensor import SensorEntity
from .entity import Base
SENSORS=[('voltage','Voltaj','V','voltage'),('current','Akım','A','current'),('current_l2','L2 Akım','A','current'),('current_l3','L3 Akım','A','current'),('power','Güç','kW','power'),('energy','Oturum enerjisi','kWh','energy'),('temperature','Sıcaklık','°C','temperature'),('duration','Şarj süresi','min','duration'),('status','Durum kodu',None,None),('configured','Kayıtlı akım','A','current')]
class Sensor(Base,SensorEntity):
    def __init__(self,c,key,name,unit,dc):
        super().__init__(c,key,name); self._attr_native_unit_of_measurement=unit; self._attr_device_class=dc
        if key not in ('status','energy','duration','configured'): self._attr_state_class='measurement'
    @property
    def native_value(self): return self.coordinator.data.get(self.key)
async def async_setup_entry(hass,entry,add): add([Sensor(hass.data['hims_charge'][entry.entry_id],*s) for s in SENSORS])
