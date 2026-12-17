"""Plot mean returned occurrences per pattern from the completed experiment."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent/'reference/summary.csv'
OUT = ROOT/'results/average_occurrences'
OUT.mkdir(parents=True, exist_ok=True)
DATASETS = ['DowJones','PM2.5','Power','Random_alphabetSize_2',
            'Random_alphabetSize_4','Random_alphabetSize_26','Random_alphabetSize_1073741824']
LABELS = ['Traditional OPPM (OPPM with filtration)','Scaled OPPM',
          'VSOPPM [1, 1]','VSOPPM [1, 2]','VSOPPM [0.5, 2]','VSOPPM [0.5, 3]']
COLORS = ['#2196f3','#ff9800','#81c784','#4caf50','#009688','#673ab7']
rows = list(csv.DictReader(SOURCE.open(encoding='utf-8')))
for r in rows:
    r['avg'] = int(r['total_occurrences'])/int(r['patterns'])
    assert abs(r['avg']-float(r['mean_occurrences']))<1e-8
    r['exact_avg'] = r['avg']
    if r['avg'] >= 1:
        r['avg'] = int(r['total_occurrences']) // int(r['patterns'])

def display(value, grouped=False):
    if 0 < value < 1:
        return '< 1'
    return format(int(value), ',' if grouped else 'd')

with (OUT/'mean_occurrences_by_length.csv').open('w',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f);w.writerow(['Dataset','Text length','Pattern length','Patterns']+LABELS)
    for d in DATASETS:
        for m in [5,7,9,11]:
            g=[next(r for r in rows if r['dataset']==d and int(r['pattern_length'])==m and int(r['method'])==i) for i in range(6)]
            w.writerow([d,g[0]['text_length'],m,g[0]['patterns']]+[display(r['avg']) for r in g])

def title(d):
    return d.replace('Random_alphabetSize_1073741824','Random (alphabet size = 2^30)').replace('Random_alphabetSize_','Random (alphabet size = ')+(')' if d.startswith('Random') and '1073741824' not in d else '')

def draw(ax,d,compact=False):
    for i,(label,color) in enumerate(zip(LABELS,COLORS)):
        values=[next(r['avg'] for r in rows if r['dataset']==d and int(r['pattern_length'])==m and int(r['method'])==i) for m in [5,7,9,11]]
        bars=ax.bar([j+(i-2.5)*.13 for j in range(4)],values,.13,color=color,edgecolor='black',linewidth=.4,label=label)
        if not compact:
            ax.bar_label(bars,labels=[display(v,True) for v in values],rotation=90,padding=3,fontsize=8)
        else:
            ax.bar_label(bars,labels=['< 1' if 0<v<1 else '' for v in values],rotation=90,padding=3,fontsize=7)
    ax.set_xticks(range(4),[5,7,9,11]);ax.set_xlabel('Pattern length')
    ax.set_ylabel('Mean occurrences per pattern');ax.set_title(title(d),pad=12)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v,p:f'{v:,.0f}'))
    ax.grid(axis='y',alpha=.25);ax.set_axisbelow(True);ax.margins(y=.27 if not compact else .12)

for d in DATASETS:
    fig,ax=plt.subplots(figsize=(15,8));draw(ax,d)
    fig.legend(*ax.get_legend_handles_labels(),loc='upper center',bbox_to_anchor=(.5,.98),ncol=3,fontsize=10)
    fig.text(.5,.02,'Means >= 1 are rounded down; "< 1" denotes 0 < mean < 1 (bar retains fractional height); 0 denotes no matches.',ha='center',fontsize=10)
    fig.tight_layout(rect=(0,.05,1,.87));fig.savefig(OUT/f'{d}_mean_occurrences.png',dpi=220);plt.close(fig)

fig,axes=plt.subplots(4,2,figsize=(18,20))
for ax,d in zip(axes.flat,DATASETS):draw(ax,d,True)
axes.flat[-1].axis('off')
fig.legend(*axes.flat[0].get_legend_handles_labels(),loc='upper center',ncol=3,fontsize=11)
fig.suptitle('Mean matching occurrences per pattern',y=.95,fontsize=19)
fig.tight_layout(rect=(0,.03,1,.93));fig.text(.5,.015,'Means >= 1 rounded down; "< 1" denotes 0 < mean < 1; 0 means no matches. Y-axis scales differ.',ha='center',fontsize=12)
fig.savefig(OUT/'All_datasets_mean_occurrences.png',dpi=160);plt.close(fig)
for d in DATASETS:
    values=[]
    for i in range(6):
        g=[r for r in rows if r['dataset']==d and int(r['method'])==i]
        values.append(sum(int(r['total_occurrences']) for r in g)//sum(int(r['patterns']) for r in g))
    print(d, ' | '.join(f'{v:,}' for v in values))
print(OUT)
