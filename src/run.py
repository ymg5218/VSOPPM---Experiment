"""Prepare independent texts or evaluate the complete query x song matrix."""
import argparse,csv,hashlib,os,re
from pathlib import Path
from encode import HZ,SHORT_NOTE_SAMPLES,select_track,encode_melody
from evaluate import evaluate,read_intervals

BASE=Path(__file__).resolve().parents[1]

def rows(file):
    with file.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))

def digest(data):
    return hashlib.sha256(data).hexdigest()

def encode_texts(root,songs):
    import pretty_midi
    texts,info={},[]
    for row in songs:
        key=row['id']
        f=root/row['midi']
        mid=pretty_midi.PrettyMIDI(str(f))
        track=row.get('track') or str(select_track(mid))
        seq=encode_melody(mid,track)
        if not any(seq): raise ValueError(f'{key}: empty melody')
        if seq in texts.values(): raise ValueError(f'{key}: duplicate melody')
        texts[key]=seq
        info.append([key,row['midi'],track,len(seq),len(seq)/HZ,digest(f.read_bytes()),digest(bytes(seq))])
    return texts,info

def encode_patterns(archive,root,covers,allow_pending=False):
    import pretty_midi
    sources=rows(root/'pattern_sources.csv')
    by_id={r['id']:r for r in sources}
    if len(by_id)!=len(sources):
        raise ValueError('Duplicate pattern source IDs')
    patterns,info={},[]
    for cover in covers:
        key=cover['id']
        row=by_id.get(key)
        if not row or not all(row.get(k) for k in ('midi','track','start','stop')):
            if not allow_pending:
                raise ValueError(f'{key}: missing original MIDI, track or interval in pattern_sources.csv')
            print(f'{key}: pending original MIDI, track or interval')
            continue
        f=archive/row['midi']
        start,stop=int(row['start']),int(row['stop'])
        seq=encode_melody(pretty_midi.PrettyMIDI(str(f)),row['track'],start,stop)
        if not any(seq):
            raise ValueError(f'{key}: empty query')
        patterns[key]=seq
        info.append([key,row['midi'],row['track'],start,stop,len(seq),HZ,SHORT_NOTE_SAMPLES,
                     digest(f.read_bytes()),digest(bytes(seq))])
    return patterns,info

def read_sequence(path):
    fields=path.read_text(encoding='utf-8-sig').split()
    if not all(re.fullmatch(r'[0-9]{1,3}',s) and int(s)<=127 for s in fields):
        raise ValueError(f'{path}: expected integer pitches in 0..127')
    seq=list(map(int,fields))
    if not any(seq):
        raise ValueError(f'{path}: empty or silent sequence')
    return seq

def load_sequences(root,covers,songs):
    """Read final samples verbatim. Only reuse provenance for matching pitches."""
    patterns,texts,pinfo,info={},{},[],[]
    def manifest(name):
        path=root/'provenance'/name
        return {r['id']:r for r in rows(path)} if path.exists() else {}
    def source(records,key,seq):
        row=records.get(key,{})
        sha=digest(bytes(seq))
        if row.get('pitch_sha256')!=sha:
            print(f'{key}: no matching MIDI provenance for stored sequence')
            row={}
        return row,sha
    originals=manifest('pattern_sources.csv')
    recordings=manifest('sources.csv')
    for cover in covers:
        key=cover['id']
        seq=read_sequence(root/'patterns'/cover['pattern'])
        patterns[key]=seq
        row,sha=source(originals,key,seq)
        pinfo.append([key,*[row.get(k,'') for k in ('midi','track','start','stop')],
                      len(seq),HZ,SHORT_NOTE_SAMPLES,row.get('midi_sha256',''),sha])
    seen=set()
    for song in songs:
        key=song['id']
        seq=read_sequence(root/'texts'/(key+'.txt'))
        row,sha=source(recordings,key,seq)
        if sha in seen:
            raise ValueError(f'{key}: duplicate melody')
        seen.add(sha)
        texts[key]=seq
        info.append([key,row.get('midi',''),row.get('track',''),len(seq),len(seq)/HZ,
                     row.get('midi_sha256',''),sha])
    return patterns,pinfo,texts,info

def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['prepare','check','run'])
    p.add_argument('--archive',type=Path,default=BASE.parent/'archive')
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--songs',type=int)
    p.add_argument('--covers-only',action='store_true',help='Use all paired covers as the shared collection without backgrounds')
    p.add_argument('--inputs',type=Path,default=BASE/'inputs')
    args=p.parse_args()
    root=args.inputs
    covers=rows(root/'covers.csv')
    songs=covers if args.covers_only else covers+rows(root/'backgrounds.csv')
    keys=[r['id'] for r in songs]
    if not covers or len(set(keys))!=len(keys) or not all(re.fullmatch('[A-Za-z0-9_-]+',x) for x in keys):
        p.error('Use unique, nonempty ASCII song IDs')
    if args.action!='prepare' and args.songs!=len(songs):
        p.error('Specify the exact collection size with --songs')
    if args.action!='prepare' and not args.covers_only and len(songs)<=len(covers):
        p.error('Supply the background list or use --covers-only for a pilot')
    if args.out.exists(): p.error('Choose a new output directory')
    labels={}
    if args.action=='prepare':
        patterns,pinfo=encode_patterns(args.archive,root,covers,allow_pending=True)
        for song in songs:
            if not song['midi']:
                print(f"{song['id']}: pending text MIDI selection")
        texts,info=encode_texts(args.archive,[r for r in songs if r['midi']])
    else:
        patterns,pinfo,texts,info=load_sequences(root,covers,songs)
        for row in covers:
            key=row['id']
            labels[key]=read_intervals(root/'intervals'/(key+'.txt'))
    for key,intervals in labels.items():
        if any(b>len(texts[key]) for a,b in intervals):
            raise ValueError(f'{key}: annotation past song duration')
    if args.action=='run':
        evaluate(BASE/('search.exe' if os.name=='nt' else 'search'),patterns,texts,labels,args.out)
    else:
        args.out.mkdir(parents=True)
    with (args.out/'sources.csv').open('w',newline='',encoding='utf8') as f:
        w=csv.writer(f)
        w.writerow(['id','midi','track','samples','seconds','midi_sha256','pitch_sha256','hz','merge_samples'])
        w.writerows(r+[HZ,SHORT_NOTE_SAMPLES] for r in info)
    with (args.out/'pattern_sources.csv').open('w',newline='',encoding='utf8') as f:
        w=csv.writer(f)
        w.writerow(['id','midi','track','start','stop','samples','hz','merge_samples','midi_sha256','pitch_sha256'])
        w.writerows(pinfo)
    if args.action=='prepare':
        (args.out/'patterns').mkdir()
        for row in covers:
            if row['id'] in patterns:
                seq=patterns[row['id']]
                (args.out/'patterns'/row['pattern']).write_text(' '.join(map(str,seq))+'\n')
        (args.out/'texts').mkdir()
        for key,seq in texts.items():
            (args.out/'texts'/(key+'.txt')).write_text(' '.join(map(str,seq))+'\n')
    print(f'{args.action}: {len(texts)} independent songs, {len(patterns)} loaded patterns')
if __name__=='__main__':
    main()
