from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.models.legal_document import DocumentCategory
from app.models.user import User
from app.repositories import document_repository
from app.services.private_analysis import analyze_upload


def get_all(db: Session):

    return document_repository.get_all(db)



def get_by_id(
    db: Session,
    doc_id: int
):

    doc = document_repository.get_official_by_id(
        db,
        doc_id
    )


    if not doc:

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )


    return doc




def get_by_category(
    db: Session,
    category: DocumentCategory
):

    return document_repository.get_by_category(
        db,
        category
    )




def count(db: Session):

    return document_repository.count(db)






def upload(
    db: Session,
    file: UploadFile,
    title: str,
    category: str,
    description: str | None,
    citation: str | None,
    year: str | None,
    court: str | None,
    tags: str | None,
    admin: User
):


    return analyze_upload(file, title, category, focus=description)


def delete(
    db: Session,
    doc_id: int
):


    doc = document_repository.get_official_by_id(
        db,
        doc_id
    )


    if not doc:

        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )



    document_repository.delete_document(
        db,
        doc
    )
