from __future__ import annotations

from collections import Counter

from sqlalchemy.orm import Session

from polymer_review.models import ReviewRun
from polymer_review.schemas import ExtractionResult
from polymer_review.services.llm import LlmGateway


class ReviewService:
    def __init__(self) -> None:
        self.gateway = LlmGateway()

    def build_review(
        self,
        db: Session,
        keyword: str,
        extractions: list[ExtractionResult],
        use_llm: bool,
        llm_provider: str | None = None,
        llm_model: str | None = None,
    ) -> ReviewRun:
        analysis = self._analyze(extractions)
        outline = self._build_outline(
            keyword,
            analysis,
            extractions,
            use_llm=use_llm,
            llm_provider=llm_provider,
            llm_model=llm_model,
        )
        review = self._build_review_markdown(
            keyword,
            extractions,
            analysis,
            outline,
            use_llm=use_llm,
            llm_provider=llm_provider,
            llm_model=llm_model,
        )

        review_run = ReviewRun(
            keyword=keyword,
            outline_markdown=outline,
            review_markdown=review,
            analysis_json=analysis,
        )
        db.add(review_run)
        db.commit()
        db.refresh(review_run)
        return review_run

    def _analyze(self, extractions: list[ExtractionResult]) -> dict:
        method_counter: Counter[str] = Counter()
        innovation_counter: Counter[str] = Counter()
        limitation_counter: Counter[str] = Counter()
        polymer_counter: Counter[str] = Counter()
        material_counter: Counter[str] = Counter()
        metric_counter: Counter[str] = Counter()
        method_material_pairs: Counter[str] = Counter()
        source_counter: Counter[str] = Counter()
        section_counter: Counter[str] = Counter()

        for result in extractions:
            payload = result.extraction
            methods = payload.normalized_methods or payload.characterization_methods
            polymers = payload.normalized_polymer_system or payload.polymer_system
            materials = payload.normalized_materials or payload.materials_components
            method_counter.update(methods)
            innovation_counter.update(payload.innovation)
            limitation_counter.update(payload.limitations)
            polymer_counter.update(polymers)
            material_counter.update(materials)
            metric_counter.update(payload.performance_metrics)
            for method in methods[:3]:
                for material in materials[:3]:
                    method_material_pairs.update([f"{method} x {material}"])
            for span in payload.evidence_spans:
                source_counter.update([span.source])
                section_counter.update([span.section])

        return {
            "paper_count": len(extractions),
            "top_polymer_systems": polymer_counter.most_common(8),
            "top_methods": method_counter.most_common(8),
            "top_materials": material_counter.most_common(8),
            "top_innovations": innovation_counter.most_common(8),
            "top_limitations": limitation_counter.most_common(8),
            "top_performance_metrics": metric_counter.most_common(8),
            "top_method_material_pairs": method_material_pairs.most_common(8),
            "evidence_source_distribution": source_counter.most_common(),
            "section_distribution": section_counter.most_common(),
            "gap_hypotheses": self._infer_gaps(
                method_counter,
                innovation_counter,
                limitation_counter,
                polymer_counter,
                material_counter,
                method_material_pairs,
                source_counter,
            ),
        }

    def _infer_gaps(
        self,
        method_counter: Counter[str],
        innovation_counter: Counter[str],
        limitation_counter: Counter[str],
        polymer_counter: Counter[str],
        material_counter: Counter[str],
        method_material_pairs: Counter[str],
        source_counter: Counter[str],
    ) -> list[str]:
        gaps: list[str] = []
        if limitation_counter:
            most_common_limitation, _ = limitation_counter.most_common(1)[0]
            gaps.append(f"高频局限性反复出现：{most_common_limitation}")
        if method_counter and polymer_counter:
            top_method, _ = method_counter.most_common(1)[0]
            top_polymer, _ = polymer_counter.most_common(1)[0]
            gaps.append(f"{top_polymer} 与 {top_method} 的研究密度最高，但仍需系统比较不同基准体系。")
        if material_counter and method_material_pairs:
            rare_pairs = [pair for pair, count in method_material_pairs.items() if count == 1][:2]
            if rare_pairs:
                gaps.append(f"方法-材料组合覆盖不足，可优先复核这些稀疏组合：{'; '.join(rare_pairs)}。")
        if innovation_counter:
            gaps.append("创新点表述集中在少数主题，建议进一步核查是否存在统一测试条件和负结果报告不足。")
        if source_counter.get("abstract", 0) >= source_counter.get("full_text", 0):
            gaps.append("当前证据仍较多来自摘要层，正式综述前应补齐全文证据和页码级引用。")
        return gaps

    def _build_outline(
        self,
        keyword: str,
        analysis: dict,
        extractions: list[ExtractionResult],
        use_llm: bool,
        llm_provider: str | None,
        llm_model: str | None,
    ) -> str:
        if use_llm:
            try:
                return self._build_outline_with_llm(keyword, analysis, extractions, llm_provider, llm_model)
            except Exception:
                pass

        top_methods = "、".join(name for name, _ in analysis.get("top_methods", [])) or "主要表征方法"
        top_systems = "、".join(name for name, _ in analysis.get("top_polymer_systems", [])) or "聚合物体系"
        top_materials = "、".join(name for name, _ in analysis.get("top_materials", [])) or "关键材料"
        return "\n".join(
            [
                f"# 综述提纲：{keyword}",
                "",
                "## 1. 研究背景与问题定义",
                f"- 明确 {keyword} 的研究目标、应用背景与核心挑战。",
                "",
                "## 2. 聚合物体系与材料组成",
                f"- 对主要体系 {top_systems} 进行分类，对关键材料 {top_materials} 进行归纳。",
                "",
                "## 3. 实验制备与表征方法",
                f"- 总结高频实验与表征方法：{top_methods}。",
                "",
                "## 4. 创新路径与性能趋势",
                "- 对比自修复、增强导电性、稳定性提升等主要创新方向。",
                "",
                "## 5. 典型局限性与争议点",
                "- 聚焦重复出现的局限性、缺失的基准测试和可能的性能夸大。",
                "",
                "## 6. 研究空白与后续方向",
                "- 把稀疏组合、未充分验证的方法和缺失指标转化为可执行研究问题。",
            ]
        )

    def _build_outline_with_llm(
        self,
        keyword: str,
        analysis: dict,
        extractions: list[ExtractionResult],
        llm_provider: str | None,
        llm_model: str | None,
    ) -> str:
        evidence = self._condense_evidence(extractions)
        return self.gateway.chat_text(
            provider_id=llm_provider,
            model_name=llm_model,
            system_prompt="你是聚合物综述写作助手。请基于给定证据生成严格依证的中文综述提纲，不要虚构不存在的小节。",
            user_prompt=f"关键词：{keyword}\n\n分析摘要：{analysis}\n\n证据：\n{evidence}",
        )

    def _build_review_markdown(
        self,
        keyword: str,
        extractions: list[ExtractionResult],
        analysis: dict,
        outline: str,
        use_llm: bool,
        llm_provider: str | None,
        llm_model: str | None,
    ) -> str:
        if use_llm:
            try:
                return self._build_review_with_llm(keyword, extractions, analysis, outline, llm_provider, llm_model)
            except Exception:
                pass

        method_text = self._format_counter_block(analysis.get("top_methods", []))
        material_text = self._format_counter_block(analysis.get("top_materials", []))
        innovation_text = self._format_counter_block(analysis.get("top_innovations", []))
        limitation_text = self._format_counter_block(analysis.get("top_limitations", []))
        evidence_block = "\n".join(self._paper_evidence_lines(extractions))
        gap_block = "\n".join(f"- {gap}" for gap in analysis.get("gap_hypotheses", [])) or "- 当前样本中未形成明显空白假设。"

        return "\n".join(
            [
                f"# 文献综述草稿：{keyword}",
                "",
                "## 范围说明",
                f"该草稿基于 {len(extractions)} 篇论文的结构化抽取结果生成，优先使用全文证据，其次使用摘要证据，适合作为综述初稿和分析底稿。",
                "",
                "## 主要材料体系",
                material_text,
                "",
                "## 主要实验与表征方法",
                method_text,
                "",
                "## 创新路径",
                innovation_text,
                "",
                "## 重复出现的局限性",
                limitation_text,
                "",
                "## 研究空白",
                gap_block,
                "",
                "## 证据笔记",
                evidence_block,
                "",
                "## 当前不足",
                "仍需引入更多全文证据、图表数据与跨论文对比实验，才能形成更高可信度的正式综述。",
            ]
        )

    def _build_review_with_llm(
        self,
        keyword: str,
        extractions: list[ExtractionResult],
        analysis: dict,
        outline: str,
        llm_provider: str | None,
        llm_model: str | None,
    ) -> str:
        evidence = self._condense_evidence(extractions)
        return self.gateway.chat_text(
            provider_id=llm_provider,
            model_name=llm_model,
            system_prompt=(
                "你是聚合物领域综述写作助手。请根据证据生成中文综述草稿。"
                "所有结论必须来源于用户提供的证据，不要编造实验结果。"
                "尽量引用具体 section/page/source。"
            ),
            user_prompt=(
                f"关键词：{keyword}\n\n"
                f"提纲：\n{outline}\n\n"
                f"分析：{analysis}\n\n"
                f"证据：\n{evidence}"
            ),
        )

    @staticmethod
    def _format_counter_block(items: list[tuple[str, int]]) -> str:
        if not items:
            return "- 当前样本中没有形成稳定的重复模式。"
        return "\n".join(f"- {name}（{count}）" for name, count in items if name)

    @staticmethod
    def _paper_evidence_lines(extractions: list[ExtractionResult]) -> list[str]:
        lines: list[str] = []
        for result in extractions:
            first_result = result.extraction.key_results[0] if result.extraction.key_results else "未抽取到关键结果。"
            evidence = result.extraction.evidence_spans[0] if result.extraction.evidence_spans else None
            evidence_note = (
                f"{evidence.section} / page {evidence.page} / {evidence.source}: {evidence.quote}"
                if evidence is not None
                else "未抽取到证据片段。"
            )
            lines.append(f"- 论文 {result.paper_id}：{result.title}")
            lines.append(f"  关键结果：{first_result}")
            lines.append(f"  证据：{evidence_note}")
        return lines

    @staticmethod
    def _condense_evidence(extractions: list[ExtractionResult]) -> str:
        blocks: list[str] = []
        for result in extractions:
            blocks.append(
                "\n".join(
                    [
                        f"论文：{result.title}",
                        f"研究问题：{result.extraction.research_problem}",
                        f"归一化方法：{', '.join(result.extraction.normalized_methods)}",
                        f"归一化材料：{', '.join(result.extraction.normalized_materials)}",
                        f"关键结果：{' | '.join(result.extraction.key_results[:3])}",
                        f"局限性：{' | '.join(result.extraction.limitations[:3])}",
                        f"证据：{' | '.join(f'{span.section}/{span.page}/{span.source}: {span.quote}' for span in result.extraction.evidence_spans[:2])}",
                    ]
                )
            )
        return "\n\n".join(blocks)
