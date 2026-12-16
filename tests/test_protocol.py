import csv, os, sys, tempfile, unittest
from unittest.mock import patch
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from evaluate import classify,metrics,read_intervals,evaluate
from encode import preprocess,encode_melody
from run import load_sequences,read_sequence,rows
from evaluate import search

class Protocol(unittest.TestCase):
    def test_saved_sequences(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'pitch.txt'
            path.write_text('60 60 65 0 60\n')
            self.assertEqual(read_sequence(path),[60,60,65,0,60])
            for bad in ('','0 0','60 -1','128','60.5','60_0'):
                path.write_text(bad)
                with self.assertRaises(ValueError):
                    read_sequence(path)
            with self.assertRaises(FileNotFoundError):
                read_sequence(Path(d)/'missing.txt')

    def test_traditional_on_stored_covers(self):
        # Compare all starts, including ties, against direct order ranks.
        root=ROOT/'inputs'
        covers=rows(root/'covers.csv')
        binary=ROOT/('search.exe' if os.name=='nt' else 'search')
        patterns,_,texts,_=load_sequences(root,covers,covers)
        def ranks(seq):
            order={x:i for i,x in enumerate(sorted(set(seq)))}
            return [order[x] for x in seq]
        for key,p in patterns.items():
            with self.subTest(song=key):
                t=texts[key]
                m=len(p)
                target=ranks(p)
                expected=[(i,i+m-1) for i in range(len(t)-m+1)
                          if ranks(t[i:i+m])==target]
                actual=next(h for _,method,h,_ in search(binary,p,{key:t})
                            if method=='Traditional_OPPM')
                self.assertEqual(sorted(actual),expected)

    def test_single_instrument(self):
        with self.assertRaisesRegex(ValueError,'exactly one'):
            encode_melody(None,'2+3')

    def test_duplicate(self):
        r,m,c=classify([(10,20),(11,19)],[(10,20)])
        self.assertEqual([x[-1] for x in r],['hit','duplicate'])
        self.assertEqual(metrics(c)[:4],[2,1,1,0])

    def test_partial(self):
        r,m,c=classify([(9,15),(12,21),(35,37)],[(10,20)])
        self.assertEqual(metrics(c)[:4],[3,0,3,1])
        self.assertEqual(m,[1])

    def test_overlapping_targets(self):
        targets=[(36*16,42*16),(41*16,45*16)]
        hits=[(578,664),(656,704),(560,656),(576,720),(608,688)]
        records,missing,c=classify(hits,targets)
        by_hit={(r[0],r[1]):(r[4],r[5]) for r in records}
        self.assertEqual([by_hit[h] for h in hits],
                         [(1,'TP'),(2,'TP'),(None,'FP'),(None,'FP'),(None,'FP')])
        self.assertEqual(metrics(c)[:4],[5,2,3,0])
        self.assertEqual(missing,[])

    def test_two_containments(self):
        r,m,c=classify([(18,19)],[(10,20),(15,25)])
        self.assertEqual(r[0][-1],'hit')
        self.assertEqual(metrics(c)[:4],[1,1,0,1])
        self.assertEqual(m,[2])

    def test_reserve_longer_target(self):
        for targets in ([(10,30),(15,20)],[(15,20),(10,30)]):
            r,m,c=classify([(19,25),(16,18)],targets)
            self.assertEqual(metrics(c)[:4],[2,2,0,0])
            self.assertEqual(m,[])

    def test_shared_hit_after_credit(self):
        r,m,c=classify([(12,16),(16,18),(17,19)],[(10,20),(15,25)])
        self.assertEqual([x[-1] for x in r],['hit','hit','duplicate'])
        self.assertEqual(metrics(c)[:4],[3,2,1,0])

    def test_overlap_duplicate(self):
        r,m,c=classify([(16,24),(18,23)],[(10,20),(15,25)])
        self.assertEqual([x[-1] for x in r],['hit','duplicate'])
        self.assertEqual(m,[1])

    def test_negative(self):
        self.assertEqual(metrics(classify([(1,2)],[])[2])[:4],[1,0,1,0])

    def test_intervals(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'gt.txt'
            f.write_text('[10, 20]\n23.0625,25.0\n')
            t=read_intervals(f)
            self.assertEqual(t,[(160,320),(369,400)])
            self.assertEqual(metrics(classify([(176,304),(369,400)],t)[2])[:7],
                             [2,2,0,0,100,100,100])
            f.write_text('12\n')
            with self.assertRaises(ValueError): read_intervals(f)

    def test_merging(self):
        for n in (1,2,3,4):
            seq=[60]*6+[61]*n+[62]*5
            self.assertEqual(preprocess(seq),[60]*(6+n)+[62]*5 if n<=2 else seq)
        self.assertEqual(preprocess([60]*6+[0]*13+[63]*4),[60]*6+[0]*13+[63]*4)

    def test_query_uses_full_song_context(self):
        seq=[60]*5+[61]*2+[62]*4
        with patch('encode.pitch',return_value=seq) as mock_pitch:
            full=encode_melody('song',3)
            query=encode_melody('song',3,5,9)
            mock_pitch.assert_called_with('song',3,16)
            self.assertEqual(query,full[5:9])
            self.assertEqual(query,[60,60,62,62])
            with self.assertRaises(ValueError):
                encode_melody('song',3,0,12)

    def test_full_matrix(self):
        p=[2,7,6,5,8]
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'results'
            evaluate(ROOT/('search.exe' if os.name=='nt' else 'search'),
                     {'q':p},{'q':p,'other':[4,9,8,7,10]},{'q':[(0,4)]},out)
            def rows(name):
                with (out/name).open() as f: return list(csv.DictReader(f))
            self.assertEqual(len(rows('pairs.csv')),36)
            rows_all=rows('overall.csv')
            self.assertEqual(len(rows_all),18)
            self.assertEqual({r['method'] for r in rows_all if '0.25' in r['method']},
                             {f'VSOPPM[0.25,{hi}]' for hi in (1,2,3,5)})
            for r in rows_all:
                self.assertEqual([r[k] for k in ('TP','FP','FN')],['1','1','0'])
                self.assertAlmostEqual(float(r['F1_pct']),200/3,places=5)

if __name__=='__main__':
    unittest.main()
