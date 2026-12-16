import sys, unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / 'src'))
from run import HZ, SHORT_NOTE_SAMPLES, rows, load_sequences, digest, read_intervals
from evaluate import METHODS


class Collection(unittest.TestCase):
    def test_frozen_30x100(self):
        root = BASE / 'inputs'
        audit = BASE / 'validation_30x100'
        covers = rows(root / 'covers.csv')
        backgrounds = rows(root / 'backgrounds.csv')
        songs = covers + backgrounds
        self.assertEqual((HZ, SHORT_NOTE_SAMPLES, len(METHODS)), (16, 2, 18))
        self.assertEqual((len(covers), len(backgrounds)), (30, 70))
        patterns, _, texts, _ = load_sequences(root, covers, songs)
        self.assertEqual((len(patterns), len(texts)), (30, 100))
        originals = rows(root / 'pattern_sources.csv')
        self.assertEqual([v['id'] for v in originals], list(patterns))
        checked = rows(audit / 'midi_audit.csv')
        self.assertEqual(len(checked), 130)
        for configs, seqs, reference, file in (
            (originals, patterns, checked[:30], 'pattern_sources.csv'),
            (songs, texts, checked[30:], 'sources.csv')
        ):
            sources = rows(root / 'provenance' / file)
            self.assertEqual(len(sources), len(configs))
            for config, src, ref in zip(configs, sources, reference):
                key = config['id']
                self.assertTrue(config['track'].isdecimal(), key)
                for field in config.keys() & src.keys():
                    self.assertEqual(config[field], src[field], key)
                for field in ref.keys() & src.keys():
                    self.assertEqual(ref[field], src[field], key)
                self.assertEqual((src['hz'], src['merge_samples']), ('16', '2'))
                self.assertEqual(src['pitch_sha256'], digest(bytes(seqs[key])), key)
                self.assertEqual(int(src['samples']), len(seqs[key]), key)
        annotations = rows(audit / 'annotations.csv')
        self.assertEqual([r['id'] for r in annotations], list(patterns))
        total = 0
        for row in annotations:
            key = row['id']
            path = root / 'intervals' / (key + '.txt')
            self.assertEqual(digest(path.read_bytes()), row['intervals_sha256'], key)
            labels = read_intervals(path)
            self.assertEqual(len(labels), int(row['targets']))
            self.assertTrue(all(0 <= a < b <= len(texts[key]) for a, b in labels), key)
            total += len(labels)
        self.assertEqual(total, 191)
