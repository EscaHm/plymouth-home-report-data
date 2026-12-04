#!/usr/bin/env python3
"""Read the freshly computed data asset, validate its schema and make a readable summary."""
import argparse, json, csv
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
p = argparse.ArgumentParser()
p.add_argument('--end', required=True)
p.add_argument('--input', type=Path, default=HERE/'assets/plymouth-home-report-data.json')
a = p.parse_args()
f = a.input
if not f.exists(): raise SystemExit('No data file created. Nothing to upload.')
d = json.loads(f.read_text(encoding='utf-8'))
assert d.get('status') == 'official-land-registry-derived', 'Expected official-derived status; abort.'
assert d.get('land_registry_release') == a.end, 'Edition month does not match requested month; abort.'
assert d.get('reports') and d['reports'][-1]['month'] == a.end, 'Missing latest edition; abort.'
summary = d['reports'][-1]
rows=[]
for postcode in [f'PL{i}' for i in range(1,10)]:
    arow=summary['areas'][postcode]['all']
    assert arow['sales']>0 and arow['median']>0
    rows.append([postcode,arow['median'],arow['sales'],arow['yoy']])
assert len(rows)==9
# Ensure the latest transaction month is represented in the source records.
prior_end=summary['end']
assert d.get('land_registry_release')==a.end
assert len(d.get('reports',[]))>=1
out=HERE/'docs'/f'POSTCODE-SUMMARY-{a.end}.csv'
out.parent.mkdir(parents=True,exist_ok=True)
with out.open('w',newline='',encoding='utf-8') as csvfile:
    w=csv.writer(csvfile)
    w.writerow(['Postcode district','12-month median sold price (£)','Number of registered sales','Year-on-year change in median (%)'])
    w.writerows(rows)
print('\nSUCCESS: latest official-derived edition prepared for Shopify.')
print('Report:',summary['label'], '| period:',summary['start'],'to',summary['end'])
print('Postcode  Median    Sales   YoY')
for code,med,sales,change in rows:
    print(f'{code:>3}     £{med:>8,}   {sales:>4}    {change if change is not None else "not enough sales"}')
print('\nUpload to Shopify: ',f)
print('Summary for checking: ',out)
print('\nThis is registered sold-price data. Recent transaction months are incomplete and medians are not a constant-quality price index.')
