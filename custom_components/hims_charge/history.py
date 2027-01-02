"""Persistent observed charge sessions; no inference of unobserved energy."""
from datetime import datetime, timezone
import logging
import math
from uuid import uuid4

from homeassistant.helpers.storage import Store

_LOGGER = logging.getLogger(__name__)
MAX_RECORDS = 3000
GAP_SECONDS = 90


def utc(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


class SessionHistory:
    def __init__(self, coordinator):
        self.c = coordinator
        self.store = Store(coordinator.hass, 1, 'hims_history_' + coordinator.entry.entry_id)
        self.records = []
        self.active = None
        self.last_seen = None
        self.last_saved = 0
        self.dirty = False
        self.revision = 0

    async def load(self):
        saved = await self.store.async_load() or {}
        self.records = saved.get('records', [])[-MAX_RECORDS:]
        self.active = saved.get('active')
        self.last_seen = saved.get('last_seen')

    async def save(self):
        await self.store.async_save({'records': self.records, 'active': self.active, 'last_seen': self.last_seen})
        self.dirty = False

    def _finish(self, reason, ended):
        a = self.active
        if a is None:
            return
        row = self._row(a, ended, reason)
        self.records.append(row)
        self.records = self.records[-MAX_RECORDS:]
        self.active = None
        self.dirty = True
        self.revision += 1

    @staticmethod
    def _row(a, ended, reason):
        return {'id': a['id'], 'start': utc(a['start']), 'end': utc(ended),
                'energy': round(a['used'], 3), 'minutes': round(a['minutes'], 1),
                'peak_kw': round(a['peak_kw'], 2), 'max_a': round(a['max_a'], 1),
                'max_temp': a.get('max_temp'),
                'avg_voltage': round(a['volts_sum'] / a['samples'], 1),
                'avg_current': round(a['amps_sum'] / a['samples'], 1),
                'profile': a['profile'], 'partial': a['partial'] or reason not in ('ended','active'),
                'reason': reason}

    def _start(self, now, d, partial):
        # Only count initial counter when a just-started session follows a nearby
        # observed idle sample; otherwise the report begins at the first observation.
        self.active = {'id': uuid4().hex, 'start': now, 'last': now,
                       'energy': d['energy'], 'duration': d['duration'],
                       'used': 0 if partial else d['energy'],
                       'minutes': 0 if partial else d['duration'],
                       'peak_kw': d['power'], 'max_a': d['current'],
                       'max_temp': self._temperature(d),
                       'volts_sum': d['voltage'], 'amps_sum': d['current'],
                       'samples': 1, 'partial': partial,
                       'profile': str(self.c.smart.state.get('profile', ''))[:80]}
        self.dirty = True
        self.revision += 1

    @staticmethod
    def _temperature(d):
        t=d.get('temperature')
        return t if isinstance(t,(int,float)) and math.isfinite(t) else None

    async def observe(self, d, now=None):
        now = datetime.now(timezone.utc).timestamp() if now is None else now
        if not all(isinstance(d.get(k), (int,float)) and math.isfinite(d[k]) and d[k]>=0
                   for k in ('energy','duration','power','current','voltage')):
            return
        charging = d['status'] == 7
        a = self.active
        had_active = a is not None
        gap = self.last_seen is None or now - self.last_seen > GAP_SECONDS or now < self.last_seen
        if a and (gap or d['energy'] + 0.001 < a['energy'] or d['duration'] < a['duration']):
            # Some chargers reset counters upon stopping. If observed idle directly
            # after charging, close normally with the last trustworthy sample.
            reason = 'gap' if gap else ('counter_reset' if charging else 'ended')
            self._finish(reason, a['last'])
            a = None
        if charging:
            if a is None:
                partial = gap or had_active or d['duration'] > 2 or d['energy'] > 0.35 or self.last_seen is None
                self._start(now, d, partial)
            else:
                a['used'] += max(0, d['energy'] - a['energy'])
                a['minutes'] += max(0, d['duration'] - a['duration'])
                a.update(last=now, energy=d['energy'], duration=d['duration'],
                         peak_kw=max(a['peak_kw'], d['power']), max_a=max(a['max_a'], d['current']))
                a['volts_sum'] += d['voltage']; a['amps_sum'] += d['current']; a['samples'] += 1
                t=self._temperature(d)
                if t is not None: a['max_temp']=max(t,a['max_temp']) if a.get('max_temp') is not None else t
        elif a:
            # The last report is the last active measurement, not an invented
            # exact stop time. A final non-reset session counter can add a tail.
            a['used'] += max(0, d['energy'] - a['energy'])
            a['minutes'] += max(0, d['duration'] - a['duration'])
            self._finish('ended', now)
        self.last_seen = now
        if self.dirty or (self.active and now - self.last_saved >= 30):
            await self.save()
            self.last_saved = now

    def query(self, start, end, offset, limit):
        # Date bounds refer to the observed session start, with an exclusive end.
        rows = list(self.records)
        if self.active:
            rows.append(self._row(self.active, self.active['last'], 'active'))
        rows = [r for r in rows if start <= datetime.fromisoformat(r['start']).timestamp() < end]
        rows.sort(key=lambda r: r['start'], reverse=True)
        return {'records': rows[offset:offset+limit], 'count': len(rows),
                'energy': round(sum(r['energy'] for r in rows), 3),
                'minutes': round(sum(r['minutes'] for r in rows), 1),
                'partial_count': sum(r['partial'] for r in rows),
                'revision': self.revision}
