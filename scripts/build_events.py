"""Build Tier-1 event minute array from sourced calendar CSVs. Nominal times are ASSUMPTIONS (not all sourced),
so each event is widened by a buffer. UK CPI excluded (incomplete). Outputs UTC epoch-minute array."""
import csv, datetime as dt, hashlib, sys, collections
from zoneinfo import ZoneInfo
import numpy as np
C = 'calendar/'
def rows(f, col): return [r[col] for r in csv.DictReader(open(C+f)) if r[col][:2] == '20']
spec = []  # (series, date, hh, mm, tz, buffer_min)
for d in rows('nfp_2020_2026.csv', 'date_ny'): spec.append(('NFP', d, 8, 30, 'America/New_York', 60))
for d in rows('cpi_2020_2026.csv', 'date_ny'): spec.append(('USCPI', d, 8, 30, 'America/New_York', 60))
fomc = rows('fomc_2021_2026_federalreserve.csv', 'date_ny')
f20 = [r for r in csv.DictReader(open(C+'fomc_2020.csv')) if r['date_local'][:2] == '20' and 'CANCELLED' not in r['note']]
fomc += [r['date_local'] for r in f20]
for d in fomc:
    if d == '2020-03-15': spec.append(('FOMC', d, 17, 0, 'America/New_York', 60))
    else: spec.append(('FOMC', d, 14, 0, 'America/New_York', 60))
for d in rows('ecb_2020_2026.csv', 'date_local'): spec.append(('ECB', d, 14, 15, 'Europe/Berlin', 60))
for d in rows('boe_2020_2026.csv', 'date_local'): spec.append(('BOE', d, 12, 0, 'Europe/London', 60))
boj = rows('boj_2020_2026.csv', 'date_local') + ['2020-01-21']  # row 'Meeting Jan 20-21' sourced on BoJ past-meetings page
for d in boj: spec.append(('BOJ', d, 12, 0, 'Asia/Tokyo', 180))
# validation
cnt = collections.Counter((s, d[:4]) for s, d, *_ in spec)
for s in ['NFP','USCPI','FOMC','ECB','BOE','BOJ']:
    print(s, {y: cnt[(s, str(y))] for y in range(2020, 2027)})
assert all(dt.date.fromisoformat(d).weekday() < 5 or d == '2020-03-15' for _, d, *_ in spec)
assert len({(s, d) for s, d, *_ in spec}) == len(spec)
mins = set(); out = []
for s, d, hh, mm, tz, b in sorted(spec, key=lambda x: x[1]):
    t = dt.datetime.combine(dt.date.fromisoformat(d), dt.time(hh, mm), ZoneInfo(tz)).astimezone(dt.timezone.utc)
    m = int(t.timestamp() // 60)
    out.append((s, d, t.isoformat()))
    for k in range(-b, b + 1, 15): mins.add(m + k)
arr = np.array(sorted(mins), dtype=np.int64)
np.save(C+'events_tier1_epoch_min.npy', arr)
with open(C+'events_tier1_utc.csv', 'w') as f:
    f.write('series,local_date,nominal_utc\n'); [f.write(','.join(r)+'\n') for r in out]
print('events', len(spec), 'minutes', len(arr), 'sha256', hashlib.sha256(arr.tobytes()).hexdigest())
