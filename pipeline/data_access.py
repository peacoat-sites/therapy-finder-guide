"""Mental health workforce and shortage areas by state: HRSA mental health HPSAs + BLS OEWS employment + Census population.
Writes data/therapist_access.json. Usage: python pipeline/data_access.py"""
import csv, gzip, io, json, time, urllib.request
from collections import defaultdict
from datetime import date
from pathlib import Path

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36',
      'Accept': 'application/json, text/plain, */*', 'Accept-Language': 'en-US,en;q=0.9'}
HPSA = 'https://data.hrsa.gov/DataDownload/DD_Files/BCD_HPSA_FCT_DET_MH.csv'
POP = 'https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/state/totals/NST-EST2025-ALLDATA.csv'
BLS = 'https://api.bls.gov/publicAPI/v1/timeseries/data/'
SOC = {'211018': 'counselors', '193033': 'psychologists', '211013': 'mft', '211023': 'socialworkers'}
FIPS = {'01': 'AL', '02': 'AK', '04': 'AZ', '05': 'AR', '06': 'CA', '08': 'CO', '09': 'CT', '10': 'DE', '11': 'DC', '12': 'FL', '13': 'GA', '15': 'HI',
        '16': 'ID', '17': 'IL', '18': 'IN', '19': 'IA', '20': 'KS', '21': 'KY', '22': 'LA', '23': 'ME', '24': 'MD', '25': 'MA', '26': 'MI', '27': 'MN',
        '28': 'MS', '29': 'MO', '30': 'MT', '31': 'NE', '32': 'NV', '33': 'NH', '34': 'NJ', '35': 'NM', '36': 'NY', '37': 'NC', '38': 'ND', '39': 'OH',
        '40': 'OK', '41': 'OR', '42': 'PA', '44': 'RI', '45': 'SC', '46': 'SD', '47': 'TN', '48': 'TX', '49': 'UT', '50': 'VT', '51': 'VA', '53': 'WA',
        '54': 'WV', '55': 'WI', '56': 'WY'}


def fetch(url, data=None, headers=None):
    for a in range(4):
        try:
            raw = urllib.request.urlopen(urllib.request.Request(url, data=data, headers={**UA, **(headers or {})}), timeout=300).read()
            return gzip.decompress(raw) if raw[:2] == bytes([31, 139]) else raw
        except Exception:
            time.sleep(10 * (a + 1))
    raise RuntimeError(url)


pop, names = {}, {}
for r in csv.DictReader(io.StringIO(fetch(POP).decode('latin-1'))):
    if r['SUMLEV'] == '040' and r['STATE'] in FIPS:
        pop[FIPS[r['STATE']]] = int(r[[k for k in r if k.startswith('POPESTIMATE')][-1]])
        names[FIPS[r['STATE']]] = r['NAME']

seen, short_pop, needed = set(), defaultdict(float), defaultdict(float)
for r in csv.DictReader(io.StringIO(fetch(HPSA).decode('utf-8-sig', 'replace'))):
    if r['HPSA Status'] != 'Designated' or r['HPSA ID'] in seen:
        continue
    if r['Designation Type'] not in ('Geographic HPSA', 'High Needs Geographic HPSA', 'HPSA Population'):
        continue
    seen.add(r['HPSA ID'])
    st = r['Primary State Abbreviation']
    try:
        short_pop[st] += float(r['HPSA Designation Population'] or 0)
        needed[st] += float(r['HPSA Shortage'] or 0)
    except ValueError:
        pass

emp, year = defaultdict(dict), None
series = [f'OEUS{f}00000000000{soc}01' for f in FIPS for soc in SOC]
for i in range(0, len(series), 25):
    body = json.dumps({'seriesid': series[i:i + 25]}).encode()
    res = json.loads(fetch(BLS, data=body, headers={'Content-Type': 'application/json'}))
    for s in res.get('Results', {}).get('series', []):
        sid = s['seriesID']
        st, soc = FIPS[sid[4:6]], sid[17:23]
        pts = [p for p in s['data'] if p['value'] not in ('-', '', '*', '#')]
        if pts:
            emp[st][SOC[soc]] = float(pts[0]['value'].replace(',', ''))
            year = year or pts[0]['year']
    time.sleep(1)

per = lambda st, k: emp[st].get(k, 0) / pop[st] * 1e5 if emp[st].get(k) else None
rows = []
for st in FIPS.values():
    rows.append(dict(code=st, state=names[st], share=short_pop[st] / pop[st], needed=needed[st], c=per(st, 'counselors'), p=per(st, 'psychologists'),
                     m=per(st, 'mft'), s=per(st, 'socialworkers')))
rows.sort(key=lambda r: -r['share'])
pct = lambda x: f'{x * 100:.1f}%'
f1 = lambda x: f'{x:.1f}' if x is not None else 'n/a'
us_share = sum(short_pop[s] for s in pop) / sum(pop.values())
cr = sorted([r for r in rows if r['c']], key=lambda r: r['c'])
lst = lambda rs, k, fmt: ', '.join(r['state'] + ' (' + fmt(r[k]) + ')' for r in rs)
findings = [
    f"About {pct(us_share)} of Americans, roughly {sum(short_pop.values()) / 1e6:.0f} million people, live in a federally designated mental health professional shortage area "
    f"(or belong to a designated shortage population).",
    f"Closing every current mental health shortage designation would take about {sum(needed.values()):,.0f} more full-time practitioners, by HRSA's count.",
    f"Largest share of residents in shortage areas: {lst(rows[:3], 'share', pct)}.",
    f"Smallest share: {lst(rows[-3:][::-1], 'share', pct)}.",
    f"Mental health counselors per 100,000 residents range from {lst(cr[:1], 'c', f1)} to {lst(cr[-1:], 'c', f1)}.",
]
out = {
    'title': 'Mental Health Professional Shortages and Therapist Supply by State',
    'as_of': f'HRSA shortage designations retrieved {date.today().isoformat()}; BLS employment for May {year}; Census 2025 population estimates',
    'source': 'HRSA shortage areas, BLS Occupational Employment and Wage Statistics, Census Bureau',
    'source_url': 'https://data.hrsa.gov/topics/health-workforce/shortage-areas',
    'findings': findings,
    'bars': {'title': 'Share of residents in mental health shortage areas', 'items': [{'label': r['state'], 'value': round(r['share'] * 100, 1), 'display': pct(r['share'])} for r in rows[:12]]},
    'note': ('Shortage share = population covered by currently designated geographic and population mental health HPSAs (facility designations such as clinics and prisons are excluded), divided by Census population. '
             'Practitioners needed = HRSA\'s count of full-time practitioners required to remove those designations. Workforce columns are BLS employment per 100,000 residents; '
             '"n/a" means BLS did not publish an estimate. Counselors = substance abuse, behavioral disorder and mental health counselors; social workers = mental health and substance abuse social workers.'),
    'search_placeholder': 'Search your state…',
    'columns': [{'key': 'state', 'label': 'State', 'primary': True}, {'key': 'share', 'label': 'Residents in shortage areas'},
                {'key': 'needed', 'label': 'Practitioners needed'}, {'key': 'c', 'label': 'Counselors per 100k'}, {'key': 'p', 'label': 'Psychologists per 100k'},
                {'key': 'm', 'label': 'Family therapists per 100k'}, {'key': 's', 'label': 'MH social workers per 100k'}],
    'rows': [{'state': r['state'], 'share': pct(r['share']), 'needed': f"{r['needed']:,.0f}", 'c': f1(r['c']), 'p': f1(r['p']), 'm': f1(r['m']), 's': f1(r['s'])} for r in rows],
}
Path('data/therapist_access.json').write_text(json.dumps(out, indent=1), encoding='utf-8')
print('\n'.join(findings)); print('BLS year', year, 'states with counselor data', len(cr))
