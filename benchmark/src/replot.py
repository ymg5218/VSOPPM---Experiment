"""Refresh display labels and plots for completed runs without rerunning searches."""
import csv
import json
from run import HERE, LABELS, plots

for folder in sorted((HERE/'results').glob('*')):
    env_path, summary_path = folder/'environment.json', folder/'summary.csv'
    if not env_path.exists() or not summary_path.exists():
        continue
    env = json.loads(env_path.read_text(encoding='utf-8'))
    if env.get('status') != 'complete':
        print('Skipped incomplete run:', folder.name)
        continue
    labels = env['methods']
    labels[0] = LABELS[0]
    with summary_path.open(encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
        rows = list(reader)
    if 'method_name' in fields:
        for row in rows:
            row['method_name'] = labels[int(row['method'])]
        with summary_path.open('w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
    numeric = [{k: (v if k in ('dataset','method_name') else float(v)) for k,v in r.items()} for r in rows]
    for r in numeric:
        r['method'] = int(r['method'])
        r['pattern_length'] = int(r['pattern_length'])
    plots(numeric, folder, labels)
    env['display_label_update'] = 'Traditional OPPM (OPPM with filtration); original measurements and source hashes preserved'
    env_path.write_text(json.dumps(env, indent=2), encoding='utf-8')
    print('Replotted:', folder.name)
