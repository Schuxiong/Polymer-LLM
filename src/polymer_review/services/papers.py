from __future__ import annotations

from pathlib import Path
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from polymer_review.models import Paper, PaperExtraction, PaperSection
from polymer_review.schemas import PaperDetailResponse, PaperRecord, PaperSectionResponse
from polymer_review.services.pdf_parser import PdfParsingService


class PaperService:
    def __init__(self, parser: Optional[PdfParsingService] = None) -> None:
        self.parser = parser or PdfParsingService()

    def get_paper_detail(self, db: Session, paper_id: int) -> Optional[PaperDetailResponse]:
        paper = db.scalar(
            select(Paper)
            .options(selectinload(Paper.sections), selectinload(Paper.extractions))
            .where(Paper.id == paper_id)
        )
        if paper is None:
            return None

        latest_extraction = None
        if paper.extractions:
            latest = sorted(paper.extractions, key=lambda item: item.created_at, reverse=True)[0]
            latest_extraction = latest.extraction_json

        return PaperDetailResponse(
            paper=self._paper_record_from_model(paper),
            sections=[
                PaperSectionResponse(
                    id=section.id,
                    section_label=section.section_label,
                    chunk_index=section.chunk_index,
                    page_start=section.page_start,
                    page_end=section.page_end,
                    content=section.content,
                )
                for section in sorted(paper.sections, key=lambda item: item.chunk_index)
            ],
            latest_extraction=latest_extraction,
        )

    def attach_pdf(self, db: Session, paper_id: int, filename: str, payload: bytes) -> Optional[Paper]:
        paper = db.get(Paper, paper_id)
        if paper is None:
            return None

        safe_name = Path(filename).name or f"paper-{paper_id}.pdf"
        stored_path = self.parser.save_upload("data/uploads", f"{paper_id}-{safe_name}", payload)
        sections = self.parser.parse_pdf(stored_path)

        db.query(PaperSection).filter(PaperSection.paper_id == paper.id).delete()
        for section in sections:
            db.add(
                PaperSection(
                    paper_id=paper.id,
                    section_label=section.section_label,
                    chunk_index=section.chunk_index,
                    page_start=section.page_start,
                    page_end=section.page_end,
                    content=section.content,
                )
            )

        paper.local_pdf_path = stored_path
        paper.full_text_status = "parsed" if sections else "uploaded"
        db.commit()
        db.refresh(paper)
        return paper

    @staticmethod
    def _paper_record_from_model(paper: Paper) -> PaperRecord:
        return PaperRecord(
            id=paper.id,
            external_id=paper.external_id,
            doi=paper.doi,
            title=paper.title,
            abstract=paper.abstract,
            publication_year=paper.publication_year,
            venue=paper.venue,
            authors=paper.authors,
            keywords=paper.keywords,
            cited_by_count=paper.cited_by_count,
            is_open_access=paper.is_open_access,
            pdf_url=paper.pdf_url,
            local_pdf_path=paper.local_pdf_path,
            full_text_status=paper.full_text_status,
            source_metadata=paper.source_metadata,
        )
