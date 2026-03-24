from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from polymer_review.db import Base
from polymer_review.models import Paper, PaperSection
from polymer_review.services.extractor import ExtractionService
from polymer_review.services.pdf_parser import PdfParsingService


def test_pdf_parser_splits_sections_from_page_blocks() -> None:
    parser = PdfParsingService()
    sections = parser.parse_page_blocks(
        [
            (
                1,
                "Abstract\nA solid polymer electrolyte was prepared with PEO and LiTFSI.\n"
                "Introduction\nThe challenge is low ionic conductivity.",
            ),
            (
                2,
                "Methods\nFTIR and SEM were used for characterization.\n"
                "Results and Discussion\nThe ionic conductivity reached 0.8 mS/cm.",
            ),
        ]
    )

    labels = [section.section_label for section in sections]
    assert "abstract" in labels
    assert "methods" in labels
    assert "results" in labels


def test_extraction_prefers_full_text_and_normalizes_terms() -> None:
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    SessionLocal = sessionmaker(bind=engine)
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        paper = Paper(
            external_id="W1",
            title="Self-healing solid polymer electrolyte",
            abstract="Short abstract only.",
            cited_by_count=10,
        )
        db.add(paper)
        db.flush()
        db.add_all(
            [
                PaperSection(
                    paper_id=paper.id,
                    section_label="methods",
                    chunk_index=0,
                    page_start=2,
                    page_end=2,
                    content="The membrane was prepared with polyethylene oxide and LiTFSI. FTIR and SEM were used.",
                ),
                PaperSection(
                    paper_id=paper.id,
                    section_label="results",
                    chunk_index=1,
                    page_start=3,
                    page_end=3,
                    content="The ionic conductivity reached 0.8 mS/cm and the self-healing efficiency was 85%. However, long-term stability remains limited.",
                ),
            ]
        )
        db.commit()
        db.refresh(paper)
        db.expire_all()

        service = ExtractionService()
        loaded_paper = db.get(Paper, paper.id)
        payload, extractor_type, _ = service.extract_paper(loaded_paper, keyword="self-healing polymer electrolyte", use_llm=False)

    assert extractor_type == "heuristic"
    assert "FTIR" in payload.normalized_methods
    assert "PEO" in payload.normalized_materials
    assert any(metric for metric in payload.performance_metrics if "0.8" in metric or "85" in metric)
    assert any(span.source == "full_text" for span in payload.evidence_spans)
