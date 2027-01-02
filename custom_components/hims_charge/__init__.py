from datetime import timedelta
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator,UpdateFailed
from homeassistant.exceptions import ConfigEntryNotReady
import logging
from .api import Hims
from .smart import Smart
DOMAIN='hims_charge'; PLATFORMS=['sensor','binary_sensor','number','switch','button','text']
class Coordinator(DataUpdateCoordinator):
    def __init__(self,hass,entry,api):
        super().__init__(hass,logging.getLogger(__name__),name=DOMAIN,update_interval=timedelta(seconds=10)); self.entry=entry; self.api=api; self.smart=Smart(self)
    @property
    def limit(self): return self.entry.options.get('limit',self.entry.data['limit'])
    async def _async_update_data(self):
        try:
            d=await self.hass.async_add_executor_job(self.api.poll)
            await self.smart.tick(d)
            return d
        except Exception as e: raise UpdateFailed(type(e).__name__) from None
async def async_setup_entry(hass,entry):
    api=Hims(entry.data['email'],entry.data['password'])
    try: await hass.async_add_executor_job(api.connect)
    except Exception: raise ConfigEntryNotReady('HIMS connection failed') from None
    c=Coordinator(hass,entry,api); await c.smart.load(); await c.async_config_entry_first_refresh(); hass.data.setdefault(DOMAIN,{})[entry.entry_id]=c
    await hass.config_entries.async_forward_entry_setups(entry,PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(reload_entry)); return True
async def reload_entry(hass,entry): await hass.config_entries.async_reload(entry.entry_id)
async def async_unload_entry(hass,entry):
    if await hass.config_entries.async_unload_platforms(entry,PLATFORMS):
        c=hass.data[DOMAIN].pop(entry.entry_id); await hass.async_add_executor_job(c.api.s.close); return True
    return False
