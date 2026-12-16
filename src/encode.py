from itertools import groupby
from math import ceil

HZ = 16
SHORT_NOTE_SAMPLES = HZ // 8  # inclusive, 0.125 s
KEYWORDS = ('vox','vocal','melody','singer','lead','main')
PROGRAMS = {53,54,55,*range(80,88)}

def select_track(mid):
    tracks = [(i,t) for i,t in enumerate(mid.instruments) if t.notes and not t.is_drum]
    for test in (lambda t:any(k in t.name.lower() for k in KEYWORDS),
                 lambda t:t.program in PROGRAMS):
        for i,t in tracks:
            if test(t):
                return i
    raise ValueError('No eligible melody track. Choose another background song.')

def pitch(mid, idx, rate=HZ):
    import numpy as np
    n=ceil(mid.get_end_time()*rate)
    merged=np.zeros((128,n))
    for i in map(int,str(idx).split('+')):
        if not 0 <= i < len(mid.instruments) or mid.instruments[i].is_drum:
            raise ValueError('Invalid melody track')
        roll=mid.instruments[i].get_piano_roll(fs=rate)
        m=min(n,roll.shape[1])
        np.maximum(merged[:,:m],roll[:,:m],out=merged[:,:m])
    return merged.argmax(axis=0).tolist()

def runs(seq):
    for value,group in groupby(seq):
        yield value, sum(1 for _ in group)

def fill_gaps(seq, limit=12):
    out=[]
    for value,n in runs(seq):
        if not value and n<=limit and out:
            value=out[-1]
        out.extend([value]*n)
    return out

def preprocess(seq):
    # Preserve legacy short-rest filling. A rest is not a preceding note.
    out=[]
    for value,n in runs(fill_gaps(seq)):
        if value and n<=SHORT_NOTE_SAMPLES and out and out[-1]:
            value=out[-1]
        out.extend([value]*n)
    return out

def encode_melody(mid, track, start=0, stop=None):
    """Use the same full-song context on both sides, then slice [start,stop)."""
    if not str(track).isdecimal():
        raise ValueError('Select exactly one instrument index per song')
    seq=preprocess(pitch(mid,track,HZ))
    if stop is None:
        stop=len(seq)
    if not 0<=start<stop<=len(seq):
        raise ValueError(f'Invalid sample range [{start},{stop}) for {len(seq)} samples')
    return seq[start:stop]

