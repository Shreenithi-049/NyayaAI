"""
Dataset loader — fetches legal documents from Indian Kanoon API.
Only imports official API results. Existing records remain available offline.

Updated:
- Generates embeddings for loaded documents.
- Stores embeddings as JSON string.
"""

import json
import threading
import time
from pathlib import Path

from loguru import logger
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal

from app.models.legal_document import (
    LegalDocument,
    DocumentCategory
)

from app.repositories import document_repository

from app.services.embedding_service import EmbeddingService
from app.services.multilingual_indexing_service import multilingual_indexing_service


settings = get_settings()


embedding_service = EmbeddingService()


DATASET_ROOT = Path(__file__).parent.parent / "dataset"



_API_QUERIES: list[tuple[str, DocumentCategory]] = [

    (
        "Constitution of India",
        DocumentCategory.ACT
    ),

    (
        "Indian Penal Code",
        DocumentCategory.ACT
    ),

    (
        "Code of Criminal Procedure",
        DocumentCategory.ACT
    ),

    (
        "Information Technology Act",
        DocumentCategory.ACT
    ),

    (
        "Protection of Women from Domestic Violence Act",
        DocumentCategory.ACT
    ),

    (
        "Kesavananda Bharati Supreme Court",
        DocumentCategory.LANDMARK_CASE
    ),

    (
        "Maneka Gandhi Supreme Court",
        DocumentCategory.LANDMARK_CASE
    ),

    (
        "Vishaka v State of Rajasthan",
        DocumentCategory.LANDMARK_CASE
    ),

    (
        "Indira Sawhney Supreme Court reservation",
        DocumentCategory.LANDMARK_CASE
    ),

    (
        "Shreya Singhal Section 66A",
        DocumentCategory.LANDMARK_CASE
    ),

    (
        "Supreme Court judgment criminal appeal 2023",
        DocumentCategory.JUDGMENT
    ),

    (
        "High Court judgment civil dispute 2023",
        DocumentCategory.JUDGMENT
    )

]



_FOLDER_MAP = [

    (
        "acts",
        DocumentCategory.ACT
    ),

    (
        "landmark_cases",
        DocumentCategory.LANDMARK_CASE
    ),

    (
        "judgments",
        DocumentCategory.JUDGMENT
    )

]



# -------------------------------------------------
# MAIN LOADER
# -------------------------------------------------

def _index_doc_ids_background(doc_ids: list[int]) -> None:
    """Index newly loaded dataset documents in a dedicated session without blocking startup."""
    bg_db = SessionLocal()
    try:
        for doc_id in doc_ids:
            try:
                doc = bg_db.get(LegalDocument, doc_id)
                if doc is not None:
                    multilingual_indexing_service.ensure_indexed(bg_db, doc)
            except Exception as exc:
                logger.error("Background ml_index failed for doc_id={}: {}", doc_id, exc)
                try:
                    bg_db.rollback()
                except Exception:
                    pass
    finally:
        bg_db.close()


def load_all(db: Session, background_ml_index: bool = False):

    token = settings.INDIAN_KANOON_API_TOKEN.strip()
    created_ids: list[int] | None = [] if background_ml_index else None

    if not token:
        logger.warning("Indian Kanoon sync skipped. Set INDIAN_KANOON_API_TOKEN to enable imports.")
        return

    total = _load_from_api(db, token, created_ids=created_ids)

    if created_ids:
        thread = threading.Thread(
            target=_index_doc_ids_background,
            args=(list(created_ids),),
            name="dataset-ml-index",
            daemon=True,
        )
        thread.start()
        logger.info(
            "Queued {} new dataset documents for background multilingual indexing",
            len(created_ids),
        )

    logger.info(
        "DatasetLoader finished — {} records inserted",
        total
    )





# -------------------------------------------------
# API LOADER
# -------------------------------------------------

def _load_from_api(
    db: Session,
    token: str,
    created_ids: list[int] | None = None,
):

    import httpx

    total = 0
    headers = {"Authorization": f"Token {token}"}
    with httpx.Client(timeout=15) as client:
        for query, category in _API_QUERIES:
            for attempt in range(2):
                try:
                    response = client.post(
                        "https://api.indiankanoon.org/search/",
                        headers=headers,
                        data={"formInput": query, "pagenum": 0},
                    )
                    response.raise_for_status()
                    break
                except httpx.HTTPStatusError as exc:
                    code = exc.response.status_code
                    if code in (400, 422):
                        logger.warning("Indian Kanoon rejected a seed query (HTTP {}). Skipping it.", code)
                        response = None
                        break
                    reason = f"HTTP {code}"
                    retry = code >= 500 or code == 408
                except httpx.RequestError as exc:
                    reason = f"{type(exc).__name__}: {exc}"
                    retry = True

                if attempt == 0 and retry:
                    time.sleep(1)
                    continue
                logger.warning(
                    "Indian Kanoon sync stopped ({}). Existing documents remain available. "
                    "Check connectivity or API access before the next startup.", reason,
                )
                return total

            if response is None:
                continue
            try:
                payload = response.json()
                results = payload.get("docs") if isinstance(payload, dict) else None
                if not isinstance(results, list):
                    raise ValueError
            except ValueError:
                logger.warning("Indian Kanoon returned an invalid search response. Stopping sync.")
                return total

            for item in results[:3]:
                if not isinstance(item, dict) or not str(item.get("tid", "")).isdigit():
                    continue
                try:
                    total += _upsert_api_doc(db, item, category, created_ids=created_ids)
                except Exception:
                    db.rollback()
                    logger.exception("Failed to store Indian Kanoon document {}", item["tid"])

    return total






def _upsert_api_doc(
    db: Session,
    item: dict,
    category: DocumentCategory,
    created_ids: list[int] | None = None,
):


    if document_repository.exists_by_external_id(db, str(item.get("tid", ""))):
        return 0
    source_file = (
        f"ik_{item.get('tid','')}.json"
    )



    if document_repository.exists_by_source_and_category(

        db,

        source_file,

        category

    ):

        return 0




    title = (
        item.get("title")
        or
        item.get("headline")
        or
        source_file
    )



    description = _strip_html(

        item.get(
            "headline",
            ""
        )

    )



    embedding_text = (

        title

        + " "

        + description

    )



    embedding = embedding_service.embed(

        embedding_text

    )



    doc = LegalDocument(


        title=title,


        source_file=source_file,


        category=category,


        description=description,


        citation=item.get(
            "citation"
        ),


        year=_parse_year(

            item.get(
                "publishdate",
                ""
            )

        ),


        court=item.get(
            "docsource"
        ),


        source=(

            f"https://indiankanoon.org/doc/"
            f"{item.get('tid','')}/"

        ),


        tags=",".join(

            item.get(
                "categories",
                []
            )

        ) or None,


        file_type="API",


        embedding=json.dumps(
            embedding
        )

    )



    saved = document_repository.create_document(

        db,

        doc

    )

    if created_ids is not None:
        created_ids.append(saved.id)
    else:
        multilingual_indexing_service.ensure_indexed(db, saved)


    logger.info(
        "Loaded API document {}",
        title
    )


    return 1






# -------------------------------------------------
# LOCAL DATASET LOADER
# -------------------------------------------------

def _load_from_local(
    db: Session,
    created_ids: list[int] | None = None,
):

    total = 0


    for folder, category in _FOLDER_MAP:


        total += _load_folder(

            db,

            DATASET_ROOT / folder,

            category,

            created_ids=created_ids,

        )


    return total






def _load_folder(
    db: Session,
    folder: Path,
    category: DocumentCategory,
    created_ids: list[int] | None = None,
):


    if not folder.exists():

        logger.warning(
            "Folder missing {}",
            folder
        )

        return 0



    count = 0



    for file in folder.iterdir():


        if not file.is_file():

            continue



        try:


            if document_repository.exists_by_source_and_category(

                db,

                file.name,

                category

            ):

                continue




            if file.suffix == ".json":


                doc = _build_from_json(

                    file,

                    category

                )



            elif file.suffix == ".pdf":


                doc = _build_from_pdf(

                    file.name,

                    category

                )


            else:

                continue




            saved = document_repository.create_document(

                db,

                doc

            )

            if created_ids is not None:
                created_ids.append(saved.id)
            else:
                multilingual_indexing_service.ensure_indexed(db, saved)



            count += 1



            logger.info(

                "Loaded {}",

                file.name

            )



        except Exception as e:


            logger.error(

                "Failed {} : {}",

                file.name,

                e

            )



    return count






# -------------------------------------------------
# BUILD JSON DOCUMENT
# -------------------------------------------------

def _build_from_json(
    file: Path,
    category: DocumentCategory
):


    with open(
        file,
        encoding="utf-8"
    ) as f:


        meta = json.load(f)



    title = (
        meta.get("title")
        or
        file.name
    )



    description = (
        meta.get("description")
        or
        ""
    )



    tags = meta.get(
        "tags"
    ) or []



    judges = meta.get(
        "judges"
    ) or []



    tags_string = ",".join(

        tags + judges

    ) or None



    embedding_text = (

        title

        + " "

        + description

        + " "

        + (tags_string or "")

    )



    embedding = embedding_service.embed(

        embedding_text

    )



    return LegalDocument(


        title=title,


        short_title=meta.get(
            "shortTitle"
        ),


        source_file=file.name,


        category=category,


        description=description,


        citation=meta.get(
            "citation"
        ),


        year=meta.get(
            "year"
        ),


        court=meta.get(
            "court"
        ),


        source=meta.get(
            "source"
        ),


        tags=tags_string,


        file_type="JSON",


        embedding=json.dumps(
            embedding
        )

    )







# -------------------------------------------------
# BUILD PDF DOCUMENT
# -------------------------------------------------

def _build_from_pdf(
    filename: str,
    category: DocumentCategory
):


    title = (

        filename
        .replace(".pdf","")
        .replace("_"," ")
        .replace("-"," ")
        .title()

    )



    embedding = embedding_service.embed(

        title

    )



    return LegalDocument(


        title=title,


        source_file=filename,


        category=category,


        file_type="PDF",


        embedding=json.dumps(

            embedding

        )

    )






# -------------------------------------------------
# HELPERS
# -------------------------------------------------

def _strip_html(text: str):

    import re

    return re.sub(
        r"<[^>]+>",
        "",
        text
    ).strip()





def _parse_year(
    date_str: str
):

    try:

        return int(
            date_str[:4]
        ) if date_str else None


    except:

        return None