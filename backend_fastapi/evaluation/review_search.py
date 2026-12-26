"""Export read-only retrieval observations for independent adjudication."""
import json
from pathlib import Path
from time import perf_counter
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.services.hybrid_search import retrieve

queries = [
    ("Indian Contract Act", "இந்திய ஒப்பந்தச் சட்டம்", "भारतीय संविदा अधिनियम"),
    ("Consumer Protection Act", "நுகர்வோர் பாதுகாப்பு சட்டம்", "उपभोक्ता संरक्षण अधिनियम"),
    ("Kesavananda Bharati", "கேசவானந்த பாரதி", "केशवानंद भारती"),
    ("Section 73 Indian Contract Act 1872", "இந்திய ஒப்பந்தச் சட்டம் 1872 பிரிவு 73", "भारतीय संविदा अधिनियम 1872 धारा 73"),
    ("Article 21 privacy", "உறுப்புரை 21 தனியுரிமை", "अनुच्छेद 21 निजता"),
    ("breach of contract compensation", "ஒப்பந்த மீறல் இழப்பீடு", "अनुबंध उल्लंघन मुआवजा"),
    ("contract", "ஒப்பந்தம்", "अनुबंध"),
    ("XYZ Nonexistent Judgment 2099", "XYZ இல்லாத தீர்ப்பு 2099", "XYZ अस्तित्वहीन निर्णय 2099"),
]
if __name__ == "__main__":
    report = []
    with Session(create_engine("sqlite:///file:nyayaai.db?mode=ro&uri=true")) as db:
        for group, variants in enumerate(queries):
            for language, query in zip(("en","ta","hi"),variants):
                filters = dict(court="Supreme Court",start=1950,end=1980) if group == 6 else {}
                start = perf_counter()
                result = retrieve(db,query,source="local",**filters)
                rows = result["results"]
                report.append(dict(group=group,language=language,query=query,filters=filters,
                    normalized=result["provider_query"],ranked=[r["id"] for r in rows],
                    titles=[r["title"] for r in rows],seconds=round(perf_counter()-start,2),
                    relevant=[],reviewed=False,status=result["status"]))
                Path("../docs/citizen-review-search.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
