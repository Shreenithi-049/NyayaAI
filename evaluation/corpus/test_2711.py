import unittest
import rules_2711 as r
from common import HERE,read
from test_enrich import fixture

def pages(*texts):
    return [r.base.Page('test',n+1,t) for n,t in enumerate(texts)]


def extract(*texts):
    return r.extract(pages(*texts),{'extracted':{},'judicial_roles':{}},{})


class Revised(unittest.TestCase):
    def test_amounts(self):
        found=list(r.amounts(pages('Rs. 25,000 INR 25000 ₹25,000 Rs. 25 lakh ₹2.5 crore Rupees fifty thousand')[0]))
        self.assertEqual([x['amount'] for x in found],['25000']*3+['2500000','25000000.0','50000'])
        self.assertEqual(found[3]['scale'],'lakh')
        self.assertTrue(all(m['currency']=='INR' for m in found))

    def test_not_money(self):
        self.assertFalse(list(r.amounts(pages('years, orders, Rs, INR ₹ R.S. 23 Case No. Rs. 30 Section Rs 25 Rs. 12/07/2021 Rs 1,20')[0])))

    def test_wrapped_amount(self):
        s='INR \n2, 150.84 \ncrores.'
        m=list(r.amounts(pages(s)[0]))[0]
        self.assertEqual(m['amount'],'21508400000.00')
        self.assertEqual(m['evidence']['surface'],s[:-1])

    def test_names(self):
        found=extract("Justice A.B.\nO’Neil, J. Shri Bose Sir. His office. Dr. J. Roy, learned senior counsel for appellant.")
        self.assertEqual([(m['type'],m['normalized']) for m in found if m['type'] in ('judge','person','advocate')],
                         [('advocate','j. roy'),('judge','a.b. o’neil'),('person','bose')])

    def test_author_context(self):
        found=extract("Mira Singh-Rao in her book. The claimant, Rina D'Silva, sought costs.")
        self.assertIn('mira singh-rao',[x['normalized'] for x in found])
        self.assertIn("rina d'silva",[x['normalized'] for x in found])
        self.assertFalse(
                         [x for x in extract('Civil Appeal. The First Order.') if x['type']=='person'])

    def test_date(self):
        obj=fixture()
        m=r.reconcile(pages(obj['pages'][0]['text'])[0],{'decision_date':'01-05-2025'},obj)
        self.assertTrue(m['date_trace']['conflict'])
        self.assertIsNone(m['normalized']['decision_date'])
        self.assertEqual(m['date_trace']['parsed'],'2025-05-01')

    def test_missing(self):
        m=r.reconcile(pages('CORAM: Justice Rao\nAdvocate Sen')[0],{},fixture())
        self.assertIsNone(m['date_trace']['parsed'])
        self.assertEqual(m['judicial_roles']['coram']['surface'],'Justice Rao')
        self.assertFalse(m['judicial_roles']['author_mentions'])

    def test_alias(self):
        found=extract('Insolvency and Bankruptcy Code (IBC).','The IBC applies.')
        self.assertEqual(found[-1].get('expansion'),'Insolvency and Bankruptcy Code')

    def test_generic(self):
        for m in extract('Section 8 of the Amending Act. The Act.'):
            if m['type'] in ('statute','provision'):
                self.assertFalse(m['resolved'])

    def test_definition_anchor(self):
        items=extract('River Protection Act, 2019 (hereinafter called "the Amending Act").',
                      'Section 3 of the Amending Act.')
        target=next(x for x in items if x.get('definition') and x['evidence']['page']==2)
        self.assertEqual(target['context']['page'],1)
        self.assertEqual(target['expansion'],'River Protection Act, 2019')
        self.assertEqual(next(x['statute'] for x in items if x['type']=='provision'),target['id'])

    def test_untrusted_relationship(self):
        from run_2711 import validate_edges
        record=dict(document_id='doc',mentions=[],domains=dict(labels=[]),
                    relationships=[dict(source='doc',target='missing',type='REFERENCES_STATUTE',evidence={})])
        with self.assertRaises(ValueError):
            validate_edges(record,{'doc'})

    def test_ambiguity(self):
        found=extract('Arbitration Act (AA). Another Act (AA).','The AA.')
        self.assertEqual(found[-1]['status'],'ambiguous')

    def test_heading(self):
        found=extract('Indian Contract Act, 1872 – ss.73, 74 – relief under s.73.')
        self.assertTrue(next(x for x in found if x['normalized']=='s.73')['resolved'])

    def test_historical(self):
        found=extract('Section 302 of the Indian Penal Code, 1860. Section 5 of the Bharatiya Nyaya Sanhita.')
        acts={m['id']:m for m in found if m['type']=='statute'}
        self.assertEqual([acts[m['statute']]['normalized'] for m in found if m['type']=='provision'],
                         ['indian penal code, 1860','bharatiya nyaya sanhita'])

    def test_distinct_acts(self):
        found=extract('Companies Act – s.5. Indian Contract Act – s.9. Later s.5.')
        self.assertFalse(found[-1]['resolved'])

    def test_domains(self):
        def classify(s):
            return r.classify(pages('Issue for Consideration\n'+s+'\nHeadnotes',s),read(HERE/'taxonomy.json'))
        self.assertEqual(classify('Impleadment of necessary parties in suit for recovery of possession.')['primary'],'civil_procedure')
        self.assertEqual(classify('Quashing of criminal proceedings for cheque dishonour under section 138.')['primary'],'criminal_procedure')
        self.assertEqual(classify('Water Act and Air Act regulatory boards impose compensatory damages.')['primary'],'environment')
        self.assertEqual(classify('A claim is disputed.')['primary'],'unknown')
        self.assertEqual(classify('Recovery of debt and unpaid invoices.')['primary'],'commercial_recovery')
