"""Audit mapped tests against independent upstream and grammar inventories."""
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def audit(ids, rows, passed):
    errors = []
    seen = set()
    for row in rows:
        key = row['id']
        if key in seen or key not in ids:
            errors.append(f'{key}: duplicate or unknown')
        seen.add(key)
        status = row['status']
        if status == 'excluded' and row.get('reason', '').strip() and key.startswith('ref_'):
            continue
        if key.startswith('ref_') and 'graphql.' + key not in row.get('tests', []):
            errors.append(f'{key}: expected its own native test')
        if status != 'ported' or not row.get('tests') or not set(row['tests']) <= passed:
            errors.append(f'{key}: {status}, missing evidence')
    return errors + sorted(ids - seen)


def evidence(report):
    return {c['name'] for c in report['choices']
            if c.get('observation', {}).get('stop') == 'Complete'
            and c['observation']['ran'] and not c['cached']}


def coverage(total, excluded, productions):
    applicable = total - excluded
    return (f'Inventory: {total}/{total} accounted ({excluded} excluded)\n'
            f'Applicable inputs: {applicable}/{applicable} passing\n'
            f'Grammar: {productions}/{productions} named productions with passing witnesses\n'
            'Production lines: unmeasured (Blood 0.0.20 lacks source coverage output)\n'
            'Production branches: unmeasured (Blood 0.0.20 lacks branch coverage output)')


def main():
    report = json.loads(subprocess.check_output(
        ['blood', 'test', '--json', *sys.argv[1:]], env=dict(os.environ, BLOOD_NO_VERDICT_CACHE='1')))
    passed = evidence(report)
    if not report['ok'] or report['skipped'] or len(passed) != report['passed']:
        sys.exit('Incomplete test execution')
    cases = [json.loads(line)['id'] for line in (ROOT/'inventory.jsonl').read_text().splitlines()]
    grammar = (ROOT/'productions.txt').read_text().splitlines()
    if len(cases) != len(set(cases)) or len(cases) != 458 or len(set(grammar)) != 111:
        sys.exit('Invalid inventory')
    rows = json.loads((ROOT/'manifest.json').read_text())
    errors = audit(set(cases + grammar), rows, passed)
    if errors:
        sys.exit('\n'.join(errors))
    excluded = sum(row['status']=='excluded' for row in rows)
    print(coverage(len(cases), excluded, len(grammar)))


if __name__ == '__main__':
    main()
