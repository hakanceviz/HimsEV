from homeassistant.components.button import ButtonEntity
from .entity import Base
class SmartButton(Base,ButtonEntity):
    def __init__(self,c,key,name): super().__init__(c,'smart_'+key,name); self.action=key
    async def async_press(self): await self.coordinator.smart.action(self.action)
async def async_setup_entry(hass,entry,add):
    c=hass.data['hims_charge'][entry.entry_id]; add([SmartButton(c,*x) for x in [('arm','Hedefli şarj takibini başlat'),('cancel','Şarj planını iptal et'),('learn','Verimliliği öğren'),('profile_save','Araç profilini kaydet'),('profile_load','Araç profilini yükle')]])
