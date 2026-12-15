"""
Dataset loader — fetches legal documents from Indian Kanoon API.
Only imports official API results. Existing records remain available offline.

Updated:
- Generates embeddings for loaded documents.
- Stores embeddings as JSON string.
"""

import json
import os
from pathlib import Path

from loguru import logger
from sqlalchemy.orm import Session

from app.core.config import get_settings

from app.models.legal_document import (
    LegalDocument,
    DocumentCategory
)

from app.repositories import document_repository

from app.services.query_intelligence import TOPICS
from app.services.embedding_service import EmbeddingService
from app.services.multilingual_indexing_service import multilingual_indexing_service


settings = get_settings()


embedding_service = EmbeddingService()


DATASET_ROOT = Path(__file__).parent.parent / "dataset"





def seed_queries():
    """Only explicitly selected subtopics, never a startup crawl."""
    domain = os.getenv("IK_SEED_DOMAIN", "").strip().lower()
    issues = TOPICS.get(domain, ())
    selected = os.getenv("IK_SEED_TOPIC", "").strip().casefold()
    for topic in issues:
        if not selected or topic.casefold() == selected:
            yield topic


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

def load_all(db: Session, background_ml_index: bool = False):
    """Manual seeding uses the same spend, retention and full-text gates as research."""
    from app.services import search_growth, indian_kanoon_service
    from app.services.ik_transport import SourceUnavailable
    if not settings.INDIAN_KANOON_API_TOKEN.strip() or not search_growth.enabled() or not search_growth.bound("IK_IMPORT_LIMIT", 3, 10):
        return
    for query in list(seed_queries())[:search_growth.bound("IK_SEED_QUERIES", 2, 5)]:
        if not search_growth.enabled():
            break
        try:
            hits = indian_kanoon_service.search_judgments(query, report_failure=True)
        except SourceUnavailable:
            logger.warning("Seed search unavailable. Stopping batch.")
            break
        if not search_growth.import_ranked([hit["doc_id"] for hit in hits]):
            break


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