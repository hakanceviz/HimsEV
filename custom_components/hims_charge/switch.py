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
class SmartToggle(Base,SwitchEntity):
    @property
    def is_on(self): return self.coordinator.smart.state[self.key]
    async def change(self,value):
        smart=self.coordinator.smart
        async with smart.lock:
            smart.state[self.key]=value
            await smart.save()
        self.coordinator.async_update_listeners()
    async def async_turn_on(self,**kwargs): await self.change(True)
    async def async_turn_off(self,**kwargs): await self.change(False)
async def async_setup_entry(hass,entry,add):
    c=hass.data['hims_charge'][entry.entry_id]
    add([Charging(c,'charge_switch','Şarj kontrolü'),SmartToggle(c,'auto_track','Otomatik şarj takibi'),SmartToggle(c,'auto_stop','Hedefte otomatik durdur')])
