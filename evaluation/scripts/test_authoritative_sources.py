"""Offline checks with synthetic documents only. Run from this directory."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import fitz
import requests

import collect_authoritative_sources as c


class CollectorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        with fitz.open() as pdf:
            pdf.new_page().insert_text((40,40),"Synthetic Act 2023")
            self.data = pdf.tobytes()
        self.cfg = dict(retries=1, max_mib=1, interval_seconds=3)
        self.doc = dict(id="example",title="Synthetic Act",year=2023,
                        status="current_candidate",access="reference",
                        source_url="https://example.gov.in/list",
                        direct_url="https://example.gov.in/test.pdf",
                        policy_url="https://example.gov.in/terms",
                        usage_restrictions="fixture")
        self.client = Mock(cfg=self.cfg)
        self.client.request.return_value = self.data

    def test_domains(self):
        for url in ("http://example.gov.in/", "https://example.gov.in.invalid/",
                    "https://other.org@example.gov.in/", "https://example.gov.in:8080/"):
            with self.assertRaises(ValueError):
                c.host(url)
        with self.assertRaises(ValueError):
            c.prepare(dict(self.doc,direct_url="https://other.gov.in/test.pdf"))
        self.assertEqual(c.prepare(dict(self.doc,access="hold"))["result"],"manual")

    def test_discovery(self):
        body = b'<a href="/test.pdf">Synthetic Act</a><a href="https://example.org/file.pdf">Synthetic</a>'
        self.assertEqual(c.discover(self.doc["source_url"],body,"synthetic"),
                         {self.doc["direct_url"]:"Synthetic Act"})

    def test_integrity(self):
        for data in (b"<html>captcha",self.data[:-20]):
            with self.assertRaises(ValueError):
                c.inspect_pdf(data,self.doc)
        for override in (dict(title="Wrong"),dict(expected_sha256="wrong")):
            with self.assertRaises(ValueError):
                c.inspect_pdf(self.data,dict(self.doc,**override))

    def test_resume_and_dedupe(self):
        hashes = {}
        first = c.prepare(self.doc)
        c.collect(first,self.root,self.client,hashes,{})
        resumed = c.prepare(self.doc)
        c.collect(resumed,self.root,self.client,hashes,first)
        self.assertEqual(resumed["result"],"reused")
        self.client.request.assert_called_once()
        dup = c.prepare(dict(self.doc,id="second"))
        c.collect(dup,self.root,self.client,hashes,{})
        self.assertEqual(dup["result"],"manual")
        self.assertEqual(len(list(self.root.rglob("*.pdf"))),1)
        Path(first["local_path"]).write_bytes(b"corruption")
        with self.assertRaises(ValueError):
            c.collect(c.prepare(self.doc),self.root,self.client,hashes,first)

    def test_reserve(self):
        with patch.object(c.shutil,"disk_usage",return_value=Mock(free=c.RESERVE)):
            with self.assertRaises(OSError):
                c.collect(c.prepare(self.doc),self.root,self.client,{}, {})
        self.client.request.assert_not_called()

    @patch.object(c.time,"sleep")
    @patch.object(c.requests,"get")
    def test_rate_limit(self,get,sleep):
        r = requests.Response()
        r.status_code = 429
        r._content_consumed = True
        get.return_value = r
        client = c.Client(self.cfg)
        with self.assertRaises(requests.HTTPError):
            client.request(self.doc["direct_url"],100)
        with self.assertRaises(ValueError):
            client.request(self.doc["direct_url"],100)
        self.assertEqual(get.call_count,1)

    @patch.object(c.time,"sleep")
    @patch.object(c.requests,"get",side_effect=requests.Timeout)
    def test_bounded_retry(self,get,sleep):
        with self.assertRaises(requests.Timeout):
            c.Client(self.cfg).request(self.doc["direct_url"],100)
        self.assertEqual(get.call_count,2)


if __name__ == "__main__":
    unittest.main()
