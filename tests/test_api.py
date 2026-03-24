from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker

from polymer_review.db import Base, get_db
from polymer_review.main import app
from polymer_review.models import Paper
from polymer_review.services.pdf_parser import ParsedSection


def test_paper_detail_and_upload_pdf(monkeypatch) -> None:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestingSessionLocal() as db:
        paper = Paper(
            external_id="W42",
            title="Uploaded paper",
            abstract="A short abstract",
            full_text_status="not_available",
        )
        db.add(paper)
        db.commit()
        db.refresh(paper)
        paper_id = paper.id

    def fake_parse_pdf(self, pdf_path: str):
        return [
            ParsedSection(
                section_label="results",
                chunk_index=0,
                page_start=4,
                page_end=4,
                content="SEM and FTIR confirm the membrane morphology and conductivity behavior.",
            )
        ]

    monkeypatch.setattr("polymer_review.services.pdf_parser.PdfParsingService.parse_pdf", fake_parse_pdf)

    client = TestClient(app)

    detail_response = client.get(f"/api/v1/papers/{paper_id}")
    assert detail_response.status_code == 200
    assert detail_response.json()["paper"]["title"] == "Uploaded paper"

    upload_response = client.post(
        f"/api/v1/papers/{paper_id}/upload-pdf",
        files={"file": ("sample.pdf", b"%PDF-1.4 sample", "application/pdf")},
    )
    assert upload_response.status_code == 200
    body = upload_response.json()
    assert body["paper"]["full_text_status"] == "parsed"
    assert body["sections"][0]["section_label"] == "results"

    app.dependency_overrides.clear()


def test_llm_provider_list_endpoint() -> None:
    client = TestClient(app)
    response = client.get("/api/v1/llm/providers")
    assert response.status_code == 200
    body = response.json()
    assert "providers" in body
    assert any(provider["id"] == "deepseek" for provider in body["providers"])
