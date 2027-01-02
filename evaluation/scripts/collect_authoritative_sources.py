"""A1.5 reference collection. Python 3.10+, requests and PyMuPDF.
Run without flags for an offline dry run. See --help. Never imports the app.
"""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import tempfile
import time
from collections import Counter
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import fitz
import requests

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[1] / "backend_fastapi"
RESERVE = 4 * 1024**3
AGENT = "NyayaAIResearch/1.0"
MANIFEST = "AUTHORITATIVE_SOURCE_MANIFEST"
CDN = "cdnbbsr.s3waas.gov.in"


def check_space(path, size=0):
    while not path.exists():
        path = path.parent
    if shutil.disk_usage(path).free < RESERVE + size + 2**20:
        raise OSError("4 GiB reserve would be at risk")


def save(path, data):
    if isinstance(data, str):
        data = data.encode("utf-8")
    check_space(path.parent, len(data))
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        try:
            tmp.write(data)
            tmp.close()
            os.replace(tmp.name, path)
        finally:
            tmp.close()
            Path(tmp.name).unlink(missing_ok=True)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_hash(path):
    sha = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(262144), b""):
            sha.update(block)
    return sha.hexdigest()


def norm(text):
    return "".join(c for c in text.casefold() if c.isalnum())


def audit(backend, docs):
    db = backend / "nyayaai.db"
    inventory, hashes = {}, {}
    if not db.is_file():
        return {"database": "absent"}, hashes
    con = sqlite3.connect(db.resolve().as_uri()+"?mode=ro&immutable=1", uri=True)
    try:
        records = con.execute("select category,title,document_url,pdf_path,file_path from legal_documents").fetchall()
    finally:
        con.close()
    root = (backend / "uploads").resolve()
    files = {p.resolve() for p in root.rglob("*.pdf") if p.resolve().is_relative_to(root)}
    linked = set()
    fragments = set()
    for category, title, url, *paths in records:
        for name in filter(None, paths):
            p = (backend / name).resolve()
            if p in files:
                linked.add(p)
                if re.search(r"\b(section|article|vs|versus)\b",title or "",re.I):
                    fragments.add(p)
    headers = []
    for path in sorted(files):
        hashes[file_hash(path)] = path
        try:
            with fitz.open(path) as pdf:
                headers.append((norm(pdf[0].get_text()[:450]),path))
        except Exception:
            headers.append(("",path))
    inventory.update(categories=dict(Counter(r[0] for r in records)), upload_pdfs=len(files),
                     linked_pdfs=len(linked), distinct_pdf_hashes=len(hashes),
                     unreadable_or_no_first_page_text=sum(not h for h,_ in headers),
                     act_rows_with_paths=sum(r[0]=="ACT" and any(r[3:]) for r in records),
                     seed_json_count=len(list((backend/"app/dataset/acts").glob("*.json"))))
    for d in docs:
        title = norm(d["title"])
        d["local_title_matches"] = sum(norm(re.sub("<[^>]+>", "", r[1] or "")).removeprefix("the")
                                       == title for r in records)
        d["local_header_mentions"] = sum(title in h for h,_ in headers)
        d["local_header_candidates"] = sum(title in h and (path not in fragments or d["status"]=="judgment")
                                           for h,path in headers)
        d["local_url_matches"] = sum(bool(r[2]) and r[2] == d.get("direct_url") for r in records)
    return inventory, hashes


def host(url):
    u = urlsplit(url)
    if (u.scheme != "https" or u.netloc != u.hostname or not u.hostname
            or not re.fullmatch(r"[a-z0-9.-]+\.(?:gov|nic)\.in", u.hostname)
            or u.fragment or "\\" in url or any(c.isspace() for c in url)):
        raise ValueError("invalid government HTTPS URL")
    return u.hostname


class Client:
    def __init__(self, cfg):
        self.cfg = cfg
        self.delay = max(2, float(cfg["interval_seconds"]))
        self.last = 0
        self.rules = {}
        self.stopped = set()

    def request(self, url, limit, robots=False):
        domain = host(url)
        if domain in self.stopped:
            raise ValueError("host paused for this run")
        if not robots:
            if domain not in self.rules:
                rules = RobotFileParser()
                try:
                    raw = self.request("https://"+domain+"/robots.txt", 512000, True)
                    if b"<html" in raw.lower():
                        raise ValueError("unreadable crawler rules")
                    rules.parse(raw.decode("utf-8-sig").splitlines())
                except requests.HTTPError as e:
                    if e.response.status_code != 404:
                        raise
                    rules.parse([])
                self.rules[domain] = rules
            rules = self.rules[domain]
            if not rules.can_fetch(AGENT, url):
                raise ValueError("robots disallows URL")
            rate = rules.request_rate(AGENT)
            self.delay = max(self.delay, rules.crawl_delay(AGENT) or 0,
                             rate.seconds/max(1,rate.requests) if rate else 0)
        for attempt in range(1 + min(2, max(0, self.cfg["retries"]))):
            time.sleep(max(0, self.delay - (time.monotonic()-self.last)))
            self.last = time.monotonic()
            try:
                with requests.get(url, headers={"User-Agent": AGENT}, stream=True,
                                  timeout=(12, 35), allow_redirects=False) as r:
                    if r.status_code in (401,403,429) or "Retry-After" in r.headers:
                        self.stopped.add(domain)
                    if r.status_code != 200:
                        r.raise_for_status()
                        raise ValueError("redirect or partial HTTP response")
                    if int(r.headers.get("Content-Length", 0)) > limit:
                        raise ValueError("response exceeds cap")
                    buf = bytearray()
                    for chunk in r.iter_content(65536):
                        if len(buf)+len(chunk)>limit:
                            raise ValueError("response exceeds cap")
                        buf.extend(chunk)
                    if re.search(b"captcha", buf, re.I) and not buf.startswith(b"%PDF-") and not robots:
                        raise ValueError("possible CAPTCHA, review manually")
                    return bytes(buf)
            except requests.HTTPError as exc:
                if exc.response.status_code not in (500,502,503,504) or domain in self.stopped:
                    raise
            except requests.exceptions.SSLError:
                raise
            except (requests.Timeout, requests.ConnectionError, requests.exceptions.ChunkedEncodingError):
                if attempt >= self.cfg["retries"]:
                    raise
            if attempt >= min(2, self.cfg["retries"]):
                raise ValueError("transient request failure after retries")
            time.sleep(3 * (attempt+1))


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.href = None

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.href = dict(attrs).get("href")
            self.label = ""

    def handle_data(self, data):
        if self.href:
            self.label += data

    def handle_endtag(self, tag):
        if tag == "a" and self.href:
            self.links.append((self.label.strip(), self.href))
            self.href = None


def discover(page, raw, query):
    parser = Links()
    parser.feed(raw.decode("utf-8", "replace"))
    results = {}
    for title, link in parser.links:
        url = urljoin(page, link)
        try:
            if host(url) not in {host(page), CDN}:
                continue
        except ValueError:
            continue
        if not urlsplit(url).path.lower().endswith((".pdf", "/content")):
            continue
        if all(norm(word) in norm(title) for word in query.split() if norm(word)):
            results[url] = title
    return results


def inspect_pdf(data, row):
    if not data.startswith(b"%PDF-") or b"%%EOF" not in data[-2048:]:
        raise ValueError("incomplete or non-PDF")
    with fitz.open(stream=data, filetype="pdf") as pdf:
        if pdf.needs_pass or pdf.is_repaired or not pdf.page_count:
            raise ValueError("encrypted, repaired or empty PDF")
        first = ""
        for page in pdf:
            if page.number < 6:
                first += page.get_text()
        if pdf.is_repaired or norm(row.get("match", row["title"])) not in norm(first):
            raise ValueError("PDF structure or title needs human review")
        if row["status"] != "judgment" and str(row["year"]) not in first:
            raise ValueError("year not located near title")
        if row.get("expected_sha256") and digest(data) != row["expected_sha256"]:
            raise ValueError("content changed since snapshot, review new edition separately")
        return pdf.page_count


def csv_text(rows, fields):
    s = io.StringIO(newline="")
    w = csv.DictWriter(s, fieldnames=fields, extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow({k: "'"+v if isinstance(v,str) and v.startswith(("=","+","-","@")) else v
                    for k,v in r.items()})
    return s.getvalue()


def prepare(doc):
    row = dict(doc, result="manual", reason="", verification="candidate only",
               download_date="", local_path="", size_bytes="", sha256="", pages="")
    if not re.fullmatch("[a-z][a-z0-9_-]{0,55}", row["id"]):
        raise ValueError("invalid identifier")
    if row["status"] not in ("historical_repealed","current_candidate","judgment"):
        raise ValueError("invalid classification")
    if not re.fullmatch(r"\d{4}", str(row["year"])) or not norm(row["title"]):
        raise ValueError("invalid year or title")
    if row["access"] != "reference" or not row.get("usage_restrictions"):
        row["reason"] = row.get("manual_note") or row.get("usage_restrictions") or "review terms first"
        return row
    origin = host(row["source_url"])
    if host(row["policy_url"]) != origin or host(row["direct_url"]) not in (origin, CDN):
        raise ValueError("unapproved cross-domain source")
    row.update(result="planned", verification="official host and reviewed catalogue link")
    return row


def reports(root, rows, audit_data, dry):
    stem = "PROPOSED_MANIFEST" if dry else MANIFEST
    save(root/(stem+".json"), json.dumps(rows, indent=2, ensure_ascii=False))
    save(root/(stem+".csv"), csv_text(rows, list(dict.fromkeys(k for r in rows for k in r))))
    if dry:
        return
    pending = [r for r in rows if r["result"] not in ("downloaded","reused","duplicate")]
    save(root/"DOWNLOAD_FAILURE_REPORT.csv", csv_text(pending, [
        "id","title","result","reason","direct_url"]))
    lines = ["# Source availability", "", "Read-only production inventory", "",
             "~~~json",json.dumps(audit_data,indent=2),"~~~", "",
             "Scope covers the configured local SQLite snapshot, uploaded PDFs and seed file counts. "
             "Only aggregate matches are exposed. Header mentions in individual provisions or cases "
             "are excluded from whole-Act matches. Hash equality detects exact copies only.",
             "", "|ID|State|Pages|Reason or evidence|", "|---|---|---:|---|"]
    for r in rows:
        lines.append("|{}|{}|{}|{}|".format(r["id"],r["result"],r["pages"],r["reason"] or r["verification"]))
    save(root/"SOURCE_AVAILABILITY_REPORT.md", "\n".join(lines)+"\n")
    policies = dict.fromkeys((r["policy_url"] or r["source_url"],r["usage_restrictions"]) for r in rows)
    save(root/"SOURCE_USAGE_AND_LICENCE_REPORT.md", "# Source terms\n\n"+
         "\n\n".join(f"- {url} — {terms}" for url,terms in policies)+
         "\n\nNo redistribution or training licence inferred. A robots check is an access control check only. "
         "No automated login, CAPTCHA handling or redirects. Preserve source attribution with each excerpt. "
         "The government CDN serves court attachments. Court listings are reference copies. "
         "Check linked material and later corrections against the issuing authority.\n")
    groups = {}
    for row in rows:
        groups.setdefault(row["result"], []).append(row["id"])
    total = sum(r["size_bytes"] or 0 for r in rows)
    publishers = sorted(set(r["source_url"] for r in rows if r["sha256"] and r["local_path"]))
    save(root/"A1_5_SOURCE_COLLECTION_REPORT.md",
         "# A1.5 collection\n\n"+datetime.now(timezone.utc).isoformat()+"\n\n"+
         "\n".join(f"- {k} ({len(v)}) — {', '.join(v)}" for k,v in groups.items())+
         f"\n\nRetained PDF bytes: {total:,}. Failed transfers or validation checks: {len(groups.get('failed', []))}. "
         "No production file automatically qualifies as a verified authority.\n\n## Publishing catalogues\n\n"+
         "\n".join("- "+url for url in publishers)+
         "\n\n## Manual follow-up\n\n"+"\n".join("- "+r["title"]+" — "+r["reason"] for r in pending)+
         f"\n\nFree disk at report time: {shutil.disk_usage(root).free} bytes. Reserve: {RESERVE} bytes.\n\n"
         "See SOURCE_AVAILABILITY_REPORT.md for inventory and DOWNLOAD_FAILURE_REPORT.csv for failures and holds. "
         "A manual hold is not an attempted PDF download. A reused file already matched the saved checksum. "
         "Court references require comparison with India Code, Gazette amendments, commencement and savings before evaluation. "
         "No verified answers were generated. Store independently adjudicated answers in review/ only. "
         "The historical directory separates predecessor laws. Current candidate is a research classification, "
         "not a determination of applicability. The Constitution date denotes adoption. "
         "No amendment cutoff is inferred from a publication or download date.\n")


def collect(row, root, client, hashes, old):
    if row["result"] != "planned":
        return
    name = row["id"]+"_"+str(row["year"])+".pdf"
    folder = root/row["status"]
    folder.mkdir(exist_ok=True)
    target = folder/name
    if target.resolve().parent != folder or folder.resolve().parent != root:
        raise ValueError("unsafe output path")
    if target.exists():
        if (old.get("direct_url") != row["direct_url"] or old.get("sha256") != file_hash(target)
                or old.get("source_url") != row["source_url"]
                or row.get("expected_sha256",old.get("sha256")) != old.get("sha256")
                or old.get("local_path") != str(target)):
            raise ValueError("existing file lacks matching provenance, no overwrite")
        for key in ["sha256","local_path","size_bytes","pages","download_date","verification"]:
            row[key] = old[key]
        row["result"] = "reused"
        return
    cap = min(64, max(1,client.cfg["max_mib"])) * 2**20
    check_space(root,cap)
    data = client.request(row["direct_url"], cap)
    pages = inspect_pdf(data,row)
    sha = digest(data)
    if sha in hashes:
        row.update(result="manual", reason="identical bytes already local, review provenance", sha256=sha)
        return
    check_space(root,len(data))
    with tempfile.NamedTemporaryFile(dir=folder,delete=False) as tmp:
        try:
            tmp.write(data)
            tmp.close()
            if file_hash(Path(tmp.name)) != sha:
                raise OSError("write verification failed")
            os.link(tmp.name,target)
        finally:
            tmp.close()
            Path(tmp.name).unlink(missing_ok=True)
    hashes[sha] = target
    row.update(result="downloaded",sha256=sha,local_path=str(target),size_bytes=len(data),
               pages=pages,download_date=datetime.now(timezone.utc).isoformat(),
               verification="official catalogue and HTTPS host, PDF structure and title checked, edition pending")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config",type=Path,default=HERE/"legal_source_config.json")
    p.add_argument("--output",type=Path)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--dry-run",action="store_true",help="offline proposal only (default)")
    mode.add_argument("--download",action="store_true",help="apply matching prior proposal and resume")
    mode.add_argument("--query",help="find matching judgment links in reviewed public catalogues")
    mode.add_argument("--discover",action="store_true",help="match titles on approved statutory index pages only")
    mode.add_argument("--verify",action="store_true",help="offline verification and report refresh from pinned files")
    args = p.parse_args()
    cfg = json.loads(args.config.read_text(encoding="utf-8-sig"))
    root = Path(args.output or cfg["output_dir"]).resolve()
    if root.is_relative_to(BACKEND.resolve()) or root.is_relative_to((BACKEND.parent/"frontend").resolve()):
        p.error("use separate research storage")
    check_space(root)
    root.mkdir(parents=True,exist_ok=True)
    client = Client(cfg)
    if args.discover:
        pages, found = {}, {}
        for doc in cfg["documents"]:
            page = doc["source_url"]
            if doc["access"] != "reference" or doc["status"]=="judgment" or page==doc["direct_url"]:
                continue
            if host(page)!=host(doc["policy_url"]):
                raise ValueError("unreviewed catalogue")
            if page not in pages:
                if len(pages)>=5:
                    raise ValueError("limit discovery to five reviewed catalogues")
                pages[page] = client.request(page, 2**21)
            found[doc["id"]] = discover(page,pages[page],doc["title"])
        save(root/"STATUTE_CANDIDATES.json",json.dumps(found,indent=2,ensure_ascii=False))
        print("Matching link counts", {k:len(v) for k,v in found.items()})
        return
    if args.query is not None:
        if not norm(args.query):
            p.error("supply a public title or citation")
        found = []
        for cat in cfg["judgment_catalogues"][:3]:
            page = cat["source_url"]
            if cat.get("access") != "reference" or host(page)!=host(cat["policy_url"]):
                continue
            links = discover(page, client.request(page, 2**21),args.query)
            for url,title in list(links.items())[:10]:
                found.append(dict(cat, id="case_"+digest(url.encode())[:12], title=title,
                                  direct_url=url, status="judgment",access="hold",year=None,
                                  act_number_or_citation=None,enactment_or_judgment_date=None,
                                  version="unverified"))
        save(root/"JUDGMENT_CANDIDATES.json",json.dumps(found,indent=2,ensure_ascii=False))
        print(len(found),"candidates. Review catalogue scope and metadata before adding to documents.")
        return
    rows = [prepare(doc) for doc in cfg["documents"]]
    if not 1 <= len(rows) <= 30 or len(set(r["id"] for r in rows)) != len(rows):
        p.error("expected 1 to 30 unique document IDs")
    inventory, hashes = audit(BACKEND,rows)
    print(inventory,flush=True)
    for row in rows:
        if row["result"]=="planned" and any(row[k] for k in ("local_title_matches","local_header_candidates","local_url_matches")):
            row.update(result="manual",reason="possible local duplicate")
        print(row["id"],row["result"],row["local_header_candidates"],flush=True)
    if args.verify:
        previous = json.loads((root/(MANIFEST+".json")).read_text(encoding="utf8"))
        if [r["id"] for r in rows] != [r["id"] for r in previous]:
            p.error("document list changed")
        for row,old in zip(rows,previous):
            if any(row[k]!=old[k] for k in ("title","year","source_url","direct_url","status","access","act_number_or_citation","enactment_or_judgment_date")):
                p.error("document identity changed")
            if old["result"] in ("downloaded","reused"):
                path = root / row["status"] / (row["id"]+"_"+str(row["year"])+".pdf")
                if path.resolve()!=path or str(path)!=old["local_path"] or path.stat().st_size!=old["size_bytes"]:
                    p.error("file path or size mismatch")
                data = path.read_bytes()
                if digest(data)!=old["sha256"] or inspect_pdf(data,row)!=old["pages"]:
                    p.error("file verification failed")
                for k in ("sha256","local_path","size_bytes","pages","download_date","verification","result"):
                    row[k] = old[k]
            elif old["result"]!="manual":
                row.update(result=old["result"],reason=old["reason"])
        reports(root,rows,inventory,False)
        print("Verified",sum(bool(r["local_path"]) for r in rows),"files offline")
        return
    if not args.download:
        reports(root,rows,inventory,True)
        return
    proposal = root/"PROPOSED_MANIFEST.json"
    if not proposal.is_file() or json.loads(proposal.read_text(encoding="utf8")) != rows:
        p.error("run --dry-run first and inspect the proposal")
    previous = root/(MANIFEST+".json")
    known = {r["id"]:r for r in json.loads(previous.read_text(encoding="utf8"))} if previous.exists() else {}
    if set(known)-{r["id"] for r in rows}:
        p.error("preserve prior IDs or use a separate collection directory")
    (root/"review").mkdir(exist_ok=True)
    for f in root.glob("*/*.pdf"):
        if f.parent.name in ("historical_repealed","current_candidate","judgment"):
            hashes[file_hash(f)] = f
    for row in rows:
        try:
            collect(row,root,client,hashes,known.get(row["id"],{}))
        except (OSError,ValueError,RuntimeError,requests.RequestException) as e:
            if isinstance(e, requests.RequestException):
                msg = type(e).__name__ + (f" HTTP {e.response.status_code}" if e.response is not None else "")
            else:
                msg = str(e)[:160]
            row.update(result="failed",reason=msg)
        print(row["id"],row["result"],row["reason"],flush=True)
        known[row["id"]] = row
        save(previous,json.dumps(list(known.values()),indent=2,ensure_ascii=False))
    reports(root,rows,inventory,False)


if __name__ == "__main__":
    main()
