"""Structural fixtures use placeholders only."""
import unittest
from unittest.mock import patch
import statutes as s

class StatutoryTests(unittest.TestCase):
    def setUp(self):
        self.rows={r['id']:r for r in s.csvrows(s.A1) if r['local_path']}
        self.acts={k:s.enactment(r) for k,r in self.rows.items()}

    def test_stability(self):
        r=self.rows['ipc']
        self.assertEqual(self.acts['ipc']['id'],s.enactment(dict(r,title='variant'))['id'])

    def test_versions(self):
        a=self.acts['ipc']
        r=self.rows['ipc']
        self.assertNotEqual(s.version(a,r)['id'],s.version(a,dict(r,sha256='x'))['id'])

    def test_parts(self):
        u=s.parse(['1. X\n(2A) Y\n(a) Z'],'v')
        self.assertEqual([x['type'] for x in u],['section','subsection','clause'])
        self.assertEqual(u[-1]['subsection'],'(2A)')

    def test_article(self):
        self.assertEqual(s.parse(['Article 14. X'],'v',True)[0]['type'],'article')

    def test_schedule(self):
        self.assertEqual(s.parse(['THE FIRST SCHEDULE\n1. X'],'v')[-1]['type'],'schedule_item')

    def test_repetition(self):
        self.assertEqual(len(s.parse(['1. X\n1. X'],'v')),1)

    def test_contents(self):
        self.assertEqual(s.parse(['1. Index','1. X'],'v',start=(2,0))[0]['page'],2)

    def test_unicode(self):
        p=['1. \u0915\u093f']
        u=s.parse(p,'v')
        s.valid(p,u)
        u[0]['end']-=1
        with self.assertRaises(ValueError):s.valid(p,u)

    def test_alias(self):
        self.assertEqual(s.identify('X',self.acts,{'x':['bns','ipc']})[0],'ambiguous')
        self.assertEqual(s.identify('Act 45 of 1860',self.acts)[1],'ipc')

    def test_pair(self):
        self.assertNotEqual(self.acts['ipc']['id'],self.acts['bns']['id'])

    def test_dates(self):
        self.assertIsNone(s.version(self.acts['bns'],self.rows['bns'])['effective_from'])

    def test_amendment(self):
        with self.assertRaises(ValueError):s.edge('AMENDS','a','b',{'ref':'x','sha256':'y'})

    def test_reserve(self):
        with patch.object(s,'usage',return_value=0),patch.object(s.shutil,'disk_usage') as du:
            du.return_value.free=8192*s.MIB
            with self.assertRaises(ValueError):s.guard(1)

    def test_scope(self):
        with self.assertRaises(ValueError):s.save(s.OUT/'handoff.json',{})

    def test_derived(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d,patch.object(s,'HOME',s.Path(d)):
            f=s.HOME/'links.json'
            s.save(f,[])
            s.save(f,[])
            with self.assertRaises(ValueError):s.save(f,[1])

    def test_temporal(self):
        x=s.link('IPC','s. 1',self.acts,{'ipc':{'1'}})
        self.assertEqual(x['provision'],'identifier_found')
        self.assertFalse(x['exact_version_verified'])
