from pathlib import Path
import csv
import math
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import ScalarFormatter

base = Path(__file__).resolve().parents[2]
root = base/'src/results/legacy_figures'
root.mkdir(parents=True, exist_ok=True)
rows = list(csv.DictReader(open(base/'reference/summary.csv', encoding='utf-8')))
lookup = {(r['dataset'], int(r['pattern_length']), int(r['method'])): r for r in rows}
names = ['Traditional OPPM (OPPM with filtration)', 'Scaled OPPM',
         'VSOPPM [1, 1]', 'VSOPPM [1, 2]', 'VSOPPM [0.5, 2]', 'VSOPPM [0.5, 3]']
colors = ['#555555', '#d89018', '#3b75af', '#5d9cbe', '#31906b', '#ae4f82']
groups = {
 'timeseries': [('DowJones','DowJones'), ('PM2.5','PM2.5'), ('Power','Power')],
 'random': [(f'Random_alphabetSize_{v}', f'Random ({label})') for v,label in
            [(2,'2'),(4,'4'),(26,'26'),(1073741824,r'$2^{30}$')]]}
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11, 'pdf.fonttype':42})
for group, datasets in groups.items():
 for kind, field in [('occurrences','mean_occurrences'), ('runtime','mean_total_ms')]:
  fig, axes = plt.subplots(2,2,figsize=(9,8))
  for ax,(dataset,title) in zip(axes.flat,datasets):
   for method in range(6):
    vals=[float(lookup[dataset,m,method][field]) for m in [5,7,9,11]]
    positions=[i+(method-2.5)*0.14 for i in range(4)]
    bars=ax.bar(positions,vals,width=0.135,color=colors[method],label=names[method])
    if kind=='occurrences':
     labels=[str(math.floor(v)) if v>=1 else ('<1' if v>0 else '0') for v in vals]
     ax.bar_label(bars,labels=labels,fontsize=9,rotation=90,padding=3)
   ax.set_title(title,fontweight='bold')
   ax.set_xticks(range(4),[5,7,9,11]); ax.set_xlabel('Pattern length')
   ax.set_ylabel('Mean occurrences per pattern' if kind=='occurrences' else 'Mean total time (ms)')
   ax.grid(axis='y',alpha=.25); ax.set_axisbelow(True)
   ax.set_ylim(0,ax.get_ylim()[1]*(1.30 if kind=='occurrences' else 1.04))
   fmt=ScalarFormatter(useMathText=True);fmt.set_powerlimits((-3,4));ax.yaxis.set_major_formatter(fmt)
  for ax in list(axes.flat)[len(datasets):]: ax.axis('off')
  handles,labels=axes.flat[0].get_legend_handles_labels()
  fig.legend(handles,labels,loc='upper center',ncol=2,frameon=False,fontsize=10,bbox_to_anchor=(.5,1))
  fig.tight_layout(rect=(0,0,1,.88),h_pad=2,w_pad=2)
  dest=root/f'benchmark_{kind}_{group}'
  fig.savefig(dest.with_suffix('.pdf'),bbox_inches='tight')
  fig.savefig(dest.with_suffix('.png'),dpi=140,bbox_inches='tight')
  plt.close(fig)
print('Created four benchmark figures from 168 summary rows.')
