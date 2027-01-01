from homeassistant.components.binary_sensor import BinarySensorEntity
from .entity import Base
class Binary(Base,BinarySensorEntity):
    @property
    def available(self): return True if self.key=='online' else super().available
    @property
    def is_on(self): return self.coordinator.last_update_success if self.key=='online' else self.coordinator.data['status']==7
async def async_setup_entry(hass,entry,add):
    c=hass.data['hims_charge'][entry.entry_id]; add([Binary(c,'online','Bağlantı'),Binary(c,'charging','Şarj aktif')])
