"""Only synthetic labels here."""
import unittest
from evaluate_review import evaluate, inventory, labels, linking, prf, collect
import tempfile
from pathlib import Path
from prepare_review import table, save, SHEETS, PIN, sha, load
from prepare_review import partition


def mention(x=1, t='person'):
    return dict(start=x,end=x+3,entity_type=t,normalized_value='Alpha',target='',uncertainty='')


def example(cat='blind_inventory', value='complete'):
    r=dict(document_id='D',category=cat,page='1',reviewer='synthetic',review_date='2000-01-01',
           evidence='fixture',uncertainty='',expected_value=value,spans=[])
    p=dict(document_id='D',category=cat,page=1,mentions=[mention()])
    return r,p


def score(r,p,a=None):
    return evaluate(dict(split='development',rows={'T':r}),{'T':p},{'T':a or {}},{'a','b'})


class Review(unittest.TestCase):
    def test_citation_span_and_unresolved_target(self):
        r,p=example()
        r['spans']=[dict(mention(t='citation'),target='D2')]
        p['mentions']=[dict(mention(t='citation'),target='unresolved',normalized_value='different')]
        result=score(r,p)
        self.assertEqual(result['citation_extraction']['tp'],1)
        self.assertEqual(result['normalized_entities']['fn'],1)
        self.assertEqual(result['links']['citation']['unresolved'],1)
        self.assertEqual(result['links']['citation']['incorrect'],0)
        self.assertIsNone(result['links']['citation']['accuracy'])

    def test_attribution_sample(self):
        r,p=example('relationship','fixture')
        a=dict(reviewer='X',review_date='2000-01-01',rationale='fixture',
               outcome='incorrect',evidence_mapping='correct')
        self.assertEqual(score(r,p,a)['relationship_attribution']['accuracy'],0)
        a['outcome']='uncertain'
        self.assertIsNone(score(r,p,a)['relationship_attribution']['accuracy'])
        self.assertIsNone(score(r,p,a)['targeted']['relationship']['recall'])

    def test_qualification(self):
        from evaluate_review import validate_signature
        r,_=example()
        r['qualification']=''
        with self.assertRaises(ValueError):
            validate_signature(r,'fixture')
        r['qualification']='synthetic'
        validate_signature(r,'fixture')

    def test_freeze_roundtrip(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)/'development'
            review=folder/'review'
            (review/'pages').mkdir(parents=True)
            page=review/'pages/T.txt'
            page.write_text('Example')
            save(folder/'manifest.json',dict(split='development',handoff=PIN,
                tasks={'T':'D'},documents=['D'],pages={'T':sha(page)}))
            r,p=example()
            del r['spans']
            r['task_id']='T'
            for cat,file in SHEETS.items():
                table(review/(file+'.csv'),[r] if cat==r['category'] else [],list(r))
            item=dict(mention(),task_id='T',reviewer='synthetic',review_date='2000-01-01',evidence='fixture')
            table(review/'inventory.csv',[item],list(item))
            path=folder/'frozen.json'
            save(path,collect(folder))
            h=sha(path)
            self.assertEqual(evaluate(load(path,h),{'T':p},{},set())['exact']['tp'],1)
            path.write_text('{}')
            with self.assertRaises(ValueError):
                load(path,h)

    def test_partition(self):
        year={str(i):'2024' if i<51 else '2025' for i in range(140)}
        split=partition(year,set('123')|{'51','52','53'},{'60','61'})
        self.assertEqual(len(split['development']),70)
        self.assertFalse(split['development'] & split['heldout'])
        self.assertEqual(set(year),set.union(*split.values()))

    def test_repeat_overlap(self):
        self.assertEqual(inventory([mention(),mention(8)],[mention(),mention()])[0],(1,1,1))
        self.assertEqual(inventory([mention()],[mention(2)],True)[0],(1,0,0))
        self.assertEqual(inventory([mention()],[mention(2,'court')],True)[0],(0,1,1))

    def test_blind(self):
        r,p=example()
        r['spans']=[mention(),mention(8)]
        self.assertAlmostEqual(score(r,p)['exact']['f1'],2/3)
        r['spans'][1]['uncertainty']='check'
        self.assertIsNone(score(r,p)['exact']['recall'])

    def test_missing_and_unreviewed(self):
        for value in ('','?','NA'):
            r,p=example(value=value)
            self.assertIsNone(score(r,p)['exact']['precision'])
        self.assertIsNone(prf(0,0,0)['f1'])

    def test_links(self):
        self.assertEqual(linking([True,None])['coverage'],0.5)
        self.assertIsNone(linking([None])['accuracy'])
        r,p=example()
        r['spans']=[dict(mention(t='citation'),target='D2',attribution='cited')]
        p['mentions']=[dict(mention(t='citation'),target='D3',attribution='local')]
        self.assertEqual(score(r,p)['attribution']['correct'],1)
        self.assertEqual(score(r,p)['links']['citation']['accuracy'],0)

    def test_domain(self):
        result=labels([({'a','b'},{'a'})])
        self.assertEqual(result['macro_f1'],0.5)
        self.assertAlmostEqual(result['micro']['f1'],2/3)

    def test_fields(self):
        r,p=example('metadata','Alpha')
        r['expected_date']=''
        p['value']=dict(case_title=' alpha ',decision_date=None)
        self.assertEqual(list(score(r,p)['metadata']),['case_title'])

    def test_targeted(self):
        r,p=example('mention','Alpha')
        result=score(r,p,dict(outcome='correct',evidence_mapping='incorrect',reviewer='X',
                               rationale='synthetic',review_date='2000-01-01'))
        self.assertIsNone(result['targeted']['mention']['recall'])
        self.assertEqual(result['evidence']['accuracy'],0)

    def test_cross_document(self):
        r,p=example()
        p['document_id']='other'
        with self.assertRaises(ValueError):
            score(r,p)
