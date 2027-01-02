from unittest import TestCase
from scalability import stats,budget,chunk_functions,G,MIB

class Planning(TestCase):
    def setUp(self):
        self.m=dict(sample=[dict(chunks=10,chunk_bytes=50000,text_bytes=45000,paragraph_bytes=48000)],
            db=dict(docs=[1,8000,22000],vectors=[['m',1024,1,1,22000]],files={'nyayaai.db':70*MIB}))
        self.p=dict(profile=[dict(group=k,total=86000) for k in ['expansion pdf','expansion processed','expansion enriched','relationships embedded expansion only','statutory derived links']])
    def result(self,n=1000,b='expected',free=9*G):
        return budget(n,b,self.m,self.p,free)
    def test_percentiles(self):
        self.assertEqual(stats(range(1,101))['p95'],95)
    def test_baseline_chunker(self):
        f=chunk_functions()['_chunk_text']
        self.assertEqual(list(map(len,f('A'*6001))),[6000,501])
        self.assertEqual(len(f('A'*6000)),1)
    def test_vectors(self):
        e,_=self.result()
        self.assertEqual(e['bge_float32'],40960000)
        self.assertEqual(e['chunk_json'],220000000)
    def test_no_rebilling(self):
        self.assertEqual(self.result()[1]['additional_corpus'],0)
    def test_reserve(self):
        s=self.result(free=8*G)[1]
        self.assertEqual(s['extra_free_needed'],s['peak_increment'])
    def test_order(self):
        self.assertGreater(self.result(5000,'high')[1]['peak_increment'],self.result(5000)[1]['peak_increment'])
    def test_relationship_subset(self):
        e,s=self.result(2000)
        self.assertEqual(s['peak_increment'],e['b1_persistent']+e['temporary']+s['additional_corpus'])
