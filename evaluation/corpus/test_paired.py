"""Synthetic records only. Never access protected split material."""
from copy import deepcopy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import paired as p


def example(category='blind_inventory'):
    task=dict(task_id='T',category=category,document_id='D',page='1',start='0',end='3')
    m=dict(id='X',type='citation',normalized='z',role='unresolved',
           evidence=dict(page=1,start=0,end=3,surface='a₹b'))
    exports={}
    for v in p.VERSIONS:
        rec=dict(version=v,document_id='D',mentions=[m],
                 domains=dict(primary='a',secondary=['b'],labels=[]))
        pred=p.project(rec,task,'a₹b')
        exports[v]=dict(version=v,inputs={'D':'hash'},registry='same',split='synthetic',tasks={'T':pred})
    row=dict(task,expected_value='complete',evidence='fixture',reviewer='synthetic',
             review_date='2000-01-01',uncertainty='',spans=[])
    return task,exports,dict(split='synthetic',rows={'T':row})


class PairTests(unittest.TestCase):
    def test_schemas(self):
        t,x,_=example()
        p.align(x,{'T':t})
        self.assertEqual(x[p.VERSIONS[0]]['tasks'],x[p.VERSIONS[1]]['tasks'])

    def test_identity(self):
        for field,value in [('task_id','other'),('document_id','other'),('page',2),('end',4)]:
            t,x,_=example()
            x[p.VERSIONS[1]]['tasks']['T'][field]=value
            with self.assertRaises(ValueError):
                p.align(x,{'T':t})

    def test_span(self):
        t,_,_=example()
        rec=dict(document_id='D',version=p.VERSIONS[0],mentions=[
            dict(id='m',evidence=dict(page=1,start=0,end=1,surface='b'))])
        with self.assertRaises(ValueError):
            p.project(rec,t,'a₹b')

    def test_checksum(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'fixture.json'
            f.write_text('{}')
            with self.assertRaises(ValueError):
                p.load(f,'wrong')
            with patch.object(p,'LOCK',f),patch.object(p,'configuration',return_value={'changed':True}):
                with self.assertRaises(ValueError):
                    p.verify_lock(p.sha(f))

    def test_missing_permission(self):
        for a in (None,{},dict(authorization='no')):
            with self.assertRaises(ValueError):
                p.approval(a,'lock','reference')
        with self.assertRaises(ValueError):
            p.complete(dict(split='synthetic',rows={}))
        with self.assertRaises(ValueError):
            p.identity(dict(reviewer='pending',qualification='pending'))

    def test_registry(self):
        t,x,_=example()
        x[p.VERSIONS[0]]['registry']='different'
        with self.assertRaises(ValueError):
            p.align(x,{'T':t})

    def test_uncertain(self):
        _,x,g=example()
        g['rows']['T']['uncertainty']='check'
        m=p.metrics(g,x[p.VERSIONS[0]]['tasks'],{},set())
        self.assertEqual(m['status']['uncertain'],1)
        self.assertIsNone(m['exact']['f1'])
        self.assertIsNone(m['statute_extraction']['recall'])

    def test_undefined(self):
        self.assertIsNone(p.compare(None,0)['absolute_difference'])
        self.assertIsNone(p.compare({},dict(x=2))['x']['original'])
        self.assertEqual(p.compare(4,1)['absolute_difference'],3)

    def test_no_targeted_recall(self):
        _,x,g=example('mention')
        m=p.metrics(g,x[p.VERSIONS[0]]['tasks'],{},set())
        self.assertIsNone(m['targeted']['mention']['recall'])
        self.assertIsNone(m['exact']['recall'])

    def test_adjudication_binding(self):
        r=dict(task_id='T',version=p.VERSIONS[0],export_sha256='fixture',reviewer='synthetic',
               qualification='test fixture',review_date='2000-01-01',outcome='incorrect',
               evidence_mapping='correct',rationale='test')
        self.assertIn('T',p.adjudicate([r],p.VERSIONS[0],['T'],'fixture'))
        for version,h in [(p.VERSIONS[1],'fixture'),(p.VERSIONS[0],'other')]:
            with self.assertRaises(ValueError):
                p.adjudicate([r],version,['T'],h)

    def test_reproducible(self):
        _,x,g=example()
        scores=[p.metrics(deepcopy(g),r['tasks'],{},set()) for r in x.values()]
        self.assertEqual(scores[0],scores[1])
        self.assertEqual(p.compare(*scores)['citation_extraction']['fp']['absolute_difference'],0)

    def test_primary_and_set(self):
        _,x,g=example('domain')
        g['rows']['T']['expected_value']='a|b'
        pred=x[p.VERSIONS[0]]['tasks']
        pred['T']['value']=['b','a']
        m=p.metrics(g,pred,{},set('ab'))
        self.assertEqual(m['primary_domain']['accuracy'],0)
        self.assertEqual(m['complete_set']['accuracy'],1)
