from __future__ import annotations

from collections.abc import Iterable
from typing import Optional

import httpx

from polymer_review.config import get_settings
from polymer_review.schemas import PaperRecord


class OpenAlexClient:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.base_url = self.settings.openalex_base_url.rstrip("/")

    def search_works(self, keyword: str, max_results: int) -> list[PaperRecord]:
        response = self._get(
            "/works",
            params={
                "search": keyword,
                "per-page": max_results,
            },
        )
        return [self._to_paper_record(item) for item in response.get("results", [])]

    def get_work(self, work_id: str) -> Optional[PaperRecord]:
        response = self._get(f"/works/{self._short_work_id(work_id)}")
        if not response:
            return None
        return self._to_paper_record(response)

    def get_referenced_work_ids(self, work_id: str, limit: int) -> list[str]:
        response = self._get(f"/works/{self._short_work_id(work_id)}")
        referenced = response.get("referenced_works", [])[:limit]
        return [self._short_work_id(item) for item in referenced]

    def get_citing_works(self, work_id: str, max_results: int) -> list[PaperRecord]:
        response = self._get(
            "/works",
            params={
                "filter": f"cites:{self._short_work_id(work_id)}",
                "per-page": max_results,
            },
        )
        return [self._to_paper_record(item) for item in response.get("results", [])]

    def get_works(self, work_ids: Iterable[str]) -> list[PaperRecord]:
        papers: list[PaperRecord] = []
        for work_id in work_ids:
            paper = self.get_work(work_id)
            if paper is not None:
                papers.append(paper)
        return papers

    def _get(self, path: str, params: Optional[dict] = None) -> dict:
        headers = {"User-Agent": "polymer-review-mvp/0.1"}
        final_params = dict(params or {})
        if self.settings.openalex_mailto:
            final_params["mailto"] = self.settings.openalex_mailto
        with httpx.Client(base_url=self.base_url, timeout=30.0, headers=headers) as client:
            response = client.get(path, params=final_params)
            response.raise_for_status()
            return response.json()

    def _to_paper_record(self, item: dict) -> PaperRecord:
        abstract = self._reconstruct_abstract(item.get("abstract_inverted_index"))
        primary_location = item.get("primary_location") or {}
        source = primary_location.get("source") or {}
        best_oa_location = item.get("best_oa_location") or {}
        authors = [authorship.get("author", {}).get("display_name", "") for authorship in item.get("authorships", [])]
        keywords = [concept.get("display_name", "") for concept in item.get("concepts", [])[:10]]
        source_metadata = {
            "type": item.get("type"),
            "publication_date": item.get("publication_date"),
            "language": item.get("language"),
            "referenced_works_count": len(item.get("referenced_works", [])),
        }
        return PaperRecord(
            external_id=self._short_work_id(item.get("id", "")),
            doi=item.get("doi"),
            title=item.get("title") or "Untitled",
            abstract=abstract,
            publication_year=item.get("publication_year"),
            venue=source.get("display_name"),
            authors=[author for author in authors if author],
            keywords=[keyword for keyword in keywords if keyword],
            cited_by_count=item.get("cited_by_count") or 0,
            is_open_access=bool(primary_location.get("is_oa") or best_oa_location),
            pdf_url=best_oa_location.get("pdf_url") or primary_location.get("pdf_url"),
            source_metadata=source_metadata,
        )

    @staticmethod
    def _short_work_id(work_id: str) -> str:
        if not work_id:
            return ""
        return work_id.rstrip("/").split("/")[-1]

    @staticmethod
    def _reconstruct_abstract(abstract_inverted_index: Optional[dict]) -> Optional[str]:
        if not abstract_inverted_index:
            return None
        positions: dict[int, str] = {}
        for word, occurrences in abstract_inverted_index.items():
            for position in occurrences:
                positions[position] = word
        if not positions:
            return None
        return " ".join(positions[index] for index in sorted(positions))
