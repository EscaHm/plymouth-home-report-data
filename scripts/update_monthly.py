#!/usr/bin/env python3
"""Create monthly rolling sold-price report from official HMLR yearly PPD CSV files.

Usage (with Internet access):
    python scripts/update_monthly.py --end 2026-08 --start 2025-08

Or, if you already have the files downloaded:
    python scripts/update_monthly.py --end 2026-08 --start 2025-08 --cache /path/to/price-paid-csv

This replaces the third-party seed with directly computed official-source figures.
Output: assets/plymouth-home-report-data.json

Definitions: PL1–PL9 postcode districts, post town PLYMOUTH (not Plymouth council
boundary); HMLR transaction category A, residential types D,S,T,F; rolling
12-calendar-month median; YoY percentage difference between successive
NON-overlapping 12-month medians, if both windows have >=20 records.
The yearly file is updated monthly, and may revise earlier periods.
"""
import argparse
import csv
import datetime as dt
import json
import statistics
import urllib.request
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
TYPES = ('D', 'S', 'T', 'F')
AREAS = tuple(f'PL{i}' for i in range(1, 10))
CAT_A = 'A'
MIN_CHANGE_SAMPLE = 20


def month_idx(date):
    return date.year * 12 + date.month - 1


def mstr(idx):
    return f'{idx//12:04d}-{idx%12+1:02d}'


def download(year, path):
    url = f'https://price-paid-data.publicdata.landregistry.gov.uk/pp-{year}.csv'
    print(f'Downloading {url} (may be over 100 MB)')
    req = urllib.request.Request(url, headers={'User-Agent':'EscapologyHome-PlymouthHomeReport/1.0 (research)'})
    tmp = path.with_suffix('.part')
    try:
        with urllib.request.urlopen(req, timeout=120) as src, open(tmp, 'wb') as dest:
            while True:
                block = src.read(1024 * 512)
                if not block: break
                dest.write(block)
        tmp.replace(path)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def load_records(years, cache, refresh=False):
    # Keyed by (month_index, PL district, property type); keep every sold price to calculate medians.
    data = defaultdict(list)
    total=0; accepted=0
    for year in years:
        path = cache / f'pp-{year}.csv'
        if refresh or not path.exists(): download(year, path)
        print('Reading', path)
        # Price Paid yearly CSV: no header, 16 columns, HMLR standard order.
        with path.open(newline='', encoding='utf-8-sig', errors='replace') as f:
            for r in csv.reader(f):
                total+=1
                if len(r) < 16: continue
                postcode = r[3].strip().upper(); outcode = postcode.split(' ',1)[0]
                if outcode not in AREAS or r[11].strip().upper() != 'PLYMOUTH': continue
                if r[14].strip().upper() != CAT_A or r[4].strip().upper() not in TYPES: continue
                try:
                    price=int(r[1]); date=dt.date.fromisoformat(r[2].split(' ')[0]);
                    if price<=0: continue
                except (ValueError, IndexError):continue
                data[(month_idx(date),outcode,r[4].strip().upper())].append(price)
                accepted+=1
    print(f'Parsed {total:,} national sales, used {accepted:,} qualifying Plymouth postal-town transactions.')
    return data


def window(data, end, postcode, property_type):
    prices=[]
    for m in range(end-11,end+1):
        for t in TYPES if property_type=='all' else (property_type,):
            prices.extend(data.get((m,postcode,t), []))
    return prices


def summary(data, end, area, typ):
    current=window(data,end,area,typ)
    if not current: return None
    previous=window(data,end-12,area,typ)
    med=statistics.median(current)
    result={'median':round(med), 'sales':len(current), 'yoy':None}
    if len(current)>=MIN_CHANGE_SAMPLE and len(previous)>=MIN_CHANGE_SAMPLE:
        prior=statistics.median(previous)
        if prior>0: result['yoy']=round((med/prior-1)*100,1)
    return result


def run():
    parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--end',required=True,help='Last transaction month to publish, e.g. 2026-08; verify the official release date')
    parser.add_argument('--start',help='Earliest report month, e.g. 2025-08 (default: 12 reports ending at --end)')
    parser.add_argument('--cache',type=Path,default=HERE/'hmlr-cache',help='Directory with downloaded pp-YYYY.csv yearly files')
    parser.add_argument('--output',type=Path,default=HERE/'assets/plymouth-home-report-data.json')
    parser.add_argument('--refresh',action='store_true',help='Redownload official yearly datasets, including retrospective corrections')
    args=parser.parse_args()
    try:
        end=month_idx(dt.date.fromisoformat(args.end+'-01'))
        start=month_idx(dt.date.fromisoformat(args.start+'-01')) if args.start else end-11
    except ValueError as e:parser.error(str(e))
    if start>end:parser.error('--start must be <= --end')
    # First report needs 12 mo history; year-on-year change needs 24 mo history.
    first_data_year=(start-23)//12
    final_data_year=end//12
    cache=args.cache.expanduser();cache.mkdir(parents=True,exist_ok=True)
    data=load_records(range(first_data_year,final_data_year+1),cache,refresh=args.refresh)
    latest_count=sum(len(prices) for (month,code,typ),prices in data.items() if month==end)
    if latest_count == 0:
        raise SystemExit(f"STOP: no qualifying sales with transaction dates in {mstr(end)}. The official yearly files may not yet include this period. Nothing written.")
    # Additional sanity check: the current calendar year's file needs broad month coverage.
    latest_year=end//12
    earlier_months=sum(len(prices) for (month,code,typ),prices in data.items() if month//12 == latest_year and month < end)
    if end%12 >= 6 and earlier_months < 200:
        raise SystemExit(f'STOP: too few earlier-year transactions ({earlier_months}) for {latest_year}; the annual CSV may be incomplete. Nothing written.')
    reports=[]
    for i in range(start,end+1):
        area_stats={}
        for code in AREAS:
            rows={}
            for typ in ('all',)+TYPES:
                stat=summary(data,i,code,typ)
                if stat:rows[typ]=stat
            if rows:area_stats[code]=rows
        end_date=dt.date(i//12,i%12+1,1)
        next_month=dt.date((i+1)//12,(i+1)%12+1,1)
        last_day=next_month-dt.timedelta(days=1)
        first_month=dt.date((i-11)//12,(i-11)%12+1,1)
        reports.append({'month':mstr(i),'label':end_date.strftime('%B %Y'),
                        'start':first_month.isoformat(),'end':last_day.isoformat(),
                        'source':'HM Land Registry yearly Price Paid Data, retrieved '+dt.date.today().isoformat(),
                        'areas':area_stats})
        counts=sum(area_stats.get(x,{}).get('all',{}).get('sales',0) for x in AREAS)
        print(mstr(i), counts, 'transactions')
    if not reports or len(reports[-1]['areas']) != len(AREAS):
        raise SystemExit("STOP: latest report is missing one or more PL1–PL9 postcode areas. Nothing written.")
    if sum(reports[-1]['areas'][a]['all']['sales'] for a in AREAS) < 1000:
        raise SystemExit("STOP: unexpectedly few qualifying records in the latest rolling 12 months. Nothing written.")
    output={
        'title':'The Plymouth Home Report',
        'geography':'PL1–PL9 postcode districts in the PLYMOUTH post town; these are not Plymouth City Council boundaries',
        'status':'official-land-registry-derived',
        'method':'Rolling 12-month median prices and registered sales, HMLR category A, property types D/S/T/F, post town PLYMOUTH. YoY comparisons of adjacent 12-month medians; only displayed where both periods have at least 20 transactions. Not a constant-quality index.',
        'data_origin':'https://www.gov.uk/government/statistical-data-sets/price-paid-data-yearly-file',
        'source_updated':dt.date.today().isoformat(),
        'land_registry_release':mstr(end),
        'date_note':'Recent months may be incomplete. HM Land Registry revises past transactions in subsequent releases. Yearly files were used to reflect corrections.',
        'reports':reports
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print('Wrote',args.output)
    print('Latest edition:', mstr(end), '|', sum(reports[-1]['areas'][a]['all']['sales'] for a in AREAS), 'recorded transactions')

if __name__=='__main__': run()
