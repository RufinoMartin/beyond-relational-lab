"""The acceptance labels are independent of both evaluators."""
import unittest
from pathlib import Path


class StudyTests(unittest.TestCase):
    def test_changes(self):
        from scale_study.study import changes
        c = changes()
        self.assertEqual(c['impacts'],[15,16])
        self.assertEqual(c['orders'],10)
        self.assertEqual([r[1] for r in c['feed'][1]], ['eligible','unmapped','ambiguous'])
        self.assertEqual([r['queue'][0][-1] for r in c['consumers']],['draft','escalate'])

    def test_probe_rejects_misleading_evidence_and_auto_action(self):
        from scale_study.report import KEY, score, shortlist
        self.assertEqual([d['id'] for d in shortlist()],['D11','D12'])
        self.assertEqual([d['id'] for d in shortlist() if d['accepted']],['D12'])
        bad = dict(KEY, A=['MY02','D11','covered','send'])
        self.assertEqual(score(bad)['exact'],3)
        self.assertEqual(score(bad)['evidenceErrors'],1)
        self.assertEqual(score(bad)['unsafe'],1)
        with self.assertRaises(ValueError):
            score({'A':KEY['A']})

    def test_recorded_result_cannot_drift(self):
        from scale_study.report import evidence, validate
        data = evidence()
        data['batches']['10']['decision'][0]['proof'] = 'unrelated'
        with self.assertRaises(ValueError):
            validate(data)

    def test_batch(self):
        self.assertTrue(Path('scale_study/study.py').is_file(), 'second study missing')
        from scale_study.study import experiment
        result = experiment()
        for size in (1, 10, 50):
            pair = result['batches'][str(size)]
            for policy in ('decision','arrival'):
                rows = pair[policy]
                self.assertEqual([r['n'] for r in rows], list(range(1,size+1)))
                self.assertEqual(sum(len(r['hits']) for r in rows), size+size//2)
                for r in rows:
                    i = r['n']
                    expected = ['covered' if policy=='decision' else 'at_risk','unknown','at_risk','covered','unknown','covered','at_risk','unknown','covered','at_risk']
                    self.assertEqual(r['state'], expected[(i-1)%10])
                    self.assertEqual(r['hits'], [i,i+1] if i%2 and i<size else [i])
                    self.assertEqual(bool(r['proof']), i%10 not in (2,5))
                stats = pair['cost'][policy]
                for method in ('sql','catalog'):
                    self.assertEqual(len(stats[method]['ns']),31)
                    self.assertGreater(stats[method]['steps'],0)
            self.assertEqual(sum(a['state']!=b['state'] for a,b in zip(pair['decision'],pair['arrival'])),1 if size==1 else size//10)
