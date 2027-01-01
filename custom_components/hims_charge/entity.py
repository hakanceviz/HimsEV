from homeassistant.helpers.update_coordinator import CoordinatorEntity
class Base(CoordinatorEntity):
    _attr_has_entity_name=True
    def __init__(self,c,key,name):
        super().__init__(c); self.key=key; self._attr_name=name; self._attr_unique_id=f'{c.api.sn}_{key}'; self._attr_device_info={'identifiers':{('hims_charge',str(c.api.sn))},'name':'HIMS Wallbox','manufacturer':'HIMS','model':'HCDK-22-S'}
