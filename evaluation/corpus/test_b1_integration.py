import json
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from contextlib import closing
import b1_batch as b
import b1_v2 as v
from b1_research import Research,FIELDS


class BatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source={r['document_id']:r for r in b.rows(v.INV)}
        cls.items=b.inventory(cls.source)
        cls.x=next(x for x in cls.items if x['state']=='pending')

    def test_counts(self):
        self.assertEqual(len(self.items),860)
        for state,n,c in [('complete',5,47),('pending',547,4863),('quarantine',1,19),('excluded',307,0)]:
            group=[x for x in self.items if x['state']==state]
            self.assertEqual((len(group),sum(x['chunks'] for x in group)),(n,c))
            self.assertTrue(all(len(x['chunk_ids'].split())==x['chunks'] for x in group))

    def test_plans(self):
        for n,c in [(25,221),(50,506),(100,1011)]:
            a=b.parser().parse_args(['plan','--docs',str(n)])
            p=b.plan(self.items,a)
            self.assertEqual(p,b.plan(self.items,a))
            self.assertEqual((len(p['documents']),p['chunks']),(n,c))
            self.assertEqual(len(set(p['documents'])),n)
        for opt in ('seconds','chunks','growth-mib'):
            p=b.plan(self.items,b.parser().parse_args(['plan','--'+opt,'1']))
            self.assertLessEqual(p[{'seconds':'seconds','chunks':'chunks','growth-mib':'bytes'}[opt]],v.M if opt=='growth-mib' else 1)

    def test_guard(self):
        for args in [['plan','--ram','5'],['plan','--floor','1'],['plan','--docs','0']]:
            with self.assertRaises(ValueError):
                b.main(args)
        for mode in ('execute','resume'):
            a=b.parser().parse_args([mode,'--authorization','wrong'])
            with self.assertRaises(ValueError):
                b.execute(a,self.items,self.source,b.plan(self.items,a))

    def test_isolation(self):
        with self.assertRaises(ValueError),b.shard('../../backend_fastapi/nyayaai.db'):
            pass
        with b.shard(self.x['document_id']):
            with self.assertRaises(ValueError):
                v.validate_path(b.PILOT)
        self.assertEqual(v.digest(v.DB),v.read(v.RELEASE)['database_sha256'])

    def test_recovery(self):
        x=dict(self.x)
        k=x['document_id']
        class Synthetic:
            def encode(self,data,**kw):
                import numpy
                return numpy.eye(1,1024) if isinstance(data,list) else numpy.eye(1,384)[0]
        def stop_before_mini(key):
            if key=='mini':
                raise KeyboardInterrupt
            return Synthetic()
        with tempfile.TemporaryDirectory() as tmp,patch.object(b,'ROOT',Path(tmp).resolve()),b.shard(k) as p,patch.object(v,'event'):
            p.parent.mkdir()
            v.initialize(p)
            with closing(v.connect(p,'rw')) as db:
                with self.assertRaises(KeyboardInterrupt):
                    b.process(db,x,self.source[k],stop_before_mini,lambda:None)
                def stored():
                    return list(map(tuple,db.execute('select vector_sha,indexed_at from multilingual_index')))
                before=stored()
                b.check(db,x,self.source[k])
                self.assertEqual((x['state'],x['pending'],x['missing_mini']),('partial',0,1))
                def only_mini(key):
                    self.assertEqual(key,'mini')
                    return Synthetic()
                b.process(db,x,self.source[k],only_mini,lambda:None)
                self.assertEqual(x['state'],'complete')
                self.assertEqual(before,stored())
                with self.assertRaises(ValueError):
                    b.check(db,dict(x,body_sha='bad'),self.source[k])

    def test_dry(self):
        with patch.object(v,'load_encoder',side_effect=AssertionError),patch('builtins.print') as out:
            b.main(['plan','--docs','25'])
            self.assertEqual(json.loads(out.call_args.args[0])['plan']['chunks'],221)


class ResearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s=Research()
        cls.k=next(k for k in cls.s.docs if k.startswith('sc-912e'))
        cls.d=cls.s.docs[cls.k]

    def lookup(self,kind,q,**options):
        result=self.s.search({kind:dict(query=q,**options)})
        self.assertEqual(result['coverage']['dense'],5)
        group=result['groups'][kind]
        for row in group['results']:
            self.assertTrue(set(FIELDS)<=row.keys())
        return group

    def test_identifiers(self):
        for mode,q in [('title',self.d['title']),('id',self.k),('number','Civil Appeal No. 4597 of 2019'),
                       ('citation','2019 INSC 622'),('citation','[2019] 7 SCR 94')]:
            r=self.lookup('judgment',q,mode=mode,domain='administrative',court=self.d['court'],
                          start='2019-05-03',end='2019-05-03')['results'][0]
            self.assertEqual(r['source_id'],self.k)
            self.assertEqual(r['passage'],self.d['judgment_text'][slice(*r['offsets'])])
            self.assertEqual(r['sha256'],self.d['pdf_sha'])

    def test_input(self):
        for q,opts,status in [('',{},'empty_query'),('test',dict(start='x'),'invalid_filters'),
                ('test',dict(limit=0),'invalid_filters'),('test',dict(minimum=6),'insufficient_coverage'),
                ('test',dict(mode='dense'),'models_unavailable'),('test',dict(mode='title'),'no_match'),
                ('test',dict(bad=True),'invalid_filters'),(chr(2349),{},'unsupported_language')]:
            self.assertEqual(self.lookup('judgment',q,**opts)['status'],status)

    def test_order(self):
        first=self.lookup('judgment','Dharam Singh')
        self.assertTrue(first['results'])
        self.assertEqual(first,self.lookup('judgment','Dharam Singh'))

    def test_stored_vectors(self):
        import numpy
        doc=self.d
        class BGE:
            model_name=v.MODEL
            expected_dim=1024
            def embed(self,text):
                return json.loads(doc['multilingual_embedding'])
            def embed_batch(self,texts):
                return numpy.array([self.embed(x) for x in texts])
        class Mini:
            def embed(self,text):
                return json.loads(doc['embedding'])
        opts=dict(mode='dense',providers=(BGE(),Mini()))
        rows=self.lookup('judgment','Sandeep Shriram Warade',**opts)['results']
        self.assertEqual(rows[0]['source_id'],self.k)
        with patch.dict(doc,embedding=None):
            self.assertEqual(self.lookup('judgment','test',**opts)['status'],'missing_embeddings')

    def test_sections(self):
        r=self.lookup('statute','IPC',section=302)['results'][0]
        self.assertEqual(r['provision_id'],self.s.acts['ipc']['sections']['302'])
        self.assertEqual(r['successors'],['bns'])
        self.assertTrue(r['page'] and r['passage'])
        self.assertEqual(self.lookup('statute','Indian Penal Code',provision=r['provision_id'])['results'][0],r)
        self.assertEqual(self.lookup('statute','BNS',section=1,subsection=5,clause='a')['status'],'located')
        self.assertEqual(self.lookup('statute','Unknown Act')['status'],'missing_statute')
        self.assertEqual(self.lookup('statute','IPC',section=99999)['status'],'missing_provision')
        self.assertEqual(self.lookup('statute','IPC',version='unknown')['status'],'missing_version')

    def test_registry(self):
        group=self.lookup('citation','[2023] 15 SCR 1081')
        a,m=group['results'][:2]
        self.assertEqual((a['page'],m['page']),(1,4))
        self.assertEqual(m['candidate'],a['source_id'])
        self.assertEqual(self.lookup('citation','2023 INSC 1066')['status'],'resolved_identity')
        self.assertEqual(self.lookup('citation','2025 INSC 999999')['status'],'unresolved')
        self.assertEqual(self.lookup('citation','invalid')['status'],'invalid_citation')

    def test_collision(self):
        with patch.dict(self.s.registry,{'202315scr1081':list(self.s.docs)[:2]}):
            g=self.lookup('citation','2023 15 SCR 1081')
            self.assertEqual(g['status'],'ambiguous')
            self.assertEqual(len(g['candidates']),2)

