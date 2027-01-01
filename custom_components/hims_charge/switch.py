from homeassistant.components.switch import SwitchEntity
from homeassistant.exceptions import HomeAssistantError
from .entity import Base
class Charging(Base,SwitchEntity):
    @property
    def is_on(self): return self.coordinator.data['status']==7
    async def control(self,start):
        c=self.coordinator
        if not self.available: raise HomeAssistantError('Cihaz çevrimdışı')
        try: await self.hass.async_add_executor_job(c.api.charge,start,c.limit)
        except Exception as e: raise HomeAssistantError(str(e)) from None
        finally: await c.async_request_refresh()
    async def async_turn_on(self,**kwargs): await self.control(True)
    async def async_turn_off(self,**kwargs): await self.control(False)
async def async_setup_entry(hass,entry,add): add([Charging(hass.data['hims_charge'][entry.entry_id],'charge_switch','Şarj kontrolü')])
