import contextlib
import io
import json
import unittest
from unittest.mock import patch
import a2_eval as e


class DevelopmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=e.dataset()
        cls.service=e.Research()

    def test_unicode(self):
        self.assertEqual(len(set(r['concept'] for r in self.rows)),12)
        self.assertEqual(json.loads(e.canonical(self.rows)),self.rows)
        for r in self.rows:
            self.assertIsNone(e.validate(r))
            self.assertEqual(r['relevance'],'unjudged')
            if r['language']!='en':
                self.assertIn('unverified',r['translation'])

    def test_malformed(self):
        for q in (None,True,'',' ','x'*513,'a\0b'):
            self.assertEqual(e.validate(dict(self.rows[0],query=q)),'malformed_query')
        self.assertEqual(e.validate(dict(self.rows[0],language='fr')),'unsupported_language')
        self.assertEqual(e.validate(dict(self.rows[0],language='ta')),'language_mismatch')
        self.assertEqual(e.validate(dict(self.rows[0],literal='absent')),'identifier_mismatch')

    def test_authorization(self):
        with patch.object(e.v,'load_encoder',side_effect=AssertionError),contextlib.redirect_stderr(io.StringIO()):
            base=['--mode','query','--corpus','pilot5']
            for extra in ([],['--authorization','bad'],['--authorization',e.AUTH,'--limit','13'],
                          ['--authorization',e.AUTH,'--top-k','6']):
                with self.assertRaises(SystemExit):
                    e.parse(base+extra)
            a=e.parse(base+['--authorization',e.AUTH])
            self.assertEqual(a.limit,12)
            with self.assertRaises(SystemExit):
                e.parse(['--mode','comprehensive','--corpus','B2'])

    def test_offline(self):
        with patch.object(e.v,'load_encoder',side_effect=AssertionError):
            result=e.run(e.parse(['--mode','offline','--corpus','pilot5']))
        self.assertEqual(result['configuration']['coverage']['judgments'],5)
        self.assertTrue(all(r['expected'] for r in result['rows']))
        self.assertEqual(result['metrics']['unsupported'],8)
        self.assertEqual(result['metrics']['traceability'],1)
        self.assertTrue(all(x==e.NA for x in result['metrics']['relevance'].values()))
        self.assertEqual(result['metrics']['latency_s']['inference_s'],e.NA)

    def test_stored_adapter(self):
        d=next(iter(self.service.docs.values()))
        vec=json.loads(d['multilingual_embedding'])
        with e.dense_adapter(self.service) as lookup:
            for r in self.rows[3:6]:
                status,hits=lookup(r,vec,3)
                self.assertEqual(status,'found')
                self.assertEqual(hits[0]['source_id'],d['stable_id'])
                self.assertTrue(all(e.trace(self.service,x) for x in hits))
                self.assertEqual(e.canonical(hits),e.canonical(lookup(r,vec,3)[1]))

    def test_missing_model(self):
        row=e.measure(self.service,self.rows[4],3,blocked='model_unavailable')
        self.assertEqual(row['status'],'model_unavailable')
        self.assertIsNone(row['inference_s'])
        self.assertEqual(row['ids'],[])

    def test_exact_cross_language(self):
        for r in self.rows:
            if r['intent'] in ('reported','section','number','outside','unresolved','missing','insufficient','ambiguous'):
                status,hits=e.offline(self.service,r,3)
                self.assertEqual(status,r['expected_offline'])
                if r['known_source']:
                    self.assertEqual(hits[0]['provision_id'] or hits[0]['source_id'],r['known_source'])

    def test_collision(self):
        r=next(x for x in self.rows if x['intent']=='reported')
        with patch.dict(self.service.registry,{'202315scr1081':list(self.service.docs)[:2]}):
            self.assertEqual(e.offline(self.service,r,3)[0],'ambiguous')

    def test_formula_only(self):
        grades={'a':0,'b':2,'c':1}
        scores=e.relevance(['a','b'],2,grades,True)
        self.assertEqual(scores['precision_at_k'],.5)
        self.assertEqual(scores['recall_at_k'],.5)
        self.assertEqual(scores['mrr'],.5)
        self.assertEqual(scores['hit_at_k'],1)
        self.assertAlmostEqual(scores['ndcg_at_k'],3/e.math.log2(3)/(3+1/e.math.log2(3)))
        self.assertEqual(e.relevance(['a'],1,grades)['mrr'],e.NA)
        self.assertEqual(e.metrics([],3)['overlap'],e.NA)

    def test_controls(self):
        pins=dict.fromkeys('candidates queries labels model chunking algorithm ranking metrics'.split(),'1'*64)
        config=e.experiment('B2','graph',**pins)
        self.assertNotEqual(config,e.experiment('B1','dense',**pins))
        with self.assertRaises(ValueError):
            e.comprehensive(config,{'a':[]},{'a':{}},{},3)
        with self.assertRaises(ValueError):
            e.experiment('B2','graph')

