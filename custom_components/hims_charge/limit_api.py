"""Administrator-only persistent installation-current setting."""
import logging
import math
import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.helpers import entity_registry as er

_LOGGER = logging.getLogger(__name__)

@websocket_api.websocket_command({
    vol.Required("type"): "hims_charge/set_installation_limit",
    vol.Required("entity_id"): str,
    vol.Required("limit"): vol.All(int, vol.Range(min=6, max=32)),
    vol.Required("expected_limit"): vol.All(int, vol.Range(min=6, max=32)),
    vol.Required("confirmed"): bool,
})
@websocket_api.async_response
async def set_installation_limit(hass, connection, msg):
    def reject(code, message):
        connection.send_error(msg["id"], code, message)

    if not connection.user.is_admin:
        reject("unauthorized", "Bu ayarı yalnızca Home Assistant yöneticisi değiştirebilir.")
        return
    value = msg["limit"]
    if type(value) is not int or type(msg["expected_limit"]) is not int or msg["confirmed"] is not True:
        reject("invalid_format", "Geçerli tam sayı ve açık onay gerekli.")
        return

    ent = er.async_get(hass).async_get(msg["entity_id"])
    if ent is None or ent.platform != "hims_charge":
        reject("not_found", "HIMS şarj akımı varlığı bulunamadı.")
        return
    c = hass.data.get("hims_charge", {}).get(ent.config_entry_id)
    if c is None or ent.unique_id != f"{c.api.sn}_target_current":
        reject("not_found", "HIMS entegrasyonu yüklenmedi veya varlık uygun değil.")
        return

    async with c.smart.lock:
        if c.limit != msg["expected_limit"]:
            reject("conflict", "Tesisat sınırı değişmiş. Güncel değeri kontrol edip yeniden deneyin.")
            return
        if value == c.limit:
            connection.send_result(msg["id"], {"limit": c.limit})
            return
        try:
            d = await hass.async_add_executor_job(c.api.poll)
        except Exception:
            reject("unavailable", "Cihaz durumu doğrulanamadı; sınır değiştirilmedi.")
            return
        if (not c.smart._meter_ok(d) or d.get("status") is None or d["status"] == 7
                or max(d["current"], d["current_l2"], d["current_l3"]) > .5 or d["power"] > .1):
            reject("busy", "Önce şarjı durdurun; boşta ölçüm doğrulanmadan sınır değiştirilemez.")
            return
        configured = d.get("configured")
        requested = d.get("requested_current")
        if (type(requested) in (int, float) and requested > value
                and d.get("current_command_status") in ("pending", "unverified", "over_target", "over_limit")):
            reject("pending_current", "Daha yüksek bir akım komutu henüz doğrulanmadı. Önce şarj ayarını doğrulayın.")
            return
        if (type(configured) not in (int, float) or not math.isfinite(configured)
                or not 6 <= configured <= value):
            reject("unsafe_setting", "Kayıtlı şarj akımı yeni sınırla uyumlu değil. Önce şarj akımını düşürün.")
            return
        if c.limit != msg["expected_limit"] or hass.data.get("hims_charge", {}).get(ent.config_entry_id) is not c:
            reject("conflict", "Entegrasyon değişmiş; işlemi tekrar kontrol edin.")
            return
        old = c.limit
        # Same persisted option as the native OptionsFlow. This is not an EVSE write.
        hass.config_entries.async_update_entry(c.entry, options={**c.entry.options, "limit": value})
        if c.limit != value:
            reject("save_failed", "Sınır kaydedildiği doğrulanamadı.")
            return
        c.async_update_listeners()
        _LOGGER.info("Installation limit updated by administrator: %s A -> %s A", old, value)
        connection.send_result(msg["id"], {"limit": value})
