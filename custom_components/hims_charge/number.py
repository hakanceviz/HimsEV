from homeassistant.components.number import NumberEntity
from homeassistant.exceptions import HomeAssistantError
from .entity import Base
class Current(Base,NumberEntity):
    _attr_native_min_value=6; _attr_native_step=1; _attr_native_unit_of_measurement='A'; _attr_mode='slider'
    @property
    def native_max_value(self): return self.coordinator.limit
    @property
    def native_value(self):
        d=self.coordinator.data; return round(d['current']) if d['status']==7 else d.get('configured')
    async def async_set_native_value(self,value):
        c=self.coordinator
        if not self.available: raise HomeAssistantError('Cihaz çevrimdışı')
        try: await self.hass.async_add_executor_job(c.api.set_current,value,c.limit)
        except Exception as e: raise HomeAssistantError(str(e)) from None
        finally: await c.async_request_refresh()
async def async_setup_entry(hass,entry,add): add([Current(hass.data['hims_charge'][entry.entry_id],'target_current','Şarj akımı')])
