"""Bounded diagnostic with public questions. Never save advocate names or tokens."""
from time import perf_counter
import json
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.services.ecourts_service import ECourtsService, get_settings
from app.services.citizen_chat_service import answer_turn
from app.schemas.citizen_chat import CitizenChatRequest

report = []
def record(**item):
    report.append(item)
    Path("../docs/citizen-recheck.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")

if __name__ == "__main__":
    service = ECourtsService()
    service.max_aggregation_pages = 1
    for lang, issue in zip(("en","hi","ta"),("property partition","संपत्ति विभाजन","சொத்து பாகப்பிரிவு")):
        start = perf_counter()
        try:
            params = service._normalize_params(dict(legal_issue=issue))
            result = service.search_cases(dict(legal_issue=issue,locale=lang))
            record(lang=lang,issue=issue,checked=result.get("checkedCases"),appearances=len(result.get("appearances",[])),
                   verified=len(result["results"]),seconds=perf_counter()-start)
        except Exception as exc:
            record(lang=lang,issue=issue,error=type(exc).__name__)
    with Session(create_engine("sqlite:///file:nyayaai.db?mode=ro&uri=true")) as db:
        for lang, questions in {"en":["My employer has not paid me for three months. What can I do?","Which evidence should I keep?"],
            "ta":["மூன்று மாதங்களாக எனக்கு சம்பளம் வரவில்லை. என்ன செய்யலாம்?","எந்த ஆதாரங்களை வைக்க வேண்டும்?"],
            "hi":["तीन महीने से वेतन नहीं मिला। क्या करूँ?","कौन से सबूत रखूँ?"]}.items():
            if lang != "hi": continue
            history = []
            for question in questions:
                start = perf_counter()
                try:
                    result = answer_turn(db,CitizenChatRequest(question=question,history=history,locale=lang,response_language=lang))
                    text = "\n".join(p.text for p in result.paragraphs)
                    record(lang=lang,question=question,text=text,status=result.status,sources=len(result.sources),seconds=perf_counter()-start)
                    history.extend([dict(role="user",content=question),dict(role="assistant",content=text[:1500])])
                except Exception as exc:
                    record(lang=lang,question=question,error=type(exc).__name__)
                    break
