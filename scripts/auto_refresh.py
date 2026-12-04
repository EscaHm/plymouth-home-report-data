#!/usr/bin/env python3
"""Safely publish newly released HMLR Price Paid Data to GitHub Pages.

On scheduled runs, the existing JSON remains intact unless a new official
release is detected, processed, and validated. Avoids Shopify theme writes.

For offline QA after obtaining CSVs manually:
  python scripts/auto_refresh.py --month 2026-10 --cache /mnt/data --force --dry-run
"""
import argparse
import datetime as dt
import json
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / 'docs/plymouth-home-report-data.json'
HMLR_PAGE = 'https://www.gov.uk/government/statistical-data-sets/price-paid-data-yearly-file'
MONTHS = {m.lower(): i for i, m in enumerate(['January','February','March','April','May','June','July','August','September','October','November','December'], 1)}


def official_release():
    request = urllib.request.Request(HMLR_PAGE, headers={'User-Agent':'EscapologyHomePropertyReport/1.0'})
    with urllib.request.urlopen(request, timeout=40) as response:
        html = response.read().decode('utf-8', errors='replace')
    # The government page's update history states: "Information supplied for
    # Price Paid Data as of October 2026." This is its official dated release.
    matches = re.findall(r'(?:Price\s+Paid\s+Data\s+as\s+of|[Dd]ata\s+from)\s+([A-Za-z]+)\s+(20\d{2})', html, re.IGNORECASE)
    parsed = []
    for name, year in matches:
        month = MONTHS.get(name.lower())
        if month:
            parsed.append(f'{year}-{month:02d}')
    if not parsed:
        raise RuntimeError('Cannot identify the most recent reporting month on the official GOV.UK page; no changes made')
    return max(parsed)


def validate_json(path, month):
    d = json.loads(path.read_text(encoding='utf-8'))
    if d.get('status') != 'official-land-registry-derived':
        raise RuntimeError('Invalid report provenance')
    if d.get('land_registry_release') != month or not d.get('reports') or d['reports'][-1].get('month') != month:
        raise RuntimeError('Report month mismatch')
    for r in d['reports']:
        for i in range(1, 10):
            a = r.get('areas', {}).get(f'PL{i}', {}).get('all')
            if not a or a.get('sales', 0) < 1 or a.get('median', 0) < 10000:
                raise RuntimeError(f'Missing/implausible data: PL{i} in {r.get("month")}')
    total = sum(d['reports'][-1]['areas'][f'PL{i}']['all']['sales'] for i in range(1, 10))
    if total < 1000:
        raise RuntimeError(f'Abnormally few transactions ({total}) — not publishing')
    if d['reports'][0].get('month') != '2026-08':
        raise RuntimeError('Historical starting edition was unexpectedly changed')
    return total, d


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--month', help='Explicit month override for local tests (YYYY-MM)')
    p.add_argument('--cache', type=Path, help='Use local HMLR CSVs rather than download new copies')
    p.add_argument('--dry-run', action='store_true', help='Validate without replacing public JSON')
    p.add_argument('--force', action='store_true', help='Recompute even if edition already published')
    args = p.parse_args()
    present = json.loads(LIVE.read_text(encoding='utf-8'))
    current = present['land_registry_release']
    target = args.month or official_release()
    if not re.fullmatch(r'20\d{2}-(0[1-9]|1[0-2])', target):
        raise SystemExit(f'Bad release month: {target}')
    now = dt.date.today()
    if target >= f'{now.year}-{now.month:02d}':
        raise SystemExit(f'Official release month {target} cannot be the current/future transaction month. No changes.')
    print(f'Current edition: {current}; official release: {target}', flush=True)
    if target <= current and not args.force:
        print('No new Land Registry release; no downloads or updates required.')
        return
    with tempfile.TemporaryDirectory(prefix='plymouth-hmlr-') as tmp:
        temp = Path(tmp)
        output = temp / 'report.json'
        cmd = [sys.executable, str(ROOT/'scripts/update_monthly.py'),
               '--start','2026-08','--end',target,
               '--output',str(output), '--cache',str(args.cache or temp/'hmlr-cache')]
        if not args.cache: cmd.append('--refresh')
        subprocess.run(cmd, check=True)
        total, data = validate_json(output, target)
        # Ensure that a newly calculated edition preserves the known months.
        expected_start = dt.date.fromisoformat('2026-08-01')
        expected_end = dt.date.fromisoformat(target+'-01')
        required = (expected_end.year-expected_start.year)*12 + expected_end.month-expected_start.month + 1
        if len(data['reports']) != required:
            raise RuntimeError('Generated report has missing months, refused')
        print(f'Validated {target}: {total:,} PL1–PL9 recorded sales.', flush=True)
        if args.dry_run:
            print('Dry run complete; published JSON untouched.')
            return
        new = LIVE.with_suffix('.new')
        new.write_text(output.read_text(encoding='utf-8'), encoding='utf-8')
        new.replace(LIVE)
        print(f'Updated {LIVE}; git workflow will publish only if this file changed.', flush=True)


if __name__ == '__main__':
    main()
