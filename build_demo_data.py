import csv, sys, collections
src, out_prof, out_ctx = sys.argv[1], sys.argv[2], sys.argv[3]
SEL = {('0492','01'):'Austin', ('0659','01'):'Northfield', ('0256','01'):'Red Wing', ('0742','01'):'St. Cloud',
       ('0001','03'):'Minneapolis', ('0625','01'):'St. Paul'}
RACE = {'American Indian':['American Indian or Alaska Native students','American Indian Students'],
        'Asian':['Asian students'], 'Black':['Black or African American students'], 'Hispanic':['Hispanic or Latino students'],
        'White':['White students'], 'Two or more races':['Students with two or more races']}
def group_of(cat, desc, year):
    d = (desc or '').strip(); c = (cat or '').strip()
    if c == 'All Categories' and d.lower() == 'all students': return 'All students'
    if c == 'Economic Status' and d == 'Students eligible for free/reduced-price meals': return 'Free/reduced-price meals'
    if c == 'English Proficiency' and d == 'English learners': return 'English learners'
    if c == 'Special Education' and d == 'Students receiving special education services': return 'Special education'
    # race: 2019 and 2021 use "Race/Ethnicity"; 2022 on, use the state definition
    race_cat = 'Race/Ethnicity' if year in (2019, 2021) else 'State Race/Ethnicity'
    if c == race_cat:
        for g, names in RACE.items():
            if d in names: return g
    return None
def num(v):
    try: return float(v)
    except: return None
rows = list(csv.DictReader(open(src, encoding='utf-8')))
prof = []
by_dist = collections.defaultdict(dict)
for r in rows:
    if r['level'] not in ('state', 'district'): continue
    y = int(r['year']); g = group_of(r['report_category'], r['report_description'], y)
    if g is None: continue
    key = (r['district_number'], r['district_type'])
    pct = num(r['pct_proficient']);
    if pct is None: pct = num(r['pct_proficient_reported'])
    tested = num(r['count_tested'])
    supp = r['filtered'] == 'Y' or pct is None
    if r['level'] == 'state' or key in SEL:
        geo = 'Minnesota' if r['level'] == 'state' else SEL[key]
        prof.append({'geography': geo, 'geo_type': 'State' if geo == 'Minnesota' else 'District', 'year': y, 'group': g,
                     'tested': int(tested) if tested is not None else '', 'proficient_pct': '' if supp else round(pct, 1),
                     'suppressed': 'Yes' if supp else 'No'})
    if r['level'] == 'district' and g in ('All students', 'Free/reduced-price meals'):
        by_dist[(y, key)][g] = (tested, None if supp else pct, r['district_name'])
prof.sort(key=lambda x: (x['geography'], x['group'], x['year']))
with open(out_prof, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(prof[0])); w.writeheader(); w.writerows(prof)
latest = max(int(r['year']) for r in rows)
ctx = []
for (y, key), d in by_dist.items():
    if y != latest or 'All students' not in d: continue
    t_all, p_all, name = d['All students']
    t_frp = d.get('Free/reduced-price meals', (None, None, None))[0]
    if not t_all or p_all is None or t_frp is None: continue
    ctx.append({'district': SEL.get(key, name), 'district_key': '-'.join(key), 'highlight': 'Yes' if key in SEL else 'No',
                'year': y, 'tested': int(t_all), 'frp_share_pct': round(100 * t_frp / t_all, 1), 'proficient_pct': round(p_all, 1)})
st = [r for r in prof if r['geography'] == 'Minnesota' and r['year'] == latest]
ctx.sort(key=lambda x: (x['highlight'], x['district']))
with open(out_ctx, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(ctx[0])); w.writeheader(); w.writerows(ctx)
print(len(prof), len(ctx), latest)
print(collections.Counter((r['geography']) for r in prof))
print([c for c in ctx if c['highlight'] == 'Yes'])
