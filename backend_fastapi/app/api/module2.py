"""Document reader extension. Authorize before every cache lookup."""
import hashlib
import json
import logging
import threading
from time import monotonic
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from types import SimpleNamespace
from pydantic import BaseModel, Field
from sqlalchemy import Column, String, JSON
from sqlalchemy.orm import Session

from app.core.database import Base, get_db
from app.middleware.auth import get_current_user
from app.models.legal_document import LegalDocument
from app.services import module2 as engine
from app.services.module2_translation import translate_document
from app.services.module2_reading import explanation, respond, short_answer
from app.services.document_display_type import display_document_type
from app.services.legal_document_presentation import document_text
from app.services.translation_service import TranslationUnavailable
from app.api.document_reader import _can_read

router = APIRouter(prefix="/documents", tags=["Document intelligence"])
gate = threading.Lock()
log = logging.getLogger(__name__)


class Analysis(Base):
    __tablename__ = "document_intelligence"
    key = Column(String(64), primary_key=True)
    result = Column(JSON, nullable=False)


class Request(BaseModel):
    language: Literal["en","ta","hi"] = "en"
    question: str | None = Field(None, min_length=1, max_length=500)
    refresh: bool = False
    previous: list[str] = Field(default_factory=list,max_length=5)


class PrivateRequest(Request):
    text: str = Field(min_length=10,max_length=750000)
    title: str = Field(default="",max_length=500)
    category: Literal["ACT","JUDGMENT","LANDMARK_CASE"]
    ocr: bool = False
    incomplete: bool = False


def context(document_id, db, user):
    doc = db.get(LegalDocument, document_id)
    if not doc or not _can_read(doc,user):
        raise HTTPException(404, "Document unavailable")
    text, scope = document_text(doc)
    if not text or doc.extraction_quality in ("failed","poor") or sum(c.isalpha() for c in text)<10:
        raise HTTPException(422, "Insufficient text")
    if len(text)>750000:
        raise HTTPException(413, "Document too large")
    kind = display_document_type(doc.title, doc.category, doc.document_type, doc.court)
    signature = [10, user.id, doc.id, kind, scope, text, doc.extraction_method, doc.detected_language,
                 doc.extraction_status, engine.model_version()]
    key = hashlib.sha256(json.dumps(signature,default=str).encode()).hexdigest()
    return doc,text,kind,scope,key


@router.get("/{document_id}/intelligence")
def status(document_id:int, db:Session=Depends(get_db), user=Depends(get_current_user)):
    *_,key = context(document_id,db,user)
    return {"status":"ready" if db.get(Analysis,key) else "uncached"}


@router.post("/{document_id}/intelligence")
def examine(document_id:int, request:Request, db:Session=Depends(get_db), user=Depends(get_current_user)):
    doc,text,kind,scope,key = context(document_id,db,user)
    return _review(doc,text,kind,scope,key,request,db,user)


@router.post("/intelligence/private")
def private_review(request:PrivateRequest,response:Response,user=Depends(get_current_user)):
    response.headers["Cache-Control"]="no-store"
    if sum(c.isalpha() for c in request.text)<10:
        raise HTTPException(422,"Insufficient text")
    kind = display_document_type(request.title,request.category)
    if kind=="unclassified" and request.category=="JUDGMENT":
        import re
        if re.search(r"\b(judg[e]?ment|in the .*?court|coram|order of the court)\b",request.text[:3000],re.I):
            kind="judgment"
    doc = SimpleNamespace(id=None,case_name=None,citation=None,court=None,detected_language=None,
                          extraction_method="ocr" if request.ocr else "digital",
                          extraction_status="partial" if request.incomplete else "completed")
    return _review(doc,request.text,kind,"document",None,request,None,user)


def _review(doc,text,kind,scope,key,request,db,user):
    document_id = doc.id
    deadline = monotonic()+100
    uid = user.id
    terms = [v for v in [doc.case_name,doc.citation,doc.court] if v]
    terms.extend(dict.fromkeys(m[0] for m in engine.EXHIBIT.finditer(text)))
    def translate(values, language):
        output = []
        for i in range(0,len(values),12):
            if monotonic()>deadline:
                raise HTTPException(504,"Analysis timed out")
            chunk = values[i:i+12]
            active_terms = [term for term in terms if any(term in value for value in chunk)]
            output.extend(translate_document(db.get_bind() if db else None,uid,chunk,language,protected_terms=active_terms))
        return output

    if not gate.acquire(timeout=2):
        raise HTTPException(503,"Busy")
    try:
        record = db.get(Analysis,key) if db else None
        if request.refresh or not record:
            pivot = {}
            if any("\u0900"<=c<="\u097f" or "\u0b80"<=c<="\u0bff" for c in text):
                lines = {f"S{i}":v for i,v in engine.passages(text)}
                pivot = dict(zip(lines,translate(list(lines.values()),"en")))
            try:
                predictor = engine.models(engine.model_version())
            except (OSError,ValueError,ImportError,RuntimeError):
                log.warning("Module 2 checkpoint unavailable")
                predictor = None
            try:
                result = engine.analyze(text,kind,doc.detected_language or "unknown",pivot,predictor,deadline)
            except (RuntimeError, OSError, ValueError, ImportError):
                if not predictor:
                    raise
                log.warning("Module 2 inference failed, using rules")
                result = engine.analyze(text,kind,doc.detected_language or "unknown",pivot,None,deadline)
            for sid,value in pivot.items():
                result["sources"][sid]["pivot"] = value
            result.update(document_id=document_id, scope=scope, method=doc.extraction_method,
                          incomplete=doc.extraction_status=="partial" or scope!="document",
                          role=user.role.value)
            if db:
                db.merge(Analysis(key=key,result=result))
                db.commit()
            log.info("Module 2 analysis complete mode=%s passages=%d",result["mode"],len(result["sources"]))
        else:
            result = record.result
        refs = result["sources"]
        if request.question:
            question = translate([request.question],"en")[0]
            keys,basis = respond(result,question,request.previous)
        else:
            keys = set(k for values in result["sections"].values() for k in values)
            for item in result["evidence"]:
                keys.update(item["sources"])
            keys = sorted(keys,key=lambda k:refs[k]["start"])
        terms.extend(dict.fromkeys(e["text"] for e in result["entities"] if e["type"]!="party" and len(e["text"])<120))
        values = [refs[k]["text"] for k in keys]
        displays = translate(values,request.language) if request.language!="en" or result["pivot"] else values
        sources = {k:{**refs[k],"display":v} for k,v in zip(keys,displays)}
        if request.question:
            brief = short_answer(result,keys,basis)
            if request.language!="en" and brief:
                translations = translate([row["text"] for row in brief],request.language)
                for row,value in zip(brief,translations):
                    row["text"]=value
            return {"matches":sources,"answer":brief,"basis":basis if keys else "unknown","mode":result["mode"]}
        plain = explanation(result)
        if request.language!="en":
            translated = translate([item["text"] for item in plain],request.language)
            for item,value in zip(plain,translated):
                item["text"] = value
        return {**result,"role":user.role.value,"sources":{**refs,**sources},"explanation":plain}
    except TimeoutError:
        raise HTTPException(504,"Analysis timed out") from None
    except TranslationUnavailable:
        raise HTTPException(503,"Translation unavailable") from None
    finally:
        gate.release()
