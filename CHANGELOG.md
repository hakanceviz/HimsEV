## v1.4.1

- Home Assistant yerel entegrasyon simgesi ve logosu eklendi (standart ve yüksek çözünürlük).
- Şarj kontrolü ve planlama değişmedi.

# Changelog
## 1.4.0
- Explicit one-shot target mode, auto arm on verified new charging session, verified automatic stop.
- Normal charging and manual stop remain independent.
- 20 A warning in V26 dashboard, existing hard configured maximum preserved.
- Plug-and-charge switch, confirmed cloud setting readback.
- User-supplied brand logo in README/dashboard.
## 1.3.0
- Full device current range (6–32 A), independent existing configured current limit.
- Distinct requested setpoint and measured current.
- Persistent local session history and authenticated, paginated date-range query.
- Existing smart charging and entity unique IDs preserved.

## 1.4.2
- Panelden yönetici onayıyla kalıcı tesisat akım sınırı ayarı; aktif şarjda ve uyumsuz kayıtlı akımda engelleme.
- Akım komutlarıyla sınır güncellemesini aynı kilitle sıralama.
