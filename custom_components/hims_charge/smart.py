"""One-session, explicitly enabled target charging with observed energy counters."""
from homeassistant.helpers.storage import Store
from homeassistant.exceptions import HomeAssistantError
from datetime import datetime, timezone, timedelta
import asyncio
import math
import logging

_LOGGER = logging.getLogger(__name__)
PLAN_KEYS = ('capacity', 'initial', 'target', 'efficiency', 'profile')
GAP_SECONDS = 90


class Smart:
    def __init__(self, c):
        self.c = c
        self.store = Store(c.hass, 1, 'hims_smart_' + c.entry.entry_id)
        self.lock = asyncio.Lock()
        self.state = dict(capacity=37.3, initial=20, target=80, efficiency=90,
                          final=80, phase='idle', used=0, profiles={}, profile='Fiat 500e',
                          auto_track=False, auto_stop=False, confirmed=False,
                          was_charging=False, mode_schema=2, last_seen=None)

    async def load(self):
        old = await self.store.async_load() or {}
        self.state.update(old)
        if old and old.get('mode_schema') != 2:
            # Never turn an old, unconfirmed/mid-session plan into an automatic stop.
            self.state.update(mode_schema=2, auto_track=False, auto_stop=False,
                              confirmed=False, last_seen=None)
            if self.state['phase'] in ('active', 'stopping', 'armed'):
                self.state['phase'] = 'uncertain'
            await self.save()

    async def save(self):
        await self.store.async_save(self.state)

    @staticmethod
    def _valid_plan(p):
        return all(isinstance(p.get(k), (int, float)) and math.isfinite(p[k])
                   for k in ('capacity', 'initial', 'target', 'efficiency')) and (
                       1 <= p['capacity'] <= 250 and 0 <= p['initial'] < p['target'] <= 100
                       and 60 <= p['efficiency'] <= 100)

    def _snapshot(self):
        return {k: self.state[k] for k in PLAN_KEYS}

    def values(self):
        s = self.state
        p = s.get('plan', s) if s['phase'] in ('armed', 'active', 'stopping', 'complete', 'uncertain', 'interrupted') else s
        valid = self._valid_plan(p)
        used = s['used'] if s['phase'] in ('active', 'stopping', 'complete', 'uncertain', 'interrupted') else 0
        required = max(0, p['capacity']*(p['target']-p['initial'])/p['efficiency']) if valid else 0
        remaining = max(0, required-used)
        power = (self.c.data or {}).get('power', 0)
        minutes = remaining/power*60 if isinstance(power, (int,float)) and power > 0 and s['phase']=='active' else None
        estimate = min(100, p['initial']+used*p['efficiency']/p['capacity']) if valid else None
        # A cancelled, normal or uncertain session must not display a fake live SOC.
        known = s['phase'] in ('armed', 'active', 'stopping', 'complete', 'interrupted')
        return {'smart_soc': round(estimate,2) if known and estimate is not None else None,
                'smart_required': round(required,3) if valid else None,
                'smart_remaining': round(remaining,3) if known and valid else None,
                'smart_used': round(used,3), 'smart_minutes': round(minutes) if minutes is not None else None,
                'smart_end': datetime.now(timezone.utc)+timedelta(minutes=minutes) if minutes is not None else None,
                'smart_phase': s['phase']}

    async def notify(self, message):
        try:
            await self.c.hass.services.async_call('persistent_notification','create',{
                'title':'HimsEV Akıllı Şarj','message':message,
                'notification_id':'hims_smart_'+self.c.entry.entry_id})
        except Exception:
            _LOGGER.exception('HIMS notification failed')

    def _disable(self, phase):
        self.state.update(phase=phase, auto_stop=False, auto_track=False, confirmed=False)

    async def set(self, key, value):
        async with self.lock:
            s = self.state
            if s['phase'] in ('armed','active','stopping') and key!='final':
                raise HomeAssistantError('Plan açık. Değerleri değiştirmek için önce planı kapatın.')
            s[key]=value
            await self.save()

    @staticmethod
    def _ts(d):
        try:
            return datetime.fromisoformat(d['last_device_poll']).timestamp()
        except (KeyError, TypeError, ValueError):
            return None

    @staticmethod
    def _meter_ok(d):
        return all(isinstance(d.get(k),(int,float)) and math.isfinite(d[k]) and d[k]>=0
                   for k in ('energy','duration','current','current_l2','current_l3','power'))

    def _remember(self, d):
        self.state['last_seen'] = self._ts(d)
        self.state['was_charging'] = d['status']==7
        if d['status']!=7 and self._meter_ok(d):
            self.state.update(idle_energy=d['energy'], idle_duration=d['duration'])

    async def set_mode(self, enabled, tracking_only=False):
        async with self.lock:
            await self._mode_locked(enabled, tracking_only)
        self.c.async_update_listeners()

    async def _mode_locked(self, enabled, tracking_only=False):
        s=self.state
        if not enabled:
            if s['phase'] in ('armed','active','stopping','uncertain'):
                self._disable('cancelled')
            else:
                s.update(auto_track=False, auto_stop=False, confirmed=False)
            await self.save()
            return
        if s['phase']=='armed' and s['auto_track'] and s['auto_stop']==(not tracking_only):
            return
        if not self.c.last_update_success:
            raise HomeAssistantError('Cihaz çevrimdışı; plan açılamadı.')
        if not self._valid_plan(s):
            raise HomeAssistantError('Batarya, verim ve doluluk değerlerini kontrol edin; hedef başlangıçtan büyük olmalı.')
        d=await self.c.hass.async_add_executor_job(self.c.api.poll)
        if d['status']==7:
            raise HomeAssistantError('Planı yeni şarj başlamadan önce açın. Başlangıç yüzdesi mevcut araç doluluğu olmalı.')
        if not self._meter_ok(d) or self._ts(d) is None:
            raise HomeAssistantError('Oturum sayacı okunamadı.')
        s.update(plan=self._snapshot(), used=0, phase='armed', auto_track=True,
                 auto_stop=not tracking_only, confirmed=not tracking_only)
        self._remember(d)
        await self.save()

    async def action(self, key):
        if key=='arm':
            await self.set_mode(True)
            return
        if key=='cancel':
            await self.set_mode(False)
            return
        async with self.lock:
            s=self.state
            if key=='learn':
                if s['phase']!='complete' or s['used']<=0:
                    raise HomeAssistantError('Önce tamamlanmış bir plan gerekli.')
                p=s['plan']; e=p['capacity']*(s['final']-p['initial'])/s['used']
                if not 60<=e<=100:
                    raise HomeAssistantError('Ölçüm geçersiz: verim %60–100 dışında.')
                s['efficiency']=round(e,2)
                s['profiles'][p['profile']]={'capacity':p['capacity'],'efficiency':s['efficiency']}
                await self.save()
            elif key=='profile_save':
                s['profiles'][s['profile']]={'capacity':s['capacity'],'efficiency':s['efficiency']}
                await self.save()
            elif key=='profile_load':
                if s['phase'] in ('armed','active','stopping'):
                    raise HomeAssistantError('Önce planı kapatın.')
                if s['profile'] not in s['profiles']:
                    raise HomeAssistantError('Profil bulunamadı.')
                s.update(s['profiles'][s['profile']])
                await self.save()
        self.c.async_update_listeners()

    async def control(self, start):
        """Serialize start/stop with the polling and target-stop state machine."""
        async with self.lock:
            s=self.state
            if start and s['auto_track']:
                if s['phase'] not in ('armed','active') or not self._valid_plan(s.get('plan',{})):
                    raise HomeAssistantError('Plan hazır değil. Planı kapatıp yeniden ayarlayın.')
                before=await self.c.hass.async_add_executor_job(self.c.api.poll)
                # If someone already plugged in, recognize its first observation.
                await self.tick_locked(before)
                if before['status']==7:
                    return
                if s['phase']!='armed':
                    raise HomeAssistantError('Plan artık hazır değil.')
            # No optimistic fake charging state. HIMS API verifies physical result.
            d=await self.c.hass.async_add_executor_job(self.c.api.charge,start,self.c.limit)
            if not start:
                if s['phase'] in ('armed','active','stopping','uncertain'):
                    self._disable('interrupted' if s['phase']!='armed' else 'cancelled')
                if d: self._remember(d)
                await self.save()
            elif d:
                await self.tick_locked(d)
        self.c.async_update_listeners()

    async def tick(self,d):
        async with self.lock:
            return await self.tick_locked(d)

    async def tick_locked(self,d):
        s=self.state
        charging=d['status']==7
        stamp=self._ts(d)
        previous=s.get('last_seen')
        if stamp is not None and previous is not None and stamp < previous:
            return d
        gap=stamp is None or previous is None or stamp-previous>GAP_SECONDS
        was=s['was_charging']
        old_energy=s.get('idle_energy',0)
        old_duration=s.get('idle_duration',0)
        self._remember(d)
        phase=s['phase']
        if phase=='armed' and s['auto_track'] and charging:
            # Only a newly observed, near-zero session can be safely counted from
            # its start. A late join or stale counter needs a new plan.
            fresh=(not gap and not was and self._meter_ok(d) and d['duration']<=2
                   and d['energy']<=0.35 and (old_energy==0 or d['energy']<old_energy or d['duration']<old_duration))
            limits=self._meter_ok(d) and d['current']<=self.c.limit and d['current_l2']<=.5 and d['current_l3']<=.5
            if not fresh or not limits or not self._valid_plan(s.get('plan',{})):
                self._disable('uncertain')
                await self.save()
                await self.notify('Yeni oturum başlangıcı veya akım/faz sınırı doğrulanamadı. Otomatik durdurma kapatıldı; aracı kontrol edin.')
                return d
            s.update(phase='active', used=d['energy'], last=d['energy'], duration=d['duration'])
        elif phase=='active':
            if not charging:
                # Final idle counter may reset. Preserve last observed delta.
                if self._meter_ok(d) and not gap and d['energy']>=s['last'] and d['duration']>=s['duration']:
                    s['used']+=d['energy']-s['last']
                self._disable('interrupted')
                await self.save()
                await self.notify('Şarj oturumu sona erdi; plan kapatıldı.')
                return d
            if (gap or not self._meter_ok(d) or d['energy']+1e-6<s['last'] or d['duration']<s['duration']
                or d['current']>self.c.limit or d['current_l2']>.5 or d['current_l3']>.5):
                self._disable('uncertain')
                await self.save()
                await self.notify('Ölçüm kesintisi, sayaç sıfırlanması veya akım/faz sınırı sorunu. Otomatik durdurma kapatıldı; aracı kontrol edin.')
                return d
            s['used']+=max(0,d['energy']-s['last'])
            s.update(last=d['energy'],duration=d['duration'])
        elif phase=='stopping':
            # A crash or an unverified stop never causes automatic repeat.
            if not charging and self._meter_ok(d) and max(d['current'],d['current_l2'],d['current_l3'])<=.5 and d['power']<=.1:
                self._disable('complete')
                await self.save()
                await self.notify('Akımın kesildiği doğrulandı. Araç yüzdesini kontrol edin.')
            else:
                self._disable('uncertain')
                await self.save()
                await self.notify('Otomatik durdurma doğrulanamadı; HIMS uygulamasından kontrol edin.')
            return d
        elif phase not in ('armed','active') and charging and not was:
            # A new ordinary session must not display the prior plan's SOC.
            self._disable('idle')
            s['used']=0
        await self.save()
        if s['phase']!='active':
            return d
        p=s['plan']
        required=p['capacity']*(p['target']-p['initial'])/p['efficiency']
        if s['used']>=required and s['auto_stop'] and s['confirmed'] and charging:
            s['phase']='stopping'
            await self.save()
            try:
                stopped=await self.c.hass.async_add_executor_job(self.c.api.charge,False,self.c.limit)
                if stopped is None or stopped.get('status')==7 or not self._meter_ok(stopped) or max(stopped['current'],stopped['current_l2'],stopped['current_l3'])>.5 or stopped['power']>.1:
                    raise RuntimeError('Stop not verified')
                self._remember(stopped)
                self._disable('complete')
                await self.save()
                await self.notify('Hedef enerjiye ulaşıldı ve şarj akımı kesildi. Plan kapatıldı; batarya yüzdesi tahminidir.')
                return {**d, **stopped}
            except Exception:
                self._disable('uncertain')
                await self.save()
                await self.notify('Durdurma doğrulanamadı! HIMS uygulamasından kontrol edin. Komut otomatik tekrarlanmayacak.')
        return d
