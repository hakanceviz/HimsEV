from datetime import timedelta
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator,UpdateFailed
from homeassistant.exceptions import ConfigEntryNotReady
import logging
from .api import Hims
from .smart import Smart
from .history import SessionHistory
from .report_api import history_command
from .limit_api import set_installation_limit
from homeassistant.components import websocket_api
DOMAIN='hims_charge'; PLATFORMS=['sensor','binary_sensor','number','switch','button','text']
class Coordinator(DataUpdateCoordinator):
    def __init__(self,hass,entry,api):
        super().__init__(hass,logging.getLogger(__name__),name=DOMAIN,update_interval=timedelta(seconds=10)); self.entry=entry; self.api=api; self.smart=Smart(self); self.history=SessionHistory(self)
    @property
    def limit(self): return self.entry.options.get('limit',self.entry.data['limit'])
    async def _async_update_data(self):
        try:
            async with self.smart.lock:
                d=await self.hass.async_add_executor_job(self.api.poll)
                try:
                    await self.history.observe(d)
                except Exception:
                    logging.getLogger(__name__).exception('HIMS report storage failed; charging controls remain independent')
                result=await self.smart.tick_locked(d)
                if result is not d:
                    try: await self.history.observe(result)
                    except Exception: logging.getLogger(__name__).exception('HIMS final report storage failed')
                return result
        except Exception as e: raise UpdateFailed(type(e).__name__) from None
async def async_setup(hass,config):
    websocket_api.async_register_command(hass,history_command)
    websocket_api.async_register_command(hass,set_installation_limit)
    return True
async def async_setup_entry(hass,entry):
    api=Hims(entry.data['email'],entry.data['password'])
    try: await hass.async_add_executor_job(api.connect)
    except Exception: raise ConfigEntryNotReady('HIMS connection failed') from None
    c=Coordinator(hass,entry,api); await c.smart.load(); await c.history.load(); await c.async_config_entry_first_refresh(); hass.data.setdefault(DOMAIN,{})[entry.entry_id]=c
    await hass.config_entries.async_forward_entry_setups(entry,PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(reload_entry)); return True
async def reload_entry(hass,entry): await hass.config_entries.async_reload(entry.entry_id)
async def async_unload_entry(hass,entry):
    if await hass.config_entries.async_unload_platforms(entry,PLATFORMS):
        c=hass.data[DOMAIN].pop(entry.entry_id)
        try: await c.history.save()
        except Exception: logging.getLogger(__name__).exception('HIMS report save failed')
        await hass.async_add_executor_job(c.api.s.close); return True
    return False
