"""Offline checks for expansion boundaries."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace

import expand_01 as e


class Expansion(unittest.TestCase):
    def test_path(self):
        self.assertEqual(e.WORK.parent,e.DATA/'expansion')
        with self.assertRaises(ValueError):
            e.save(e.DATA/'manifests/forbidden.json',{})

    def test_identity(self):
        k,src,url=e.location(2025,'2025_1_1_2')
        self.assertEqual(k,'sc-'+e.digest('S01/'+src))
        self.assertTrue(url.endswith('2025_1_1_2_EN.pdf'))
        self.assertIn(('title','alpha','2025-01-01'),e.keys(dict(title='Alpha',decision_date='2025-01-01')))
        with self.assertRaises(ValueError):
            e.location(2025,'../bad')

    def test_limits(self):
        state=dict(charged=0,attempts=[],records={})
        self.assertEqual(e.slots(state),2)
        state['charged']=240*e.MIB
        self.assertEqual(e.slots(state),0)
        state.update(charged=0,attempts=[{}]*150)
        self.assertEqual(e.slots(state),0)
        state.update(attempts=[],records={k:dict(status=e.ADMIT) for k in range(99)})
        self.assertEqual(e.slots(state),1)
        state['records'][99]=dict(status=e.ADMIT)
        self.assertEqual(e.slots(state),0)

    def test_partial(self):
        with self.assertRaises(ValueError):
            e.validate_budget(dict(attempts=[dict(received=25,charged=10)],charged=10,records={}))

    def test_reserve(self):
        with patch('shutil.disk_usage',return_value=SimpleNamespace(free=8*2**30)):
            with self.assertRaises(ValueError):
                e.guard()

    def test_workspace_resume_integrity(self):
        if not e.LEDGER.exists():
            self.skipTest('no local batch')
        selected=e.selected()
        ledger=e.read(e.LEDGER)
        e.validate_budget(ledger)
        pilot=e.verify()
        self.assertFalse(set(selected)&{x['document_id'] for x in pilot['documents']})
        for k,r in ledger['records'].items():
            self.assertIn(k,selected)
            if r['status']==e.ADMIT:
                doc=e.load(e.WORK/'processed'/(k+'.json'),r['processed_sha256'])
                self.assertEqual(doc['document_id'],k)
                self.assertEqual(doc['metrics']['mapped'],len(doc['paragraphs']))
                self.assertEqual(doc['source_pdf_sha256'],r['pdf_sha256'])
                self.assertFalse(doc['retrieval_eligible'])

    def test_closed_batch_no_network(self):
        state=dict(charged=0,attempts=[],records={k:dict(status=e.ADMIT) for k in range(100)})
        self.assertEqual(e.slots(state),0)
        self.assertTrue(e.RISK.search('Name withheld'))
        self.assertEqual(len(e.GROUP),33)
