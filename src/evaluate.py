"""Closed timestamp intervals in seconds, exact arithmetic on 16 Hz sample indices."""
import csv, re, subprocess
from fractions import Fraction
from pathlib import Path
from collections import defaultdict, Counter
from encode import HZ

COUNTS=['windows','central','screened','ratio_tests','boundary']
FIELDS=['occurrences','TP','FP','FN','precision_pct','recall_pct','F1_pct',*COUNTS]

def read_intervals(path):
    result=[]
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        if not line.strip(): continue
        m=re.fullmatch(r'\s*\[?\s*(\d+(?:\.\d+)?)\s*[,\s]\s*(\d+(?:\.\d+)?)\s*\]?\s*',line)
        if not m: raise ValueError(f'{path}: expected [start,end] seconds, got {line}')
        a,b=(Fraction(x)*HZ for x in m.groups())
        if a>b: raise ValueError(f'{path}: reversed interval')
        result.append((a,b))
    if not result or len(set(result))!=len(result):
        raise ValueError(f'{path}: empty or duplicate annotations')
    return result

def classify(hits,targets):
    seen=set()
    records=[]
    for s,e in sorted(hits):
        containing=[j for j,(a,b) in enumerate(targets) if a<=s and e<=b]
        target=None
        if not targets: reason='negative_song'
        elif not containing:
            reason='partial' if any(s<=b and a<=e for a,b in targets) else 'outside'
        else:
            # In start order, any later hit fitting the earliest-ending
            # eligible target also fits every other currently eligible target.
            j=min(containing, key=lambda k: (k in seen, targets[k][1], k))
            target=j+1
            if j in seen: reason='duplicate'
            else:
                seen.add(j)
                reason='hit'
        records.append([s,e,s/HZ,e/HZ,target,'TP' if reason=='hit' else 'FP',reason])
    missing=[j+1 for j in range(len(targets)) if j not in seen]
    return records,missing,Counter(occurrences=len(hits),TP=len(seen),FP=len(hits)-len(seen),FN=len(missing))

def metrics(c):
    t,p,n=(c[k] for k in ('TP','FP','FN'))
    pct=lambda a,b: round(100*a/b,6) if b else 0
    return [c['occurrences'],t,p,n,pct(t,t+p),pct(t,t+n),pct(2*t,2*t+p+n),
            *(c.get(k,'') for k in COUNTS)]

METHODS={'Traditional_OPPM','Scaled_OPPM'} | {
    f'VSOPPM[{lo},{hi}]' for lo in ('0.25','0.5','0.75','1') for hi in (1,2,3,5)
}

def search(binary,pattern,texts):
    def pack(x): return f'{len(x)} '+' '.join(map(str,x))
    data='\n'.join([str(len(texts)),pack(pattern),*map(pack,texts.values())])+'\n'
    lines=subprocess.run([str(binary.resolve())],text=True,input=data,capture_output=True,check=True).stdout.splitlines()
    count=len(METHODS)
    if len(lines)!=count*len(texts): raise ValueError('unexpected matcher output size, rebuild search.cpp')
    for i,(song,t) in enumerate(texts.items()):
        methods=set()
        for line in lines[count*i:count*(i+1)]:
            method,*vals=line.split()
            if method not in METHODS: raise ValueError(f'unexpected method: {method}')
            if method in methods: raise ValueError('repeated method')
            methods.add(method)
            hits=[tuple(map(int,h.split(':'))) for h in vals[5:]]
            if any(not 0<=s<=e<len(t) for s,e in hits): raise ValueError('invalid bounds')
            stats=dict(zip(COUNTS,map(int,vals[:5]))) if method.startswith('VSOPPM') else {}
            yield song,method,hits,stats

def evaluate(binary,patterns,texts,labels,out):
    out.mkdir(parents=True,exist_ok=False)
    by_query=defaultdict(Counter)
    pooled=defaultdict(Counter)
    with (out/'pairs.csv').open('w',newline='',encoding='utf8') as pf, \
         (out/'occurrences.csv').open('w',newline='',encoding='utf8') as hf, \
         (out/'misses.csv').open('w',newline='',encoding='utf8') as mf:
        pairs,occ,miss=map(csv.writer,[pf,hf,mf])
        keys=['pattern','song','method']
        pairs.writerow(keys+FIELDS)
        occ.writerow(keys+['start_sample','end_sample','start_s','end_s','target_id','result','reason'])
        miss.writerow(keys+['target_id','start_s','end_s'])
        for query,p in patterns.items():
            for song,method,hits,stats in search(binary,p,texts):
                targets=labels[query] if query==song else []
                records,missing,c=classify(hits,targets)
                c.update(stats)
                key=[query,song,method]
                pairs.writerow(key+metrics(c))
                occ.writerows(key+r for r in records)
                for j in missing:
                    miss.writerow(key+[j]+[float(x/HZ) for x in targets[j-1]])
                by_query[query,method].update(c)
                pooled[method,].update(c)
    for filename,keys,counts in [('by_pattern',['pattern','method'],by_query),('overall',['method'],pooled)]:
        with (out/(filename+'.csv')).open('w',newline='',encoding='utf8') as f:
            w=csv.writer(f)
            w.writerow(keys+FIELDS)
            for key,c in counts.items():
                w.writerow(list(key)+metrics(c))
