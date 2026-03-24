from __future__ import annotations

from typing import Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from polymer_review.clients.openalex import OpenAlexClient
from polymer_review.models import CitationEdge, Paper
from polymer_review.schemas import NetworkExpandResponse, PaperRecord


class IngestService:
    def __init__(self, client: Optional[OpenAlexClient] = None) -> None:
        self.client = client or OpenAlexClient()

    def search_and_store(self, db: Session, keyword: str, max_results: int) -> list[Paper]:
        records = self.client.search_works(keyword=keyword, max_results=max_results)
        return [self.upsert_paper(db, record)[0] for record in records]

    def expand_network(
        self,
        db: Session,
        keyword: Optional[str],
        seed_external_ids: Optional[list[str]],
        max_seed_papers: int,
        max_references_per_seed: int,
        max_citing_per_seed: int,
    ) -> NetworkExpandResponse:
        seeds = self._resolve_seed_papers(db, keyword, seed_external_ids, max_seed_papers)
        new_papers = 0
        edge_count = 0

        for seed in seeds:
            referenced_ids = self.client.get_referenced_work_ids(seed.external_id, limit=max_references_per_seed)
            for record in self.client.get_works(referenced_ids):
                paper, created = self.upsert_paper(db, record)
                if created:
                    new_papers += 1
                edge_count += self._upsert_citation_edge(
                    db,
                    citing_paper_id=seed.id,
                    cited_external_id=record.external_id,
                    cited_paper_id=paper.id,
                    relation_type="references",
                )

            for record in self.client.get_citing_works(seed.external_id, max_results=max_citing_per_seed):
                citing_paper, created = self.upsert_paper(db, record)
                if created:
                    new_papers += 1
                edge_count += self._upsert_citation_edge(
                    db,
                    citing_paper_id=citing_paper.id,
                    cited_external_id=seed.external_id,
                    cited_paper_id=seed.id,
                    relation_type="cites",
                )

        db.commit()
        return NetworkExpandResponse(
            seed_count=len(seeds),
            new_papers=new_papers,
            citation_edges=edge_count,
            seed_external_ids=[paper.external_id for paper in seeds],
        )

    def upsert_paper(self, db: Session, record: PaperRecord) -> Tuple[Paper, bool]:
        paper = db.scalar(select(Paper).where(Paper.external_id == record.external_id))
        created = False
        if paper is None:
            paper = Paper(external_id=record.external_id, title=record.title)
            db.add(paper)
            db.flush()
            created = True

        paper.doi = record.doi
        paper.title = record.title
        paper.abstract = record.abstract
        paper.publication_year = record.publication_year
        paper.venue = record.venue
        paper.authors = record.authors
        paper.keywords = record.keywords
        paper.cited_by_count = record.cited_by_count
        paper.is_open_access = record.is_open_access
        paper.pdf_url = record.pdf_url
        paper.source_metadata = record.source_metadata
        db.flush()
        return paper, created

    def _resolve_seed_papers(
        self,
        db: Session,
        keyword: Optional[str],
        seed_external_ids: Optional[list[str]],
        max_seed_papers: int,
    ) -> list[Paper]:
        if seed_external_ids:
            papers = db.scalars(select(Paper).where(Paper.external_id.in_(seed_external_ids))).all()
            missing_ids = set(seed_external_ids) - {paper.external_id for paper in papers}
            if missing_ids:
                for record in self.client.get_works(missing_ids):
                    papers.append(self.upsert_paper(db, record)[0])
                db.commit()
            return papers[:max_seed_papers]

        if not keyword:
            raise ValueError("Either keyword or seed_external_ids must be provided.")
        papers = self.search_and_store(db, keyword, max_seed_papers)
        db.commit()
        return papers

    def _upsert_citation_edge(
        self,
        db: Session,
        citing_paper_id: int,
        cited_external_id: str,
        cited_paper_id: Optional[int],
        relation_type: str,
    ) -> int:
        edge = db.scalar(
            select(CitationEdge).where(
                CitationEdge.citing_paper_id == citing_paper_id,
                CitationEdge.cited_external_id == cited_external_id,
            )
        )
        if edge is not None:
            return 0
        db.add(
            CitationEdge(
                citing_paper_id=citing_paper_id,
                cited_external_id=cited_external_id,
                cited_paper_id=cited_paper_id,
                relation_type=relation_type,
            )
        )
        db.flush()
        return 1
