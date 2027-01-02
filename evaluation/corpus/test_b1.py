import unittest,tempfile,os,json,sqlite3
from unittest.mock import patch
from pathlib import Path
import b1 as b
from b1_retrieval import route

class Fake:
    model_name=b.MODEL
    expected_dim=1024
    def embed(self,t):return [1.0]+[0.0]*1023
    def embed_batch(self,ts):
        import numpy
        return numpy.array([self.embed(x) for x in ts])

class B1Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p=Path(tmp.name).resolve()/'fixture.sqlite'
        token=patch.object(b,'DB',self.p)
        token.start()
        self.addCleanup(token.stop)
        b.initialize(self.p)
        self.db=b.connect(self.p,'rw')
        self.addCleanup(self.db.close)
        self.row=dict(document_id='fixture',batch='1',partition='expansion',decision=b.YES,duplicate='no_match',
             status='TECHNICALLY_ADMITTED_PROVISIONAL',sensitivity='',technical_review='',conflicts='',research='conditional',
             provider_key='open_supreme_'+'a'*64+'.pdf',title='Alpha versus Beta',citation='',
             court='Example',year='2024',pdf_sha256='x',
             source_url='https://indian-supreme-court-judgments.s3.ap-south-1.amazonaws.com/data/pdf/year=2024/fixture.pdf')
        self.text='alpha versus beta synthetic sample'
    def add(self):
        return b.ingest(self.db,self.row,self.text,[(0,self.text,[[1,0,5]])],'cfg')
    def test_production(self):
        with self.assertRaises(ValueError):b.connect(b.ROOT/'backend_fastapi/nyayaai.db')
    def test_backup(self):
        for p in ['B0/data.sqlite','PhaseI/data.sqlite','evaluation/snapshots/phase1_baseline.db']:
            with self.assertRaises(ValueError):b.validate_path(b.ROOT/p)
    def test_protected(self):
        self.assertFalse(b.allowed(dict(self.row,partition='heldout')))
        self.assertFalse(b.allowed(dict(self.row,batch='0')))
    def test_eligibility(self):
        for k,v in [('sensitivity','review'),('research','unknown'),('decision','EXCLUDED_QUARANTINE')]:
            self.assertFalse(b.allowed(dict(self.row,**{k:v})))
    def test_resume(self):
        self.assertTrue(self.add())
        self.assertFalse(self.add())
        self.assertEqual(len(b.inspect_doc(self.db,'fixture','cfg')[1]),1)
    def test_duplicate(self):
        self.add()
        self.row['document_id']='other'
        with self.assertRaises(sqlite3.IntegrityError):self.add()
    def test_rollback(self):
        with self.assertRaises(ValueError):b.ingest(self.db,self.row,self.text,[(0,'wrong',[])],'cfg')
        self.assertTrue(self.add())
    def test_dry(self):
        selection=[dict(document_id='fixture')]
        import csv
        inv=self.p.with_suffix('.csv')
        with inv.open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=self.row);w.writeheader();w.writerow(self.row)
        with patch.object(b,'INV',inv),patch.object(b,'read',side_effect=lambda p:selection if p==b.PILOT else {'schema':b.schema(self.db)}),patch.object(b,'verify_inputs',return_value={}),patch.object(b,'load_encoder',side_effect=AssertionError):
            b.run(self.p,'trial',1,10,pin='test')
        self.assertEqual(self.db.execute('select count(*) from legal_documents').fetchone()[0],0)
    def test_alignment(self):
        self.add()
        with self.assertRaises(ValueError):b.inspect_doc(self.db,'fixture','drift')
        self.db.execute("update multilingual_index set content_hash='wrong'")
        with self.assertRaises(ValueError):b.inspect_doc(self.db,'fixture','cfg')
    def test_finite(self):
        for v in ([float('inf')],[float('nan')],[0],[1,1]):
            with self.assertRaises(ValueError):b.vector(v,1)
    def test_resources(self):
        for k in ['ram','disk']:
            x=dict(ram=8*b.G,disk=10*b.G,db=0,temporary=0);x[k]=0
            with self.assertRaises(ValueError):b.guard(6,x)
    def test_limits(self):
        for args in [('trial',2,10,1),('trial',1,11,1),('pilot',6,1,1),('pilot',1,51,1),('pilot',1,1,5)]:
            with self.assertRaises(ValueError):b.limits(*args)
    def test_authorization(self):
        with self.assertRaises(ValueError):b.run(self.p,'trial',1,10,execute=True)
    def test_offline(self):
        with patch.dict(os.environ):
            b.offline()
            self.assertEqual(os.environ['HF_HUB_OFFLINE'],'1')
            self.assertEqual(os.environ['TRANSFORMERS_OFFLINE'],'1')
    def test_fingerprint(self):
        self.assertNotEqual(b.fingerprint({'model':1}),b.fingerprint({'model':2}))
    def test_chunk(self):
        self.add()
        r=b.inspect_doc(self.db,'fixture','cfg')[1][0]
        self.assertEqual(r['stable_chunk'],b.chunk_key('fixture',0,self.text))
        b.commit_chunk(self.db,r,Fake().embed(''))
        self.assertFalse(b.inspect_doc(self.db,'fixture','cfg')[1])
        with self.assertRaises(ValueError):b.commit_chunk(self.db,r,Fake().embed(''))
    def test_incomplete(self):
        self.assertEqual(route(self.p,'alpha',None,None,'cfg')['status'],'empty')
        self.add()
        self.assertEqual(route(self.p,'alpha',None,None,'cfg')['status'],'incomplete_index')
    def test_retrieval(self):
        self.add()
        r=b.inspect_doc(self.db,'fixture','cfg')[1][0]
        self.db.execute('update legal_documents set embedding=?',(json.dumps([1.]+[0.]*383),))
        b.commit_chunk(self.db,r,Fake().embed(''))
        from types import SimpleNamespace
        result=route(self.p,'Alpha versus Beta',Fake(),SimpleNamespace(embed=lambda x:[1.]+[0.]*383),'cfg')
        hit=result['results'][0]
        self.assertEqual(hit['source_identity'],'fixture')
        self.assertEqual(hit['provenance']['pdf_sha256'],'x')
        self.assertEqual(hit['spans'],[[1,0,5]])
