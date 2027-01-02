from homeassistant.helpers.storage import Store
from homeassistant.exceptions import HomeAssistantError
from datetime import datetime, timezone, timedelta
import asyncio
import logging

class Smart:
    def __init__(self,c):
        self.c=c; self.store=Store(c.hass,1,'hims_smart_'+c.entry.entry_id)
        self.lock=asyncio.Lock(); self.state={'capacity':37.3,'initial':20,'target':80,'efficiency':90,'final':80,'phase':'idle','used':0,'profiles':{},'profile':'Fiat 500e','auto_track':True,'auto_stop':False,'confirmed':False,'was_charging':False}
    async def load(self):
        self.state.update(await self.store.async_load() or {})
    async def save(self): await self.store.async_save(self.state)
    def values(self):
        s=self.state; p=s.get('plan',s) if s['phase'] not in ('idle','cancelled') else s; required=max(0,p['capacity']*(p['target']-p['initial'])/p['efficiency']); remaining=max(0,required-s['used']); power=(self.c.data or {}).get('power',0)
        minutes=remaining/power*60 if power>0 and s['phase']=='active' else None
        return {'smart_soc':round(min(100,p['initial']+s['used']*p['efficiency']/p['capacity']),2),'smart_required':round(required,3),'smart_remaining':round(remaining,3),'smart_used':round(s['used'],3),'smart_minutes':round(minutes) if minutes is not None else None,'smart_end':datetime.now(timezone.utc)+timedelta(minutes=minutes) if minutes is not None else None,'smart_phase':s['phase']}
    async def notify(self,message):
        await self.c.hass.services.async_call('persistent_notification','create',{'title':'HimsEV Akıllı Şarj','message':message,'notification_id':'hims_smart_'+self.c.entry.entry_id})
    async def set(self,key,value):
        async with self.lock:
            if self.state['phase'] in ('active','stopping','uncertain') and key!='final': raise HomeAssistantError('Önce mevcut planı sonlandırın.')
            self.state[key]=value; await self.save()
    async def action(self,key):
        async with self.lock:
            s=self.state
            if key=='arm':
                if s['phase'] in ('stopping','uncertain'): raise HomeAssistantError('Mevcut planı sonlandırın.')
                if s['phase']=='active':
                    s['confirmed']=True; await self.save(); self.c.async_update_listeners(); return
                if not self.c.last_update_success: raise HomeAssistantError('Cihaz çevrimdışı')
                d=await self.c.hass.async_add_executor_job(self.c.api.poll)
                if d['status']!=7: raise HomeAssistantError('Önce normal şarjı başlatın.')
                if d['current']>self.c.limit or d['current_l2']>.5 or d['current_l3']>.5: raise HomeAssistantError('Akım veya faz sınırı uygun değil.')
                if not 0<=s['initial']<s['target']<=100: raise HomeAssistantError('Hedef başlangıçtan büyük olmalı.')
                s.update(plan={k:s[k] for k in ('capacity','initial','target','efficiency','profile')},used=0,last=d['energy'],duration=d['duration'],phase='active',confirmed=True,was_charging=True); await self.save()
            elif key=='cancel':
                s['phase']='cancelled'; await self.save(); await self.notify('Plan iptal edildi. Şarj otomatik durdurulmadı.')
            elif key=='learn':
                if s['phase']!='complete' or s['used']<=0: raise HomeAssistantError('Önce tamamlanmış bir plan gerekli.')
                p=s['plan']; e=p['capacity']*(s['final']-p['initial'])/s['used']
                if not 60<=e<=100: raise HomeAssistantError('Ölçüm geçersiz: verim %60–100 dışında.')
                s['efficiency']=round(e,2); s['profiles'][p['profile']]={'capacity':p['capacity'],'efficiency':s['efficiency']}; await self.save()
            elif key=='profile_save':
                s['profiles'][s['profile']]={'capacity':s['capacity'],'efficiency':s['efficiency']}; await self.save()
            elif key=='profile_load':
                if s['phase'] in ('active','stopping','uncertain'): raise HomeAssistantError('Aktif plan var.')
                if s['profile'] not in s['profiles']: raise HomeAssistantError('Profil bulunamadı.')
                s.update(s['profiles'][s['profile']]); await self.save()
        self.c.async_update_listeners()
    async def tick(self,d):
        async with self.lock:
            s=self.state
            charging=d['status']==7
            rising=charging and not s['was_charging']
            s['was_charging']=charging
            if rising and s['auto_track'] and s['phase'] not in ('active','stopping','uncertain'):
                if 0<=s['initial']<s['target']<=100:
                    s.update(plan={k:s[k] for k in ('capacity','initial','target','efficiency','profile')},used=0,last=d['energy'],duration=d['duration'],phase='active',confirmed=False)
            await self.save()
            if s['phase'] not in ('active','stopping','uncertain'): return
            if s['phase'] in ('stopping','uncertain'):
                if d['status']!=7 and max(d['current'],d['current_l2'],d['current_l3'])<=.5 and d['power']<=.1:
                    s['phase']='complete' if s['phase']=='stopping' else 'interrupted'; await self.save(); await self.notify('Şarj akımı kesildi. Araç yüzdesini kontrol edin.')
                return
            if d['energy']<s['last'] or d['duration']<s['duration']:
                s['phase']='uncertain'; await self.save(); await self.notify('Oturum sayacı sıfırlandı. Enerji takibi güvenilir değil; şarjı kontrol edin.'); return
            s['used']+=max(0,d['energy']-s['last']); s['last']=d['energy']; s['duration']=d['duration']; await self.save()
            p=s['plan']; required=p['capacity']*(p['target']-p['initial'])/p['efficiency']
            if s['used']>=required and s['auto_stop'] and s['confirmed'] and d['status']==7:
                s['phase']='stopping'; await self.save()
                try:
                    await self.c.hass.async_add_executor_job(self.c.api.charge,False,self.c.limit)
                    s['phase']='complete'; await self.save(); await self.notify('Hedef enerjiye ulaşıldı ve şarj durduruldu. Batarya yüzdesi tahminidir.')
                except Exception:
                    await self.notify('Durdurma doğrulanamadı! HIMS uygulamasından kontrol edin. Komut otomatik tekrarlanmayacak.')
            elif d['status']!=7:
                s['phase']='interrupted'; s['confirmed']=False; await self.save(); await self.notify('Şarj kesildi. Planı ve gerçek batarya yüzdesini kontrol edin.')
