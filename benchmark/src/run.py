"""Run directly in VS Code, or use --help. No third-party packages required."""
import argparse
import csv
import hashlib
import json
import platform
import shutil
import statistics
import subprocess
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
LABELS = ['Traditional OPPM (OPPM with filtration)', 'Scaled OPPM', 'VSOPPM [1, 1]',
          'VSOPPM [1, 2]', 'VSOPPM [0.5, 2]', 'VSOPPM [0.5, 3]']

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def summarize(raw, destination, dataset):
    groups = defaultdict(list)
    with raw.open(newline='') as f:
        for row in csv.DictReader(f):
            groups[int(row['method'])].append({k: int(v) for k, v in row.items()})
    results = []
    for method, rows in sorted(groups.items()):
        counts = {}
        for r in rows:
            key = r['pattern_id']
            if key in counts and counts[key] != r['occurrences']:
                raise ValueError('Unstable count')
            counts[key] = r['occurrences']
        results.append(dict(dataset=dataset, pattern_length=rows[0]['pattern_length'],
            text_length=rows[0]['text_length'], method=method, method_name=LABELS[method],
            patterns=len(counts), measured_runs=len(rows),
            total_occurrences=sum(counts.values()),
            mean_occurrences=statistics.mean(counts.values()),
            patterns_with_matches=sum(v > 0 for v in counts.values()),
            mean_preprocess_ms=statistics.mean(r['preprocess_ns'] for r in rows)/1e6,
            mean_search_ms=statistics.mean(r['search_ns'] for r in rows)/1e6,
            mean_total_ms=statistics.mean(r['total_ns'] for r in rows)/1e6,
            median_total_ms=statistics.median(r['total_ns'] for r in rows)/1e6))
    return results

def plots(rows, out, labels):
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        print('matplotlib is unavailable; CSV results are saved. Install it to generate plots.')
        return
    for dataset in sorted({r['dataset'] for r in rows}):
        data = [r for r in rows if r['dataset'] == dataset]
        lengths = sorted({r['pattern_length'] for r in data})
        for metric, ylabel, suffix in [('total_occurrences','Returned occurrences (sum over query rows)','occurrences'),
                                       ('mean_total_ms','Mean construction + search time (ms/query)','runtime')]:
            fig, ax = plt.subplots(figsize=(15,7))
            for method, color in enumerate(['#2196f3','#ff9800','#81c784','#4caf50','#009688','#673ab7'][:len(labels)]):
                vals = [next(r[metric] for r in data if r['method']==method and r['pattern_length']==m) for m in lengths]
                bars=ax.bar([i+(method-(len(labels)-1)/2)*.13 for i in range(len(lengths))],vals,.13,label=labels[method],color=color,edgecolor='black')
                ax.bar_label(bars,fmt='%.2f' if suffix=='runtime' else '%.0f',fontsize=7,rotation=90,padding=3)
            ax.set_xticks(range(len(lengths)),lengths); ax.set_xlabel('Pattern length');ax.set_ylabel(ylabel)
            ax.set_title(dataset);ax.legend();ax.grid(axis='y',alpha=.3);ax.set_axisbelow(True)
            fig.tight_layout();fig.savefig(out/f'{dataset}_{suffix}.png',dpi=200);plt.close(fig)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,default=HERE.parent/'data')
    p.add_argument('--repeats',type=int,default=3)
    p.add_argument('--warmup',type=int,default=1)
    p.add_argument('--limit',type=int,default=0,help='First N query rows per file; 0 means all 1000')
    p.add_argument('--dataset',default='',help='Substring of dataset name, e.g. DowJones or Random_alphabetSize_2_')
    p.add_argument('--lengths',type=int,nargs='+',default=[5,7,9,11])
    p.add_argument('--compiler',default='g++');p.add_argument('--no-plots',action='store_true')
    a=p.parse_args()
    if a.repeats<1 or a.warmup<0 or a.limit<0: p.error('Invalid repetition/limit settings')
    jobs=[]
    for t in sorted(a.data.glob('*/*_tLen_*.txt')):
        dataset=t.name.split('_tLen_')[0]
        if a.dataset not in dataset+'_':continue
        for m in a.lengths:
            pattern=t.with_name(f'{dataset}_pLen_{m}_1000.txt')
            if not pattern.exists():raise FileNotFoundError(pattern)
            jobs.append((dataset,t,pattern))
    if not jobs:raise RuntimeError('No input files selected')
    out=HERE/'results'/datetime.now().strftime('%Y%m%d_%H%M%S_%f');out.mkdir(parents=True)
    compiler=shutil.which(a.compiler)
    if not compiler:raise RuntimeError('g++ not found; specify --compiler')
    binary=out/'benchmark.exe'; flags=['-std=c++17','-O2','-DNDEBUG']
    command=[compiler,*flags,str(HERE/'benchmark.cpp'),'-o',str(binary)]
    subprocess.run(command,check=True)
    sources=[HERE/'benchmark.cpp',HERE/'run.py',*sorted((HERE/'headers').glob('*.h'))]
    inputs=sorted({x for _,t,p in jobs for x in (t,p)})
    labels=LABELS
    metadata=dict(status='running',settings={k:str(v) if isinstance(v,Path) else v for k,v in vars(a).items()},
        methods=labels,scaled_scale_domain='All positive integer scales',
        platform=platform.platform(),processor=platform.processor(),python=sys.version,
        compiler=subprocess.check_output([compiler,'--version'],text=True),compile_command=command,
        hashes={str(x.resolve()):digest(x) for x in sources+inputs})
    if platform.system()=='Windows':
        try:metadata['cpu']=subprocess.check_output(['powershell','-NoProfile','-Command',"$ErrorActionPreference='Stop'; Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors | ConvertTo-Json"],text=True,errors='replace',stderr=subprocess.PIPE).strip()
        except subprocess.SubprocessError:metadata['cpu_query_status']='unavailable; see processor field or record CPU manually'
    env=out/'environment.json';env.write_text(json.dumps(metadata,indent=2),encoding='utf-8')
    summary=[]
    for index,(dataset,t,pattern) in enumerate(jobs,1):
        print(f'[{index}/{len(jobs)}] {pattern.name}',flush=True)
        raw=out/(pattern.stem+'_raw.csv')
        subprocess.run([str(binary),str(t.resolve()),str(pattern.resolve()),str(int(dataset.startswith('Random'))),
                        str(a.repeats),str(a.warmup),str(a.limit),str(raw)],check=True)
        summary.extend(summarize(raw,out,dataset))
        with (out/'summary.csv').open('w',newline='',encoding='utf-8') as f:
            w=csv.DictWriter(f,fieldnames=list(summary[0]));w.writeheader();w.writerows(summary)
    if not a.no_plots:plots(summary,out,labels)
    metadata['status']='complete';env.write_text(json.dumps(metadata,indent=2),encoding='utf-8')
    print(f'Results: {out}')

if __name__=='__main__':main()
