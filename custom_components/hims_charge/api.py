import hashlib,json,time,threading,logging
from datetime import datetime, timezone
_LOGGER = logging.getLogger(__name__)
from urllib.parse import urlencode
import requests,websocket

class Hims:
    def __init__(self,email,password):
        self.email=email.strip(); self.digest=hashlib.md5((password+self.email.lower()).encode()).hexdigest()
        self.s=requests.Session(); self.s.headers.update({'Content-Type':'application/json','timeZone':'Europe/Istanbul','appName':'Hims Charge','appVersion':'2.0.42'}); self.lock=threading.RLock(); self.token=None; self._current_request=None
    def post(self,path,data,read=True):
        for attempt in range(2 if read else 1):
            r=self.s.post('https://www.aefa-ev.com'+path,json=data,timeout=15)
            if r.status_code==401 and read and not attempt: self.login(); continue
            r.raise_for_status(); j=r.json()
            if j.get('result')==401 and read and not attempt: self.login(); continue
            if j.get('result')!=200: raise RuntimeError('HIMS API error')
            return j.get('data')
    def login(self):
        self.s.headers.pop('authorization',None)
        d=self.post('/api/charge/login/pass',{'email':self.email,'pass':self.digest,'languageCode':'tr'},False)
        self.token=d['authorization']; self.s.headers['authorization']=self.token
    def connect(self):
        with self.lock:
            self.login(); devices=self.post('/api/charge/hardware/list',{})
            if len(devices)!=1: raise RuntimeError('Exactly one device required')
            self.sn=devices[0]['sn']; self.biz=devices[0]['bizId']
    def settings(self):
        return self.post('/api/charge/hardware/hardware/setting',{'sn':self.sn,'bizId':self.biz}) or {}
    def ws(self,command,code):
        w=websocket.create_connection('wss://www.aefa-ev.com/ws/?'+urlencode({'token':self.token}),timeout=12)
        try:
            w.settimeout(1); w.send(json.dumps({'type':'control','sn':self.sn,'command':command})); end=time.monotonic()+20; ping=time.monotonic()
            while time.monotonic()<end:
                if time.monotonic()-ping>=10: w.send('{"type":"ping"}'); ping=time.monotonic()
                try: msg=w.recv()
                except websocket.WebSocketTimeoutException: continue
                if not msg: raise RuntimeError('Disconnected')
                try: j=json.loads(msg)
                except ValueError: continue
                if not isinstance(j,dict) or j.get('type')!='reply' or str(j.get('sn'))!=str(self.sn): continue
                a=j.get('returnArr')
                if isinstance(a,list) and len(a)>=3 and str(a[2]).upper()==code and (code!='81' or len(a)>=32): return bytes.fromhex(''.join(a))
            raise TimeoutError('No reply')
        finally: w.close()
    def live(self):
        a=self.ws('AA0201','81'); n=lambda i:int.from_bytes(a[i:i+2],'big')
        _LOGGER.debug('HIMS live 81: voltage bytes=%s decoded=%s V current=%s A', a[6:8].hex(), n(6), n(8)/10)
        return dict(status=a[5],voltage=n(6),current=n(8)/10,current_l2=n(12)/10,current_l3=n(16)/10,power=n(20)/10,energy=n(22)/100,temperature=int.from_bytes(a[31:32],'big',signed=True),duration=a[18]*60+a[19],last_device_poll=datetime.now(timezone.utc).isoformat(),voltage_raw=a[6:8].hex())
    def poll(self):
        with self.lock:
            try: d=self.live()
            except Exception: self.login(); d=self.live()
            try: s=self.settings()
            except Exception: s={}
            d.update(configured=s.get('chargeEl'),insert_punch=s.get('insertPunch'),online=True)
            self._verify_current(d)
            return d
    def _verify_current(self,d):
        # Only fresh device telemetry can verify physical current. Cloud acceptance
        # and saved settings are separate, since the car may draw less than requested.
        req=self._current_request
        if req is None:
            d.update(current_command_status='no_request',requested_current=None)
            return
        target=req['target']
        if req['status'] in ('pending','unverified','over_target'):
            current=d['current']
            if d['status']==7 and current>req['limit']:
                req['status']='over_limit'
                _LOGGER.warning('Measured current %.1f A exceeds configured software limit %s A; check charger',current,req['limit'])
            elif d['status']==7 and abs(current-target)<=1:
                req['status']='measured_near_target'
            elif d['status']!=7 and d.get('configured')==target:
                req['status']='setting_confirmed'
            elif time.monotonic()>=req['deadline']:
                status='over_target' if d['status']==7 and current>target+1 else 'unverified'
                if req['status']!=status:
                    _LOGGER.warning('Current request %s A accepted by HIMS, device measurement does not confirm it (%.1f A); check charger if needed',target,current)
                req['status']=status
        d.update(current_command_status=req['status'],requested_current=target)
    def set_current(self,value,limit):
        with self.lock:
            if not 6<=value<=min(32,limit) or int(value)!=value: raise ValueError('Current limit')
            s=self.settings()
            if s.get('phasesNumber')!=1 or not s.get('hardwareOnline'): raise RuntimeError('Single phase online device required')
            self.post('/api/charge/hardware/update/hardware/chargeel',{'type':1,'sn':self.sn,'el':int(value),'online':True,'phasesNumber':1},False)
            # Do not resend the write or report a failed service call merely because
            # telemetry is delayed. The normal poll confirms the result separately.
            self._current_request={'target':int(value),'limit':limit,'deadline':time.monotonic()+60,'status':'pending'}
    def set_plug_charge(self, enabled, limit):
        """Cloud plug-and-charge setting as used by the supplied HIMS application."""
        with self.lock:
            if not isinstance(enabled,bool):
                raise ValueError('Invalid plug-and-charge value')
            d=self.live()
            if d['status']==7:
                raise RuntimeError('Tak ve Şarj Et ayarını şarj başlamadan önce değiştirin.')
            s=self.settings()
            if not s.get('hardwareOnline') or s.get('phasesNumber')!=1:
                raise RuntimeError('Çevrimiçi tek fazlı cihaz gerekli.')
            # The app sends both flags with type=2. Preserve the unrelated
            # protective-grounding flag verbatim; never infer or change it.
            if type(s.get('isEarthing')) is not bool:
                raise RuntimeError('Topraklama ayarı okunamadı; komut gönderilmedi.')
            if type(s.get('insertPunch')) is not bool:
                raise RuntimeError('Tak ve Şarj Et ayarı okunamadı.')
            if s['insertPunch']==enabled:
                return
            a=s.get('chargeEl')
            if enabled and (not isinstance(a,(int,float)) or not 6<=a<=min(32,limit)):
                raise RuntimeError('Kayıtlı akım güvenlik sınırında değil.')
            self.post('/api/charge/hardware/update/hardware/setting',
                      {'type':2,'sn':self.sn,'insertPunch':enabled,
                       'isEarthing':s['isEarthing'],'online':True},False)
            # A successful response is not the same as readback; never resend.
            for _ in range(3):
                time.sleep(2)
                try:
                    if self.settings().get('insertPunch') is enabled:
                        return
                except Exception:
                    continue
            raise RuntimeError('Komut kabul edildi ancak ayar doğrulanamadı; HIMS uygulamasından kontrol edin.')
    def charge(self,start,limit):
        with self.lock:
            d=self.live()
            if start and d['status']==7: return d
            if not start and d['status']!=7 and max(d['current'],d['current_l2'],d['current_l3'])<=.5 and d['power']<=.1: return d
            if start:
                s=self.settings(); a=s.get('chargeEl')
                if not s.get('hardwareOnline') or s.get('phasesNumber')!=1 or not isinstance(a,(int,float)) or not 6<=a<=limit: raise RuntimeError('Start blocked by current limit')
            p=bytes([int(start)])+self.email.split('@')[0][:20].encode('ascii'); cmd=(bytes([0xaa,len(p)+2,0x14])+p).hex().upper()
            try: self.ws(cmd,'94')
            except Exception: pass # never resend a write
            for _ in range(4):
                time.sleep(5); d=self.live()
                if start and d['status']==7: return d
                if not start and d['status']!=7 and max(d['current'],d['current_l2'],d['current_l3'])<=.5 and d['power']<=.1: return d
            raise RuntimeError('Charging state not verified')
