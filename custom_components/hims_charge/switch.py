from homeassistant.components.switch import SwitchEntity
from homeassistant.exceptions import HomeAssistantError
from .entity import Base
class Charging(Base,SwitchEntity):
    @property
    def is_on(self): return self.coordinator.data['status']==7
    async def control(self,start):
        c=self.coordinator
        if not self.available: raise HomeAssistantError('Cihaz çevrimdışı')
        try: await c.smart.control(start)
        except Exception as e: raise HomeAssistantError(str(e)) from None
        finally: await c.async_request_refresh()
    async def async_turn_on(self,**kwargs): await self.control(True)
    async def async_turn_off(self,**kwargs): await self.control(False)
class PlugAndCharge(Base,SwitchEntity):
    @property
    def available(self):
        return super().available and type((self.coordinator.data or {}).get('insert_punch')) is bool
    @property
    def is_on(self):
        return (self.coordinator.data or {}).get('insert_punch')
    async def control(self,enabled):
        c=self.coordinator
        if not self.available:
            raise HomeAssistantError('Tak ve Şarj Et ayarı okunamıyor.')
        try:
            async with c.smart.lock:
                await self.hass.async_add_executor_job(c.api.set_plug_charge,enabled,c.limit)
        except Exception as e:
            raise HomeAssistantError(str(e)) from None
        finally:
            await c.async_request_refresh()
    async def async_turn_on(self,**kwargs): await self.control(True)
    async def async_turn_off(self,**kwargs): await self.control(False)
class SmartToggle(Base,SwitchEntity):
    @property
    def is_on(self): return self.coordinator.smart.state[self.key]
    async def change(self,value):
        smart=self.coordinator.smart
        await smart.set_mode(value, tracking_only=self.key=='auto_track')
    async def async_turn_on(self,**kwargs): await self.change(True)
    async def async_turn_off(self,**kwargs): await self.change(False)
async def async_setup_entry(hass,entry,add):
    c=hass.data['hims_charge'][entry.entry_id]
    add([Charging(c,'charge_switch','Şarj kontrolü'),PlugAndCharge(c,'plug_and_charge','Tak ve Şarj Et'),SmartToggle(c,'auto_track','Otomatik şarj takibi'),SmartToggle(c,'auto_stop','Hedefte otomatik durdur')])
