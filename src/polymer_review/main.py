from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from polymer_review.db import get_db, init_db
from polymer_review.config import get_settings
from polymer_review.schemas import (
    ExtractionRunRequest,
    ExtractionRunResponse,
    LlmProviderListResponse,
    LlmProviderSchema,
    NetworkExpandRequest,
    NetworkExpandResponse,
    PaperDetailResponse,
    ReviewBuildRequest,
    ReviewBuildResponse,
    SearchRequest,
    SearchResponse,
)
from polymer_review.services.extractor import ExtractionService
from polymer_review.services.ingest import IngestService
from polymer_review.services.llm import LlmGateway
from polymer_review.services.papers import PaperService
from polymer_review.services.review import ReviewService

frontend_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Polymer Review MVP", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/v1/llm/providers", response_model=LlmProviderListResponse)
def list_llm_providers() -> LlmProviderListResponse:
    settings = get_settings()
    gateway = LlmGateway(settings)
    return LlmProviderListResponse(
        default_provider=settings.default_llm_provider,
        providers=[
            LlmProviderSchema(
                id=provider.id,
                label=provider.label,
                enabled=provider.enabled,
                base_url=provider.base_url,
                default_model=provider.default_model,
                models=provider.models,
            )
            for provider in gateway.list_providers()
        ],
    )


@app.post("/api/v1/search", response_model=SearchResponse)
def search_papers(request: SearchRequest, db: Session = Depends(get_db)) -> SearchResponse:
    ingest_service = IngestService()
    papers = ingest_service.search_and_store(db, keyword=request.keyword, max_results=request.max_results)
    db.commit()
    return SearchResponse(
        keyword=request.keyword,
        papers=[PaperService._paper_record_from_model(paper) for paper in papers],
    )


@app.post("/api/v1/network/expand", response_model=NetworkExpandResponse)
def expand_network(request: NetworkExpandRequest, db: Session = Depends(get_db)) -> NetworkExpandResponse:
    ingest_service = IngestService()
    try:
        return ingest_service.expand_network(
            db,
            keyword=request.keyword,
            seed_external_ids=request.seed_external_ids,
            max_seed_papers=request.max_seed_papers,
            max_references_per_seed=request.max_references_per_seed,
            max_citing_per_seed=request.max_citing_per_seed,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@app.post("/api/v1/extractions/run", response_model=ExtractionRunResponse)
def run_extractions(request: ExtractionRunRequest, db: Session = Depends(get_db)) -> ExtractionRunResponse:
    extraction_service = ExtractionService()
    results = extraction_service.run(
        db,
        keyword=request.keyword,
        paper_ids=request.paper_ids,
        max_papers=request.max_papers,
        use_llm=request.use_llm,
        llm_provider=request.llm_provider,
        llm_model=request.llm_model,
    )
    return ExtractionRunResponse(keyword=request.keyword, results=results)


@app.get("/api/v1/papers/{paper_id}", response_model=PaperDetailResponse)
def get_paper_detail(paper_id: int, db: Session = Depends(get_db)) -> PaperDetailResponse:
    paper_service = PaperService()
    detail = paper_service.get_paper_detail(db, paper_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Paper not found.")
    return detail


@app.post("/api/v1/papers/{paper_id}/upload-pdf", response_model=PaperDetailResponse)
async def upload_paper_pdf(
    paper_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> PaperDetailResponse:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    paper_service = PaperService()
    payload = await file.read()
    paper = paper_service.attach_pdf(db, paper_id=paper_id, filename=file.filename, payload=payload)
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found.")

    detail = paper_service.get_paper_detail(db, paper_id)
    if detail is None:
        raise HTTPException(status_code=500, detail="Paper detail could not be loaded after upload.")
    return detail


@app.post("/api/v1/reviews/build", response_model=ReviewBuildResponse)
def build_review(request: ReviewBuildRequest, db: Session = Depends(get_db)) -> ReviewBuildResponse:
    ingest_service = IngestService()
    extraction_service = ExtractionService()
    review_service = ReviewService()

    ingest_service.search_and_store(db, keyword=request.keyword, max_results=request.search_max_results)
    db.commit()
    ingest_service.expand_network(
        db,
        keyword=request.keyword,
        seed_external_ids=None,
        max_seed_papers=request.max_seed_papers,
        max_references_per_seed=request.max_references_per_seed,
        max_citing_per_seed=request.max_citing_per_seed,
    )
    extraction_results = extraction_service.run(
        db,
        keyword=request.keyword,
        paper_ids=None,
        max_papers=request.extraction_paper_limit,
        use_llm=request.use_llm,
        llm_provider=request.llm_provider,
        llm_model=request.llm_model,
    )
    review_run = review_service.build_review(
        db,
        keyword=request.keyword,
        extractions=extraction_results,
        use_llm=request.use_llm,
        llm_provider=request.llm_provider,
        llm_model=request.llm_model,
    )
    return ReviewBuildResponse(
        keyword=request.keyword,
        paper_count=len(extraction_results),
        outline_markdown=review_run.outline_markdown,
        review_markdown=review_run.review_markdown,
        analysis=review_run.analysis_json,
    )


if frontend_dist.exists():
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
