"""Run from backend_fastapi with python -m evaluation.run. Labels never enter retrieval."""
import json
import re
from pathlib import Path
from unittest.mock import patch
import torch
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

torch.set_num_threads(2)
from app.services.semantic_search_service import semantic_search_service as hybrid
from app.services.multilingual_search_service import multilingual_search_service as dense

root = Path(__file__).parent


def evaluate(payload, label):
    rows = payload["results"][:3]
    status = payload.get("status", "found" if rows else "insufficient")
    matches = [i for i, row in enumerate(rows, 1) if re.search(
        label, " ".join(str(row.get(key) or "") for key in ("title", "matched_snippet", "description")), re.I)]
    negative = label in ("clarify", "insufficient")
    return dict(status=status, strategy=payload.get("strategy"), ids=[r["document_id"] for r in rows],
                titles=[r["title"][:90] for r in rows], concepts=payload.get("concepts", []),
                success=(status == label and not rows) if negative else bool(matches),
                first=matches[0] if matches and not negative else None)


if __name__ == "__main__":
    results = []
    with Session(create_engine("sqlite:///file:nyayaai.db?mode=ro&uri=true")) as db:
        for domain, lang, q, label in json.loads((root / "heldout.json").read_text(encoding="utf8")):
            with patch("app.services.multilingual_search_service.understand", return_value=None):
                baseline = dense.search(db, q, official_only=True)
            current = hybrid.retrieve(db, q)
            item = dict(domain=domain, language=lang, query=q, dense=evaluate(baseline, label),
                        adaptive=evaluate(current, label))
            results.append(item)
            print(q, item["dense"]["success"], item["adaptive"]["success"], flush=True)
            (root / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf8")
