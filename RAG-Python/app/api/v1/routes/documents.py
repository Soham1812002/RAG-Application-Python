"""API endpoints for document ingestion and knowledge base management."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile, status

from app.api.deps import get_ingestion_service
from app.schemas.document import DocumentCreate, DocumentList, DocumentRead
from app.services.extractor import FileExtractor
from app.services.ingestion import IngestionService

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post(
    "",
    response_model=DocumentRead,
    status_code=status.HTTP_201_CREATED,
    summary="Ingest a document into the knowledge base (JSON)",
)
async def ingest_document(
    payload: DocumentCreate,
    request: Request,
    response: Response,
    service: Annotated[IngestionService, Depends(get_ingestion_service)],
) -> DocumentRead:
    doc = await service.ingest_document(payload)
    response.headers["Location"] = str(request.url_for("get_document", document_id=doc.id))
    return doc


@router.post(
    "/upload",
    response_model=DocumentRead,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and ingest a document file (.pdf, .txt, .md)",
)
async def upload_document(
    file: Annotated[UploadFile, File(description="File to upload (.pdf, .txt, .md)")],
    request: Request,
    response: Response,
    service: Annotated[IngestionService, Depends(get_ingestion_service)],
    title: Annotated[str | None, Form(description="Optional custom title")] = None,
) -> DocumentRead:
    content = await FileExtractor.extract_text(file)
    doc_title = title.strip() if title and title.strip() else (file.filename or "uploaded-document")

    payload = DocumentCreate(
        title=doc_title,
        content=content,
        source=f"upload:{file.filename}",
        metadata={"filename": file.filename, "content_type": file.content_type},
    )
    doc = await service.ingest_document(payload)
    response.headers["Location"] = str(request.url_for("get_document", document_id=doc.id))
    return doc


@router.get("", response_model=DocumentList, summary="List ingested documents")
async def list_documents(
    service: Annotated[IngestionService, Depends(get_ingestion_service)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> DocumentList:
    return await service.list_documents(limit=limit, offset=offset)


@router.get("/{document_id}", response_model=DocumentRead, summary="Get document details")
async def get_document(
    document_id: int,
    service: Annotated[IngestionService, Depends(get_ingestion_service)],
) -> DocumentRead:
    return await service.get_document(document_id)


@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a document and its vector chunks",
)
async def delete_document(
    document_id: int,
    service: Annotated[IngestionService, Depends(get_ingestion_service)],
) -> Response:
    await service.delete_document(document_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
