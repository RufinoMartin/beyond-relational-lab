"""Exercise the reader against a fresh pair, never a developer's review folder."""
import json
import re
import tempfile
import unittest
from pathlib import Path

import _helpers as H


class ReaderTest(unittest.TestCase):
    def test_build_portable_edition(self):
        self.assertTrue((H.ROOT / 'web/build.py').is_file(), 'reader build entry point missing')
        from web.build import build
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / 'index.html'
            build(page)
            html = page.read_text(encoding='utf8')
        self.assertNotIn('%%', html)
        self.assertNotIn(str(H.ROOT), html)
        self.assertNotIn('.local/', html)
        self.assertNotRegex(html, r'<script[^>]+src=|<link[^>]+stylesheet')
        payload = re.search(r'id="evidence">(.*?)</script>', html, re.S)
        self.assertIsNotNone(payload)
        data = json.loads(payload[1])
        self.assertEqual(set(data), {'T01','T02','T03','T04','T05','T07','T20','T21','T22'})
        self.assertEqual(re.findall(r'data-mode="(\w+)"', html)[:4], ['data','explore','guided','scale'])
        scale = json.loads(re.search(r'id="scaleEvidence">(.*?)</script>',html,re.S)[1])
        self.assertEqual(len(scale['batches']['50']['arrival']),50)
        self.assertEqual(set(scale['probe']),{'sql','catalog'})
        self.assertIn('id="scaleView"',html)
        self.assertIn('id="dataView"', html)
        for key in ['T03', 'T04', 'T05']:
            comparison = data[key]['relational']
            self.assertEqual(comparison['query_id'], key + ':approval_candidates')
            self.assertTrue(comparison['executed'])
            matched = [dict(zip(comparison['columns'], r)) for r in comparison['rows'] if r[0] == 'M']
            self.assertEqual(len(matched), 1)
            self.assertEqual(matched[0]['approval_id'], 'Q-077')
            self.assertEqual(json.loads(matched[0]['document_ids_json']), [] if key == 'T05' else ['D-077'])
            for field, rule in [('proof_outcome','R-PROOF'),('dates_outcome','R-DATES')]:
                test = next(t for t in data[key]['routes']['M']['tests'] if t['rule_id'] == rule)
                self.assertEqual(matched[0][field], test['outcome'])
        for row in H.read_cases():
            if row['id'] not in data:
                continue
            case = data[row['id']]
            self.assertEqual(case['rule']['outcome'], row['coverage'])
            self.assertEqual(case['counts']['distinct_exposed_orders'], int(row['distinct_exposed_orders']))
            self.assertEqual(len(case['queries']), 7)
            self.assertTrue(all(q['executed'] and q['sql'] for q in case['queries'].values()))
            for path in case['paths']:
                for eid in path['edges']:
                    self.assertIn(case['edges'][eid]['source_record_id'], case['rows'])
