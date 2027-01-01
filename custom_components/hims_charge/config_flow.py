import voluptuous as vol
from homeassistant import config_entries
from homeassistant.data_entry_flow import AbortFlow
from .api import Hims
class Flow(config_entries.ConfigFlow,domain='hims_charge'):
    VERSION=1
    async def async_step_user(self,user_input=None):
        errors={}
        if user_input is not None:
            api=Hims(user_input['email'],user_input['password'])
            try:
                await self.hass.async_add_executor_job(api.connect)
                await self.async_set_unique_id(str(api.sn)); self._abort_if_unique_id_configured()
                return self.async_create_entry(title='HIMS Charge',data=user_input)
            except AbortFlow: raise
            except Exception: errors['base']='cannot_connect'
            finally: await self.hass.async_add_executor_job(api.s.close)
        return self.async_show_form(step_id='user',data_schema=vol.Schema({vol.Required('email'):str,vol.Required('password'):str,vol.Required('limit',default=20):vol.All(vol.Coerce(int),vol.Range(min=6,max=32))}),errors=errors)
    @staticmethod
    def async_get_options_flow(config_entry): return Options()
class Options(config_entries.OptionsFlow):
    async def async_step_init(self,user_input=None):
        if user_input is not None: return self.async_create_entry(title='',data=user_input)
        return self.async_show_form(step_id='init',data_schema=vol.Schema({vol.Required('limit',default=self.config_entry.options.get('limit',self.config_entry.data['limit'])):vol.All(vol.Coerce(int),vol.Range(min=6,max=32))}))
