from homeassistant.components.number import NumberEntity
from homeassistant.exceptions import HomeAssistantError
from .entity import Base
class Current(Base,NumberEntity):
    _attr_native_min_value=6; _attr_native_step=1; _attr_native_unit_of_measurement='A'; _attr_mode='slider'
    @property
    def native_max_value(self): return 32
    @property
    def native_value(self):
        d=self.coordinator.data or {}; requested=d.get('requested_current'); configured=d.get('configured')
        if d.get('current_command_status') in ('pending','measured_near_target','setting_confirmed','unverified','over_target','over_limit') and isinstance(requested,(int,float)) and 6<=requested<=32: return requested
        if isinstance(configured,(int,float)) and 6<=configured<=32: return configured
        current=d.get('current'); return round(current) if isinstance(current,(int,float)) and 6<=round(current)<=32 else None
    @property
    def extra_state_attributes(self):
        d=self.coordinator.data or {}
        return {**{k:d.get(k) for k in ('requested_current','current_command_status','configured','current')}, 'safe_limit':self.coordinator.limit, 'device_max':32}
    async def async_set_native_value(self,value):
        c=self.coordinator
        if not self.available: raise HomeAssistantError('Cihaz çevrimdışı')
        try:
            async with c.smart.lock:
                if not 6 <= value <= min(32,c.limit) or int(value) != value: raise HomeAssistantError(f'Akım 6–{c.limit} A güvenlik sınırında olmalı; sınırı yalnızca tesisat uygunsa entegrasyon ayarlarından değiştirin.')
                await self.hass.async_add_executor_job(c.api.set_current,value,c.limit)
        except Exception as e: raise HomeAssistantError(str(e)) from None
        finally: c.hass.async_create_task(c.async_request_refresh())
class SmartNumber(Base,NumberEntity):
    _attr_mode='box'
    def __init__(self,c,key,name,lo,hi,step,unit):
        super().__init__(c,'smart_'+key,name); self.field=key; self._attr_native_min_value=lo; self._attr_native_max_value=hi; self._attr_native_step=step; self._attr_native_unit_of_measurement=unit
    @property
    def native_value(self): return self.coordinator.smart.state[self.field]
    async def async_set_native_value(self,value):
        if not self.native_min_value<=value<=self.native_max_value: raise HomeAssistantError('Geçersiz değer')
        await self.coordinator.smart.set(self.field,value); self.coordinator.async_update_listeners()
async def async_setup_entry(hass,entry,add):
    c=hass.data['hims_charge'][entry.entry_id]
    add([Current(c,'target_current','Şarj akımı')]+[SmartNumber(c,*x) for x in [('capacity','Net batarya kapasitesi',1,250,.1,'kWh'),('initial','Başlangıç doluluğu',0,99,1,'%'),('target','Hedef doluluk',1,100,1,'%'),('final','Gerçek bitiş doluluğu',0,100,1,'%'),('efficiency','Şarj verimliliği',60,100,.01,'%')]])
