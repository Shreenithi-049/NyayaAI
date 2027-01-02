"""Offline Pass 2 fixtures. No network or corpus payloads."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import incremental as inc
from consolidate import distinct, resolve


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.state=dict(events=[{},{}],charged=800,records={'a':dict(status=inc.ADMIT),'b':dict(status='QUARANTINED')})

    def test_target(self):
        self.assertEqual(sum(inc.TARGETS.values()),760)
        self.assertEqual(inc.capacity(1,0,0,self.state),0)
        self.assertEqual(inc.capacity(2,0,0,self.state),1)
        self.assertEqual(inc.capacity(20,0,0,self.state),2)

    def test_attempts(self):
        self.assertEqual(inc.capacity(200,1097,0,self.state),1)
        self.assertEqual(inc.capacity(200,1098,0,self.state),0)

    def test_transfer(self):
        limit=inc.BUDGET-800-20*inc.MIB
        self.assertEqual(inc.capacity(200,0,limit,self.state),1)
        self.assertEqual(inc.capacity(200,0,limit+1,self.state),0)

    def test_reserve(self):
        with patch('common.shutil.disk_usage',return_value=SimpleNamespace(free=8*1024**3)):
            with self.assertRaisesRegex(ValueError,'reserve'):inc.guard()

    def test_ceiling(self):
        with patch.object(inc,'check_space'),patch.object(inc,'size',return_value=inc.LIMIT-inc.BUFFER):
            with self.assertRaisesRegex(ValueError,'ceiling'):inc.guard(1)

    def test_isolation(self):
        self.assertEqual(len(set(map(inc.folder,inc.TARGETS))),4)
        with self.assertRaises(ValueError):inc.put(inc.H,{})

    def test_resume_sealed(self):
        with patch.object(inc,'verify'),patch.object(inc,'folder') as f,patch.object(inc,'sealed',return_value={'batch':2}),patch.object(inc,'acquire_batch') as run:
            (f.return_value/'seal.sha256').exists.return_value=True
            inc.execute(2,True)
            run.assert_not_called()

    def test_previous_gate(self):
        with patch.object(inc,'folder'),patch.object(inc,'load',return_value=dict(batch=2,gate='FAIL',admitted=200)):
            with self.assertRaisesRegex(ValueError,'gate'):inc.sealed(2)

    def test_manifest_integrity(self):
        h=dict(batch=2,gate='PASS',admitted=200,hashes={'raw/a.pdf':'old'})
        with patch.object(inc,'folder'),patch.object(inc,'load',return_value=h),patch.object(inc,'file_hash',return_value='new'):
            with self.assertRaisesRegex(ValueError,'a.pdf'):inc.sealed(2)

    def test_threshold(self):
        self.assertTrue(inc.gate(190,200,190,190))
        self.assertFalse(inc.gate(180,200,189,180))
        self.assertFalse(inc.gate(201,201,201,200))

    def test_cross_batch_duplicate(self):
        with patch.object(inc,'guard'),patch.object(inc,'selection',return_value={'items':{i:{} for i in range(200)}}):
            with self.assertRaisesRegex(ValueError,'identities'):inc.dry(2,dict(docs={},blocked={1}),None,False)

    def test_docket(self):
        m=dict(cnr='ABCD12345678',decision_date='2022-01-01')
        self.assertFalse(inc.keys(m)&inc.keys(dict(m,decision_date='2022-01-02')))
        self.assertTrue(inc.keys(m)&inc.keys(m))

    def test_unique(self):
        for field in ['document_id','source_id','pdf_sha256','text_sha256','source_url']:
            a={f:'a' for f in ['document_id','source_id','pdf_sha256','text_sha256','source_url']}
            b={f:'b' for f in a}
            b[field]='a'
            with self.assertRaisesRegex(ValueError,field):distinct([a,b])

    def test_lock(self):
        self.assertEqual(inc.rules.VERSION,'2.7.11')
        inc.first.verify_lock('9cccd6197320dc19f5c6f87360482af9dd245075a7b6e92c451daaaaa68b9853')

    def test_registry(self):
        rows,c=resolve({'a':{'A'},'b':{'A','B'},'c':{'B'}},[('A',k,k) for k in 'abcd'],{'A':1,'B':2})
        self.assertEqual([r['status'] for r in rows],['self','ambiguous','exact','unresolved'])
        self.assertEqual(c['cross'],1)
