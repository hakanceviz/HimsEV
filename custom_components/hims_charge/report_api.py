"""Read-only report endpoint, protected by the referenced entity's read permission."""
import math
import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.auth.permissions.const import POLICY_READ
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er


@callback
@websocket_api.websocket_command({
    vol.Required('type'): 'hims_charge/history',
    vol.Required('entity_id'): str,
    vol.Required('start'): vol.Coerce(float),
    vol.Required('end'): vol.Coerce(float),
    vol.Optional('offset', default=0): vol.All(int, vol.Range(min=0, max=3000)),
    vol.Optional('limit', default=4): vol.All(int, vol.Range(min=1, max=100)),
})
def history_command(hass, connection, msg):
    start, end = msg['start'], msg['end']
    if not math.isfinite(start) or not math.isfinite(end) or not 0 <= start < end <= 4102444800:
        connection.send_error(msg['id'], 'invalid_format', 'Invalid date range')
        return
    ent = er.async_get(hass).async_get(msg['entity_id'])
    if ent is None or ent.platform != 'hims_charge':
        connection.send_error(msg['id'], 'not_found', 'HIMS entity not found')
        return
    if not connection.user.permissions.check_entity(ent.entity_id, POLICY_READ):
        connection.send_error(msg['id'], 'unauthorized', 'Entity read permission required')
        return
    c = hass.data.get('hims_charge', {}).get(ent.config_entry_id)
    if c is None or ent.unique_id != f'{c.api.sn}_energy':
        connection.send_error(msg['id'], 'not_found', 'HIMS integration is not loaded')
        return
    connection.send_result(msg['id'], c.history.query(start, end, msg['offset'], msg['limit']))
