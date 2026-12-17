from pathlib import Path
import csv
import math
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import ScalarFormatter, MaxNLocator

import argparse

parser = argparse.ArgumentParser(description="Plot Figures 4 and 5 from a complete benchmark.")
parser.add_argument("summary", type=Path, help="Run directory or summary.csv")
parser.add_argument("--out", type=Path)
args = parser.parse_args()
source = args.summary / "summary.csv" if args.summary.is_dir() else args.summary
root = args.out or source.parent / "figures"
with source.open(encoding="utf-8-sig", newline="") as stream:
    rows = list(csv.DictReader(stream))
if len(rows) != 168 or len({(r["dataset"], r["pattern_length"], r["method"]) for r in rows}) != 168:
    parser.error("Expected 168 unique dataset, length and method combinations.")
root.mkdir(parents=True, exist_ok=True)
lookup = {(r['dataset'], int(r['pattern_length']), int(r['method'])): r for r in rows}
names=['OPPM','Scaled OPPM','VSOPPM [1, 1]','VSOPPM [1, 2]','VSOPPM [0.5, 2]','VSOPPM [0.5, 3]']
colors=['#555555','#d89018','#3b75af','#5d9cbe','#31906b','#ae4f82']
groups={'timeseries': [(x,x) for x in ('DowJones','PM2.5','Power')],
'random':[(f'Random_alphabetSize_{v}', f'Random ({label})') for v,label in [(2,'2'),(4,'4'),(26,'26'),(1073741824,r'$2^{30}$')]]}
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':13,'pdf.fonttype':42})
def save(fig,name):
    for ext in ('.pdf','.png'):
        fig.savefig(root/(name+ext),dpi=200)
    plt.close(fig)
for group,datasets in groups.items():
    for kind,field in [('occurrences','mean_occurrences'),('runtime','mean_total_ms')]:
        fig,axes=plt.subplots(2,2,figsize=(9,8.1))
        fig.subplots_adjust(left=.092,right=.992,top=.905,bottom=.108,hspace=.48,wspace=.26)
        for ax,(dataset,title) in zip(axes.flat,datasets):
            for method in range(6):
                vals=[float(lookup[dataset,m,method][field]) for m in [5,7,9,11]]
                bars=ax.bar([i+(method-2.5)*.15 for i in range(4)],vals,width=.144,color=colors[method],label=names[method])
                if kind=='occurrences':
                    labels=[str(math.floor(v)) if v>=1 else ('<1' if v>0 else '0') for v in vals]
                    ax.bar_label(bars,labels=labels,fontsize=11,rotation=90,padding=2)
            ax.set_title(title,fontsize=15,fontweight='bold',pad=8)
            ax.set_xticks(range(4),[5,7,9,11])
            ax.set_xlim(-.51,3.51)
            ax.grid(axis='y',alpha=.25)
            ax.set_axisbelow(True)
            ax.set_ylim(0,ax.get_ylim()[1]*(1.32 if kind=='occurrences' else 1.04))
            fmt=ScalarFormatter(useMathText=True)
            fmt.set_powerlimits((-3,3))
            ax.yaxis.set_major_formatter(fmt)
            ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
            ax.tick_params(length=3,pad=3)
            ax.spines[['top','right']].set_visible(False)
        if group=='timeseries':
            axes[1,1].axis('off')
            axes[1,1].legend(*axes[0,0].get_legend_handles_labels(),loc='center',fontsize=16,frameon=False,labelspacing=.82)
        fig.supxlabel('Pattern length',fontsize=15,y=.012)
        fig.supylabel('Mean occurrences per pattern' if kind=='occurrences' else 'Mean running time (ms)',fontsize=14,x=.002)
        save(fig,f'benchmark_{kind}_{group}')
print("Created four benchmark panels from 168 summary rows.")
