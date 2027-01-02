import unittest
from unittest.mock import patch
import test_b1
import b1_v2 as v
import json

class ReleaseTests(unittest.TestCase):
    def setUp(self):
        test_b1.B1Tests.setUp(self)
        self.enter_patch=patch.object(v,'DB',self.p)
        self.enter_patch.start()
        self.addCleanup(self.enter_patch.stop)
        self.mapping=[(0,self.text,[[1,0,5]])]
        v.ingest(self.db,self.row,self.text,self.mapping,'cfg')
        self.chunk=self.state()[1][0]
        self.large=[1.]+[0.]*1023
        self.small=self.large[:384]

    def state(self):
        return v.inspect_doc(self.db,'fixture','cfg')

    def test_invalid(self):
        for n in (384,1024):
            for x in (float('nan'),float('inf'),0,.9,True,'1',10**600):
                with self.subTest(n=n,x=x),self.assertRaises(ValueError):
                    v.vector([x]+[0]*(n-1),n)
            with self.assertRaises(ValueError):v.vector([1]*2,n)
            with self.assertRaises(ValueError):v.vector([.5]*n,n)

    def test_resume(self):
        timing=v.commit_chunk(self.db,self.chunk,self.large)
        self.assertGreaterEqual(timing['transaction_s'],0)
        self.assertFalse(v.complete(*self.state()))
        old=self.state()[0]['multilingual_embedding']
        with self.assertRaises(ValueError):v.commit_chunk(self.db,self.chunk,self.large)
        v.commit_mini(self.db,'fixture','cfg',self.small)
        with self.assertRaises(ValueError):v.commit_mini(self.db,'fixture','cfg',self.small)
        self.assertTrue(v.complete(*self.state()))
        self.assertEqual(self.state()[0]['multilingual_embedding'],old)

    def test_interrupt(self):
        v.commit_chunk(self.db,self.chunk,self.large)
        with patch.object(v,'inspect_doc',side_effect=KeyboardInterrupt),self.assertRaises(KeyboardInterrupt):
            v.commit_mini(self.db,'fixture','cfg',self.small)
        doc,pending=self.state()
        self.assertIsNone(doc['embedding'])
        self.assertFalse(pending)
        v.commit_mini(self.db,'fixture','cfg',self.small)
        self.assertTrue(v.complete(*self.state()))

    def test_partial(self):
        with self.assertRaises(ValueError):v.commit_mini(self.db,'fixture','cfg',self.small)
        self.assertEqual(len(self.state()[1]),1)
        self.assertIsNone(self.state()[0]['embedding'])

    def test_drift(self):
        with self.assertRaises(ValueError):v.inspect_doc(self.db,'fixture','other')
        with self.assertRaises(ValueError):v.ingest(self.db,dict(self.row,source_url='changed'),self.text,self.mapping,'cfg')

    def test_events(self):
        root=self.p.parent
        (root/'logs').mkdir()
        with patch.object(v,'BASE',root):
            for _ in range(2):
                v.begin('trial','auth','cfg')
                v.event('start')
                v.event('finish')
        a,b,c,d=map(json.loads,(root/'logs/events-v2.jsonl').read_text().splitlines())
        self.assertEqual(a['run_id'],b['run_id'])
        self.assertNotEqual(a['run_id'],c['run_id'])
        for key in ['elapsed_s','wall_s','cpu_s']:self.assertGreaterEqual(d[key],c[key])

    def test_guards(self):
        with self.assertRaises(ValueError):v.validate_path(v.ROOT/'backend_fastapi/nyayaai.db')
        for key,value in [('ram',6*v.G-1),('disk',8*v.G+128*v.M-1),('temporary',128*v.M)]:
            m=dict(ram=6*v.G,disk=9*v.G,db=0,temporary=0)
            m[key]=value
            with self.assertRaises(ValueError):v.guard(measurement=m)
        with self.assertRaises(ValueError):v.run(self.p,'trial',1,10,stop_ram=1)

    def test_legacy(self):
        self.assertEqual(v.fingerprint({'a':1}),test_b1.b.fingerprint({'a':1}))
        test_b1.b.commit_chunk(self.db,self.chunk,self.large)
        self.assertFalse(self.state()[1])
