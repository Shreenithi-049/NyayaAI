"""Synthetic metadata and byte strings only. No real legal documents or network."""
from contextlib import contextmanager
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest
from unittest.mock import patch

import pyarrow as pa
import pyarrow.parquet as pq
import fitz

import acquire
from screen import screen
from relevance import classify
from common import HERE, atomic, file_hash, layout, location, paragraph_id, policy, read
from select_candidates import candidate, normalize, rank, select

PDF = b"%PDF-1.7\nsynthetic test bytes only\n%%EOF"
ROWS = [
    dict(path="fake1", title="  Contract  Act and arbitration ", case_id="TEST1",
         decision_date="01-02-2024", description=None),
    dict(path="fake2", title="Copyright", case_id="TEST2", decision_date=None, description=None),
    dict(path="fake3", title=None, case_id=None, decision_date=None, description="Section 9"),
]


class Response(io.BytesIO):
    def __init__(self, body=PDF, code=200, size=True, mime="application/pdf"):
        super().__init__(body)
        self.status = code
        self.headers = {"Content-Type": mime}
        if size:
            self.headers["Content-Length"] = str(len(body))

    def getheader(self, name, default=None):
        return self.headers.get(name, default)


class PilotTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name)
        layout(self.data)
        self.p = policy()
        self.p.update(years=[2024], workers=1, explore_percent=0)
        self.folder = self.data / "manifests"
        self.metadata = self.data / "metadata/parquet/year=2024/metadata.parquet"
        self.metadata.parent.mkdir(parents=True)
        pq.write_table(pa.Table.from_pylist(ROWS), self.metadata)
        self.calls = []
        self.reply = lambda method: Response()
        for target in ("http.client.HTTPSConnection", "acquire.time.sleep"):
            mock = patch(target).start()
            if "HTTPS" in target:
                mock.side_effect = AssertionError("unexpected network")
        self.addCleanup(patch.stopall)
        self.disk = patch("common.shutil.disk_usage").start()
        self.disk.return_value.free = 12 * 1024**3

    @contextmanager
    def transport(self, method, url, timeout):
        self.calls.append(method)
        with self.reply(method) as response:
            yield response

    def plan(self):
        return select(self.data, self.p, True)

    def fetch(self, limit=1):
        acquire.run(self.data, self.p, True, limit, self.transport)
        return read(self.folder / "acquisitions.json")

    def first(self):
        return next(iter(self.fetch()["records"].values()))

    def test_identity_and_normalization(self):
        a = candidate(ROWS[0], 2024, "a", self.p)
        b = candidate(dict(ROWS[0], title="Changed"), 2024, "b", self.p)
        self.assertEqual(a["document_id"], b["document_id"])
        self.assertEqual(a["metadata"]["title"], "Contract Act and arbitration")
        self.assertEqual(a["metadata"]["decision_date"], "2024-02-01")
        self.assertIsNone(normalize({"decision_date": "?"})["decision_date"])
        self.assertIsNone(normalize({})["citation"])

    def test_paragraph_identity(self):
        doc = location(2024, "fake")[0]
        self.assertEqual(paragraph_id(doc, "A   B"), paragraph_id(doc, "A B"))
        self.assertNotEqual(paragraph_id(doc, "A B"), paragraph_id(doc, "A B", 2))

    def test_small_weak_pool(self):
        self.p["explore_percent"] = 10
        weak = candidate(ROWS[2], 2024, "a", self.p)
        self.assertEqual(rank([weak], self.p)[0][0]["reason"], "seeded exploration")

    def test_config_floor_and_source(self):
        for changes in ({"reserve_bytes": 1}, {"source": "S03"}, {"workers": 0}):
            path = self.data / "config.json"
            atomic(path, {**self.p, **changes})
            with self.assertRaises(ValueError):
                policy(path)

    def test_crash_reservation_is_retained(self):
        self.p["total_bytes"] = len(PDF)
        self.plan()
        def crash(method):
            if method == "GET":
                raise KeyboardInterrupt()
            return Response()
        self.reply = crash
        with self.assertRaises(KeyboardInterrupt):
            self.fetch()
        state = self.fetch()
        self.assertEqual(state["charged"], len(PDF))
        self.assertEqual(self.calls, ["HEAD", "GET"])
        self.assertEqual(next(iter(state["records"].values()))["status"], "DEFERRED")

    def test_persisted_ledger_and_candidate_cap(self):
        self.p["max_candidates"] = 1
        self.assertEqual(len(self.plan()["candidates"]), 1)
        self.first()
        self.plan()
        self.fetch()
        self.assertEqual(self.calls, ["HEAD", "GET"])

    def test_metadata_replacement_after_acquisition(self):
        self.plan()
        self.first()
        pq.write_table(pa.Table.from_pylist(ROWS[:1]), self.metadata)
        with self.assertRaises(ValueError):
            self.plan()

    def test_partial_stream(self):
        def reply(method):
            response = Response()
            if method == "GET":
                response.truncate(8)
            return response
        self.reply = reply
        self.plan()
        state = self.fetch()
        self.assertEqual(state["charged"], 24)
        self.assertEqual(self.calls.count("GET"), 3)
        self.assertFalse(list((self.data / "raw").iterdir()))

    def test_reproducible_multilabel_and_exploration(self):
        self.p["explore_percent"] = 34
        rows = [candidate(r, 2024, "a", self.p) for r in ROWS]
        picked, _ = rank(rows, self.p)
        self.assertEqual(picked, rank(reversed(rows), self.p)[0])
        self.assertEqual(len(picked), 3)
        self.assertEqual(set(picked[0]["evidence"]), {"contract", "arbitration"})
        self.assertIsNone(picked[-1]["primary"])
        self.assertFalse(picked[-1]["evidence"])

    def test_duplicate_stems_and_aliases(self):
        a = candidate(ROWS[0], 2024, "a", self.p)
        b = candidate(dict(ROWS[0], path="alias"), 2024, "b", self.p)
        chosen, repeats = rank([a, a, b], self.p)
        self.assertEqual((len(chosen), len(repeats)), (1, 2))

    def test_unsafe_stems(self):
        for stem in ("../x", "/x", "a\\b", "x?sig", "%2f", "C:foo", ".", None):
            with self.assertRaises(ValueError):
                location(2024, stem)

    def test_url_allowlist(self):
        manifest = self.plan()
        for url in ("http://example.org", "https://bad.example/file", "https://user@bad.example",
                    manifest["candidates"][0]["source_url"] + "?token=fake"):
            manifest["candidates"][0]["source_url"] = url
            atomic(self.folder / "candidates.json", manifest)
            with self.assertRaises(ValueError):
                self.fetch()
        self.assertEqual(self.calls, [])

    def test_dry_runs(self):
        self.assertEqual(len(select(self.data, self.p)["candidates"]), 2)
        self.assertFalse(list(self.folder.iterdir()))
        self.plan()
        self.assertEqual(acquire.run(self.data, self.p)["dry_run_candidates"], 2)
        self.assertFalse((self.folder / "acquisitions.json").exists())

    def test_source_integrity(self):
        self.plan()
        self.metadata.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.fetch()
        self.assertFalse(self.calls)

    def test_resume_and_budget(self):
        self.p["total_bytes"] = len(PDF)
        self.plan()
        self.assertEqual(self.first()["status"], "ACQUIRED")
        state = self.fetch()
        self.assertEqual(state["charged"], len(PDF))
        self.assertEqual(self.calls.count("GET"), 1)
        self.assertEqual(len(list((self.data / "raw").glob("*.pdf"))), 1)
        self.assertIn("DEFERRED", {r["status"] for r in state["records"].values()})

    def test_parallel_reservation(self):
        self.p.update(workers=2, total_bytes=len(PDF))
        barrier = Barrier(2)
        def reply(method):
            if method == "HEAD":
                barrier.wait(5)
            return Response()
        self.reply = reply
        self.plan()
        self.assertEqual(self.fetch(2)["charged"], len(PDF))
        self.assertEqual(self.calls.count("GET"), 1)

    def test_duplicate_bytes(self):
        self.plan()
        rows = self.fetch(2)["records"].values()
        self.assertEqual({r["status"] for r in rows}, {"ACQUIRED", "DUPLICATE"})
        self.assertEqual(len(list((self.data / "raw").iterdir())), 1)

    def test_disk_reserve(self):
        self.plan()
        self.disk.return_value.free = self.p["reserve_bytes"]
        with self.assertRaises(ValueError):
            self.fetch()
        self.assertFalse(self.calls)

    def test_disk_drops_during_transfer(self):
        def reply(method):
            if method == "GET":
                self.disk.return_value.free = self.p["reserve_bytes"]
            return Response()
        self.reply = reply
        self.plan()
        self.assertEqual(self.first()["reason"], "disk_reserve")
        self.assertFalse(list((self.data / "raw").iterdir()))

    def test_unknown_size_oversize(self):
        self.p["file_bytes"] = 12
        self.reply = lambda method: Response(size=False)
        self.plan()
        state = self.fetch()
        self.assertEqual(state["charged"], 12)
        self.assertFalse(list((self.data / "raw").iterdir()))

    def test_known_size_oversize(self):
        self.p["file_bytes"] = 12
        self.plan()
        self.assertEqual(self.first()["reason"], "invalid_size")
        self.assertEqual(self.calls, ["HEAD"])

    def test_no_head_unknown_size(self):
        self.reply = lambda m: Response(code=405 if m == "HEAD" else 200, size=False)
        self.plan()
        self.assertEqual(self.first()["status"], "ACQUIRED")

    def test_invalid_pdf(self):
        self.reply = lambda m: Response(b"not pdf")
        self.plan()
        self.assertEqual(self.first()["status"], "QUARANTINED")
        self.assertFalse(list((self.data / "raw").iterdir()))

    def test_invalid_mime(self):
        self.reply = lambda m: Response(mime="text/html")
        self.plan()
        self.assertEqual(self.first()["reason"], "unexpected_media")
        self.assertEqual(self.calls, ["HEAD"])

    def test_blocked_batch(self):
        self.reply = lambda m: Response(code=403)
        self.plan()
        result = self.fetch(2)
        self.assertEqual(self.calls, ["HEAD"])
        self.assertIn("BLOCKED", {r["status"] for r in result["records"].values()})

    def test_redirect(self):
        self.reply = lambda m: Response(code=302)
        self.plan()
        self.assertEqual(self.first()["status"], "BLOCKED")
        self.assertEqual(self.calls, ["HEAD"])

    def test_interrupted_transfer(self):
        def reply(method):
            if method == "GET":
                raise ConnectionResetError()
            return Response()
        self.reply = reply
        self.plan()
        state = self.fetch()
        self.assertEqual(self.calls.count("GET"), 3)
        self.assertEqual(state["charged"], 3 * len(PDF))
        self.assertFalse(list((self.data / "raw").iterdir()))

    def test_staged_recovery(self):
        self.plan()
        state = self.fetch()
        doc, r = next(iter(state["records"].items()))
        r["status"] = "STAGED"
        raw = self.data / "raw"
        final = raw / (doc + ".pdf")
        final.rename(final.with_suffix(".part"))
        atomic(self.folder / "acquisitions.json", state)
        self.fetch()
        self.assertEqual(file_hash(final), r["sha256"])
        self.assertEqual(self.calls.count("GET"), 2)  # second candidate only

    def test_schema_shapes(self):
        self.plan()
        self.fetch()
        schemas = read(HERE / "manifests.schema.json")["oneOf"]
        self.assertEqual(len(schemas), 6)
        for name, schema in zip(("sources", "candidates", "acquisitions"), schemas):
            self.assertEqual(set(read(self.folder / (name + ".json"))), set(schema["required"]))
        self.assertIn("legal_review_status", read(HERE / "judgment.schema.json")["required"])

    def test_multiyear_preserves_ledger_and_original_manifests(self):
        self.plan()
        first = self.fetch()
        paths = [self.folder / name for name in ("acquisitions.json", "sources.json", "candidates.json")]
        before = [file_hash(x) for x in paths]
        new = self.data / "metadata/parquet/year=2025/metadata.parquet"
        new.parent.mkdir()
        pq.write_table(pa.Table.from_pylist([
            dict(ROWS[0], path="alias", description="Arbitration and Conciliation Act"),
            dict(ROWS[1], path="fresh", description="Commercial Courts Act")]), new)
        self.p.update(years=[2024, 2025], max_candidates=2)
        result = self.plan()
        self.assertEqual([file_hash(x) for x in paths], before)
        self.assertEqual(len(result["duplicates"]), 1)
        self.assertEqual(result["candidates"][0]["document_id"], next(iter(first["records"])))
        self.assertEqual(result["candidates"][1]["year"], 2025)
        self.assertEqual(acquire.run(self.data, self.p)["dry_run_candidates"], 1)
        self.p["years"] = [2025]
        with self.assertRaises(ValueError):
            self.plan()

    def test_attempt_ceiling_includes_retries(self):
        self.p.update(max_candidates=2)
        self.reply = lambda method: Response(code=503)
        self.plan()
        self.fetch()
        self.fetch()
        self.assertEqual(self.calls, ["HEAD", "HEAD"])

    def test_hard_policy_caps(self):
        for field in ("workers", "file_bytes", "total_bytes", "max_candidates"):
            cfg = policy()
            cfg[field] += 1
            path = self.data / "config.json"
            atomic(path, cfg)
            with self.assertRaises(ValueError):
                policy(path)

    def test_all_domains_have_evidence(self):
        for d, term in dict(contract="supply agreement", arbitration="arbitral award",
                            recovery="secured creditor", procedure="commercial courts act",
                            damages="liquidated damages", injunction="interim injunction",
                            corporate="corporate debtor", ip="copyright infringement").items():
            row = classify(["preface", ("commercial business " + term + ". ") * 3], self.p)
            self.assertIn(d, row["domains"])
            self.assertEqual(row["outcome"], "provisional")
            self.assertEqual(row["evidence"][d][term]["page"], 2)

    def test_out_of_scope_and_ambiguous(self):
        self.assertEqual(classify(["Motor accident compensation. MACT damages."],
                                  self.p)["outcome"], "rejected")
        self.assertEqual(classify(["Section 9. A single arbitration reference."],
                                  self.p)["outcome"], "uncertain")

    def test_screen_cache_hash_and_disk(self):
        with fitz.open() as doc:
            doc.new_page().insert_textbox(fitz.Rect(40, 40, 530, 750),
                                           "Synthetic arbitral tribunal and arbitral award. " * 10)
            pdf = doc.tobytes()
        self.reply = lambda method: Response(pdf)
        self.plan()
        self.fetch()
        ledger = self.folder / "acquisitions.json"
        sha = file_hash(ledger)
        self.disk.return_value.free = self.p["reserve_bytes"]
        with self.assertRaises(ValueError):
            screen(self.data, self.p, True)
        self.disk.return_value.free = 12 * 1024**3
        first = screen(self.data, self.p, True)
        with patch("screen.inspect_pdf", side_effect=AssertionError("unexpected extraction")):
            self.assertEqual(first, screen(self.data, self.p, True))
        self.assertEqual(first["summary"]["accepted"], 0)
        self.assertEqual(first["summary"]["outcomes"], {"provisional": 1})
        self.assertEqual(file_hash(ledger), sha)
        next((self.data / "raw").glob("*.pdf")).write_bytes(b"synthetic corruption")
        with self.assertRaises(ValueError):
            screen(self.data, self.p, True)
