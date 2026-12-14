"""Read only the public Dattam Labs judgment buckets. Never accept upload paths."""
from datetime import datetime
from hashlib import sha256
from io import BytesIO
import re
import time
from urllib.parse import quote
from xml.etree import ElementTree

import httpx


def root(court):
    if court not in ("supreme", "high"):
        raise ValueError("Unknown dataset")
    return f"https://indian-{court}-court-judgments.s3.ap-south-1.amazonaws.com/"


def fetch(client, url, params=None, limit=32 << 20):
    for attempt in range(3):
        try:
            with client.stream("GET", url, params=params) as response:
                response.raise_for_status()
                data = BytesIO()
                for block in response.iter_bytes(65536):
                    if data.tell() + len(block) > limit:
                        raise ValueError("Object exceeds download limit")
                    data.write(block)
                return data.getvalue()
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code < 500 or attempt == 2:
                raise
        except httpx.TransportError:
            if attempt == 2:
                raise
        time.sleep(2 ** attempt)


def partitions(client, court, year, code=None):
    prefix = f"metadata/parquet/year={year}/"
    if code:
        if court != "high" or not re.fullmatch(r"[0-9]+_[0-9]+", code):
            raise ValueError("Invalid High Court code")
        prefix += f"court={code}/"
    params = {"list-type": 2, "prefix": prefix}
    while True:
        listing = ElementTree.fromstring(fetch(client, root(court), params))
        for item in listing.findall("{*}Contents"):
            path = item.findtext("{*}Key")
            if path.startswith(prefix) and path.endswith("/metadata.parquet"):
                yield path
        if listing.findtext("{*}IsTruncated") != "true":
            break
        token = listing.findtext("{*}NextContinuationToken")
        if not token or token == params.get("continuation-token"):
            raise ValueError("Missing pagination cursor")
        params["continuation-token"] = token


def candidate(court, partition, row):
    folder = partition.replace("metadata/parquet/", "data/pdf/").rsplit("/", 1)[0]
    title = " ".join((row.get("title") or "").split())
    if not title or not row.get("decision_date") or not row.get("court"):
        return
    if court == "supreme":
        path = str(row.get("path") or "")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", path):
            return
        name = path + "_EN.pdf"
        folder += "/english"
        date = datetime.strptime(str(row["decision_date"])[:10], "%d-%m-%Y").date()
        identity = row.get("case_id") or path
    else:
        name = str(row.get("pdf_link") or "").split("/")[-1]
        if not re.fullmatch(r"[A-Za-z0-9_.-]+\.pdf", name, re.I):
            return
        match = re.search(r"_(\d+)_(\d{4}-\d\d-\d\d)\.pdf$", name)
        date = datetime.fromisoformat(str(row["decision_date"])[:10]).date()
        if match and match[2] != date.isoformat():
            return
        identity = f"{row['cnr']}|{date}|{match[1]}" if match and row.get("cnr") else name
    url = root(court) + quote(folder + "/" + name, safe="/=_-.")
    return dict(key="open_" + court + "_" + sha256(str(identity).encode()).hexdigest() + ".pdf",
                url=url, title=title, date=date.isoformat(), court=row.get("court") or "",
                citation=row.get("citation") or row.get("case_id"), dataset=court)


def high_courts(client, year):
    codes = set()
    for path in partitions(client, "high", year):
        match = re.search(r"/court=([0-9]+_[0-9]+)/", path)
        if match:
            codes.add(match[1])
    return sorted(codes)


def records(client, court, year, code=None):
    import pyarrow.parquet as pq
    for partition in partitions(client, court, year, code):
        data = fetch(client, root(court) + partition, limit=256 << 20)
        table = pq.ParquetFile(BytesIO(data))
        columns = set(table.schema.names) & {"title","court","case_id","cnr","citation","path",
                                            "pdf_link","decision_date","pdf_exists"}
        for batch in table.iter_batches(batch_size=512, columns=list(columns)):
            candidates = []
            for row in batch.to_pylist():
                try:
                    record = candidate(court, partition, row)
                except (ValueError, TypeError, KeyError):
                    continue
                if record:
                    pages = re.search(r"_(\d+)_(\d+)_EN.pdf$", record["url"])
                    size = int(pages[2]) - int(pages[1]) if pages else 0
                    candidates.append((row.get("pdf_exists") is False, size, record))
            for _, _, record in sorted(candidates, key=lambda item: item[:2]):
                yield record


def read_pdf(data):
    import fitz
    if not data.startswith(b"%PDF-"):
        raise ValueError("Invalid PDF")
    with fitz.open(stream=data, filetype="pdf") as pdf:
        if pdf.needs_pass or not 0 < len(pdf) <= 1000:
            raise ValueError("Unreadable PDF")
        pages = [page.get_text() for page in pdf]
    text = "\n".join(pages).strip()
    if len(text) < 300 or sum(c.isalpha() for c in text) < len(text)*.4 or text.count("\ufffd") > len(text)*.01:
        raise ValueError("Needs OCR or review")
    return text


def available_years(client, court):
    params = {"list-type": 2, "prefix": "metadata/parquet/", "delimiter": "/"}
    listing = ElementTree.fromstring(fetch(client, root(court), params))
    if listing.findtext("{*}IsTruncated") == "true":
        raise ValueError("Incomplete year listing")
    for item in listing.findall("{*}CommonPrefixes"):
        match = re.fullmatch(r"metadata/parquet/year=([0-9]{4})/", item.findtext("{*}Prefix") or "")
        if match and 1800 <= int(match[1]) <= datetime.now().year:
            yield int(match[1])
