from homeassistant.components.text import TextEntity
from .entity import Base
class Profile(Base,TextEntity):
    _attr_native_max=80
    @property
    def native_value(self): return self.coordinator.smart.state['profile']
    async def async_set_value(self,value):
        await self.coordinator.smart.set('profile',value.strip()); self.coordinator.async_update_listeners()
async def async_setup_entry(hass,entry,add): add([Profile(hass.data['hims_charge'][entry.entry_id],'smart_profile','Araç profili')])
