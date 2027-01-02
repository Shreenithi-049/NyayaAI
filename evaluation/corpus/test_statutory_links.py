import unittest
from unittest.mock import patch
import statutory_links as a

class Derived(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=a.registry()
        cls.lookup=a.lexicon(cls.r)
    def test_publishers(self):
        self.assertEqual(len({x['act']['publisher'] for x in self.r.values()}),2)
    def test_duplicate(self):
        with self.assertRaises(ValueError):a.unique([{'id':'a'}]*2,'id')
    def test_edition(self):
        a.unique([v['edition'] for v in self.r.values()],'id')
        with self.assertRaises(ValueError):a.validate(dict(level=1,act='a',edition='bad',unit=None,temporal='unknown'),{'a':self.r['ipc']})
    def test_conflicting_definition(self):
        self.assertEqual(a.identity('IPC',self.lookup,{'ipc':[('bns',1,0,5)]})[1],'ambiguous')
    def test_generic(self):
        self.assertIsNone(a.identity('section 4',self.lookup,{})[0])
        self.assertIsNone(a.locate('section 4(a)',{'4':'u'}))
    def test_no_temporal(self):
        with self.assertRaises(ValueError):a.validate(dict(level=4,act='a',unit='p',temporal='applicable'),{})
    def test_pairs(self):
        for k,v in a.s.PREVIOUS.items():
            self.assertNotEqual(self.r[k]['act']['id'],self.r[v]['act']['id'])
    def test_levels(self):
        self.assertEqual([a.level(None,None),a.level('a',None),a.level('a','p')],[0,1,2])
        with self.assertRaises(ValueError):a.level(None,'p')
    def test_alignment(self):
        with self.assertRaises(ValueError):a.measure(a.Counter(),dict(kind='provision',level=0,basis='unresolved',
            original_resolved=True,act=None,original_target='m',reference=None))
    def test_span(self):
        e=dict(page=1,start=1,end=2,surface='x')
        m=dict(evidence=e)
        self.assertEqual(a.span(m,['\u0915x']),(1,1,2))
        with self.assertRaises(ValueError):a.span(m,['x'])
    def test_space(self):
        with patch.object(a,'usage',return_value=300*a.MIB):
            with self.assertRaises(ValueError):a.guard(0)
    def test_queue(self):
        q=a.queue(a.csvrows(a.PLAN))
        self.assertEqual(len(q),25)
        self.assertTrue(all(not x['verified_document'] for x in q))
    def test_sealed(self):
        self.assertEqual(a.file_hash(a.HAND),a.PILOT)
        with self.assertRaises(ValueError):a.put(a.HAND,{})
    def test_number(self):
        self.assertEqual(a.identity('Act No. 2 of 1974',self.lookup,{})[0],'crpc')
    def test_local(self):
        defs=a.definitions(['Indian Penal Code, 1860 (XX)'],self.r)
        self.assertEqual(a.identity('XX',self.lookup,defs)[0],'ipc')
        self.assertIsNone(a.identity('XX',self.lookup,{})[0])
