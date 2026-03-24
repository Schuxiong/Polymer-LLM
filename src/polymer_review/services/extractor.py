from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from polymer_review.models import Paper, PaperExtraction
from polymer_review.schemas import EvidenceSnippet, ExtractionPayload, ExtractionResult
from polymer_review.services.llm import LlmGateway
from polymer_review.services.ontology import (
    extract_performance_metrics,
    normalize_materials,
    normalize_methods,
    normalize_polymer_systems,
)

POLYMER_TERMS = [
    "polymer",
    "copolymer",
    "polymer electrolyte",
    "solid polymer electrolyte",
    "electrolyte",
    "hydrogel",
    "membrane",
    "elastomer",
    "composite",
    "nanocomposite",
]

METHOD_TERMS = [
    "ftir",
    "fourier transform infrared spectroscopy",
    "xrd",
    "x-ray diffraction",
    "sem",
    "scanning electron microscopy",
    "tem",
    "transmission electron microscopy",
    "dsc",
    "tga",
    "nmr",
    "rheology",
    "electrochemical impedance spectroscopy",
    "eis",
    "cyclic voltammetry",
    "cv",
    "tensile test",
]

INNOVATION_CUES = ["novel", "first", "improved", "enhanced", "highly", "robust", "efficient", "self-healing"]
LIMITATION_CUES = ["however", "limited", "challenge", "drawback", "suffers", "low", "poor", "future", "remains"]
FABRICATION_CUES = ["prepared", "synthesized", "fabricated", "crosslinked", "cast", "polymerized", "blended"]
RESULT_CUES = ["performance", "conductivity", "strength", "stability", "efficiency", "healing", "cyclability"]


class ExtractionService:
    def __init__(self) -> None:
        self.gateway = LlmGateway()

    def run(
        self,
        db: Session,
        keyword: str,
        paper_ids: Optional[list[int]],
        max_papers: int,
        use_llm: bool,
        llm_provider: Optional[str] = None,
        llm_model: Optional[str] = None,
    ) -> list[ExtractionResult]:
        papers = self._select_papers(db, paper_ids=paper_ids, keyword=keyword, max_papers=max_papers)
        results: list[ExtractionResult] = []

        for paper in papers:
            payload, extractor_type, model_name = self.extract_paper(
                paper,
                keyword=keyword,
                use_llm=use_llm,
                llm_provider=llm_provider,
                llm_model=llm_model,
            )
            db.add(
                PaperExtraction(
                    paper_id=paper.id,
                    keyword=keyword,
                    extractor_type=extractor_type,
                    model_name=model_name,
                    extraction_json=payload.model_dump(),
                )
            )
            results.append(
                ExtractionResult(
                    paper_id=paper.id,
                    title=paper.title,
                    extractor_type=extractor_type,
                    model_name=model_name,
                    extraction=payload,
                )
            )
        db.commit()
        return results

    def extract_paper(
        self,
        paper: Paper,
        keyword: str,
        use_llm: bool,
        llm_provider: Optional[str] = None,
        llm_model: Optional[str] = None,
    ) -> Tuple[ExtractionPayload, str, Optional[str]]:
        context = self._build_context(paper)
        if use_llm:
            try:
                payload, resolved_model = self._extract_with_llm(paper, keyword, context, llm_provider, llm_model)
                return self._normalize_payload(payload), "llm", resolved_model
            except Exception:
                pass
        return self._extract_heuristically(paper, keyword, context), "heuristic", None

    def _extract_with_llm(
        self,
        paper: Paper,
        keyword: str,
        context: str,
        llm_provider: Optional[str],
        llm_model: Optional[str],
    ) -> tuple[ExtractionPayload, str]:
        provider, resolved_model = self.gateway.resolve_provider(llm_provider, llm_model)
        payload = self.gateway.chat_json(
            provider_id=provider.id,
            model_name=resolved_model,
            system_prompt=(
                "你是聚合物文献信息抽取系统。请严格依据输入文本抽取结构化字段。"
                "优先使用全文 section，不要编造不存在的实验结果。"
            ),
            user_prompt=(
                "请输出一个 JSON 对象，字段必须与目标 schema 对齐。\n\n"
                f"关键词：{keyword}\n\n"
                f"标题：{paper.title}\n\n"
                f"上下文：\n{context}\n\n"
                "需要包含 research_problem, polymer_system, normalized_polymer_system, "
                "materials_components, normalized_materials, synthesis_or_fabrication, "
                "characterization_methods, normalized_methods, key_results, performance_metrics, "
                "innovation, limitations, future_work, evidence_spans。"
                "evidence_spans 中每项包含 section, quote, page, source。"
            ),
        )
        return ExtractionPayload.model_validate(payload), resolved_model

    def _extract_heuristically(self, paper: Paper, keyword: str, context: str) -> ExtractionPayload:
        title = paper.title or ""
        abstract = paper.abstract or ""
        sentences = self._split_sentences(context)

        polymer_hits = self._find_terms(context, POLYMER_TERMS)
        method_hits = self._find_terms(context, METHOD_TERMS)
        innovation = [sentence for sentence in sentences if self._contains_any(sentence, INNOVATION_CUES)][:4]
        limitations = [sentence for sentence in sentences if self._contains_any(sentence, LIMITATION_CUES)][:4]
        results = [sentence for sentence in sentences if self._contains_any(sentence, RESULT_CUES)][:5]
        fabrication = [sentence for sentence in sentences if self._contains_any(sentence, FABRICATION_CUES)][:4]
        future_work = [sentence for sentence in sentences if "future" in sentence.lower() or "remaining challenge" in sentence.lower()][:3]
        research_problem = sentences[0] if sentences else (abstract or title or keyword)
        materials = self._extract_material_candidates(context)[:8]
        evidence_spans = self._extract_evidence_spans(paper, sentences)
        performance_metrics = extract_performance_metrics(context)

        payload = ExtractionPayload(
            research_problem=research_problem,
            polymer_system=polymer_hits[:6],
            normalized_polymer_system=normalize_polymer_systems(polymer_hits[:6]),
            materials_components=materials,
            normalized_materials=normalize_materials(materials),
            synthesis_or_fabrication=fabrication,
            characterization_methods=method_hits[:8],
            normalized_methods=normalize_methods(method_hits[:8]),
            key_results=(results or sentences[1:5])[:5],
            performance_metrics=performance_metrics[:8],
            innovation=(innovation or sentences[:2])[:4],
            limitations=limitations,
            future_work=future_work,
            evidence_spans=evidence_spans,
        )
        return self._normalize_payload(payload)

    def _normalize_payload(self, payload: ExtractionPayload) -> ExtractionPayload:
        payload.normalized_polymer_system = normalize_polymer_systems(payload.normalized_polymer_system or payload.polymer_system)
        payload.normalized_materials = normalize_materials(payload.normalized_materials or payload.materials_components)
        payload.normalized_methods = normalize_methods(payload.normalized_methods or payload.characterization_methods)
        if not payload.performance_metrics:
            evidence_text = " ".join(span.quote for span in payload.evidence_spans)
            payload.performance_metrics = extract_performance_metrics(" ".join(payload.key_results + payload.innovation + [evidence_text]))
        return payload

    def _select_papers(self, db: Session, paper_ids: Optional[list[int]], keyword: str, max_papers: int) -> list[Paper]:
        statement = select(Paper).options(selectinload(Paper.sections)).order_by(Paper.cited_by_count.desc())
        if paper_ids:
            statement = statement.where(Paper.id.in_(paper_ids))
            return db.scalars(statement).all()

        keyword_tokens = [token.strip().lower() for token in keyword.split() if token.strip()]
        papers = db.scalars(statement).all()
        ranked = sorted(
            papers,
            key=lambda paper: self._keyword_score(paper, keyword_tokens),
            reverse=True,
        )
        return ranked[:max_papers]

    def _keyword_score(self, paper: Paper, keyword_tokens: list[str]) -> int:
        section_text = " ".join(section.content for section in getattr(paper, "sections", []))
        haystack = f"{paper.title} {paper.abstract or ''} {section_text}".lower()
        score = sum(token in haystack for token in keyword_tokens) * 12
        score += 20 if getattr(paper, "sections", []) else 0
        return score + (paper.cited_by_count or 0)

    def _build_context(self, paper: Paper) -> str:
        if paper.sections:
            blocks = []
            for section in sorted(paper.sections, key=lambda item: item.chunk_index):
                blocks.append(
                    f"[section={section.section_label};page_start={section.page_start};page_end={section.page_end}]\n{section.content}"
                )
            return "\n\n".join(blocks)
        return f"[section=abstract]\n{paper.abstract or 'No abstract available.'}"

    def _extract_evidence_spans(self, paper: Paper, sentences: list[str]) -> list[EvidenceSnippet]:
        evidence: list[EvidenceSnippet] = []
        if paper.sections:
            for section in sorted(paper.sections, key=lambda item: item.chunk_index)[:4]:
                quote = self._first_sentence(section.content)
                if not quote:
                    continue
                evidence.append(
                    EvidenceSnippet(
                        section=section.section_label,
                        quote=quote[:500],
                        page=section.page_start,
                        source="full_text",
                    )
                )
        else:
            for sentence in sentences[:4]:
                evidence.append(
                    EvidenceSnippet(
                        section="abstract",
                        quote=sentence[:500],
                        page=None,
                        source="abstract",
                    )
                )
        return evidence

    @staticmethod
    def _split_sentences(text: str) -> list[str]:
        return [sentence.strip() for sentence in re.split(r"(?<=[.!?])\s+|\n+", text) if sentence.strip()]

    @staticmethod
    def _find_terms(text: str, terms: Iterable[str]) -> list[str]:
        lowered = text.lower()
        found: list[str] = []
        for term in terms:
            if term in lowered and term not in found:
                found.append(term)
        return found

    @staticmethod
    def _contains_any(text: str, cues: Iterable[str]) -> bool:
        lowered = text.lower()
        return any(cue in lowered for cue in cues)

    @staticmethod
    def _extract_material_candidates(text: str) -> list[str]:
        patterns = [
            r"\bpoly\([^)]+\)",
            r"\bpolyethylene oxide\b",
            r"\bpolyethylene glycol\b",
            r"\bpoly\(vinyl alcohol\)\b",
            r"\bpoly\(vinylidene fluoride\)\b",
            r"\bPEO\b",
            r"\bPVA\b",
            r"\bPEG\b",
            r"\bPVDF\b",
            r"\bLiTFSI\b",
            r"\bLi[A-Z][A-Za-z0-9]+\b",
            r"\bgraphene oxide\b",
            r"\bsilica\b",
            r"\bnanoparticle[s]?\b",
        ]
        matches: list[str] = []
        for pattern in patterns:
            matches.extend(re.findall(pattern, text, flags=re.IGNORECASE))
        deduped: list[str] = []
        for match in matches:
            candidate = match.strip()
            if candidate and candidate not in deduped:
                deduped.append(candidate)
        return deduped

    @staticmethod
    def _first_sentence(text: str) -> str:
        sentences = [sentence.strip() for sentence in re.split(r"(?<=[.!?])\s+", text) if sentence.strip()]
        return sentences[0] if sentences else text.strip()[:300]
