from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from polymer_review.db import Base


class Paper(Base):
    __tablename__ = "papers"

    id: Mapped[int] = mapped_column(primary_key=True)
    external_id: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    doi: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    title: Mapped[str] = mapped_column(Text)
    abstract: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    publication_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    venue: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    authors: Mapped[list[str]] = mapped_column(JSON, default=list)
    keywords: Mapped[list[str]] = mapped_column(JSON, default=list)
    cited_by_count: Mapped[int] = mapped_column(Integer, default=0)
    is_open_access: Mapped[bool] = mapped_column(Boolean, default=False)
    pdf_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    local_pdf_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    full_text_status: Mapped[str] = mapped_column(String(50), default="not_available")
    source_metadata: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    extractions: Mapped[list["PaperExtraction"]] = relationship(back_populates="paper", cascade="all, delete-orphan")
    sections: Mapped[list["PaperSection"]] = relationship(back_populates="paper", cascade="all, delete-orphan")
    outgoing_citations: Mapped[list["CitationEdge"]] = relationship(
        back_populates="citing_paper",
        cascade="all, delete-orphan",
        foreign_keys="CitationEdge.citing_paper_id",
    )


class CitationEdge(Base):
    __tablename__ = "citation_edges"
    __table_args__ = (
        UniqueConstraint("citing_paper_id", "cited_external_id", name="uq_citation_edge"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    citing_paper_id: Mapped[int] = mapped_column(ForeignKey("papers.id"), index=True)
    cited_external_id: Mapped[str] = mapped_column(String(255), index=True)
    cited_paper_id: Mapped[Optional[int]] = mapped_column(ForeignKey("papers.id"), nullable=True, index=True)
    relation_type: Mapped[str] = mapped_column(String(50), default="references")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    citing_paper: Mapped[Paper] = relationship(foreign_keys=[citing_paper_id], back_populates="outgoing_citations")


class PaperExtraction(Base):
    __tablename__ = "paper_extractions"

    id: Mapped[int] = mapped_column(primary_key=True)
    paper_id: Mapped[int] = mapped_column(ForeignKey("papers.id"), index=True)
    keyword: Mapped[str] = mapped_column(String(255), index=True)
    extractor_type: Mapped[str] = mapped_column(String(50), default="heuristic")
    model_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    extraction_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    paper: Mapped[Paper] = relationship(back_populates="extractions")


class PaperSection(Base):
    __tablename__ = "paper_sections"

    id: Mapped[int] = mapped_column(primary_key=True)
    paper_id: Mapped[int] = mapped_column(ForeignKey("papers.id"), index=True)
    section_label: Mapped[str] = mapped_column(String(255), default="body")
    chunk_index: Mapped[int] = mapped_column(Integer, default=0)
    page_start: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    page_end: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    paper: Mapped[Paper] = relationship(back_populates="sections")


class ReviewRun(Base):
    __tablename__ = "review_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    keyword: Mapped[str] = mapped_column(String(255), index=True)
    outline_markdown: Mapped[str] = mapped_column(Text)
    review_markdown: Mapped[str] = mapped_column(Text)
    analysis_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
