from polymer_review.schemas import EvidenceSnippet, ExtractionPayload, ExtractionResult
from polymer_review.services.review import ReviewService


def test_review_analysis_extracts_top_methods() -> None:
    service = ReviewService()
    extractions = [
        ExtractionResult(
            paper_id=1,
            title="Paper A",
            extractor_type="heuristic",
            model_name=None,
            extraction=ExtractionPayload(
                characterization_methods=["ftir", "sem"],
                normalized_methods=["FTIR", "SEM"],
                innovation=["enhanced conductivity"],
                limitations=["limited stability"],
                polymer_system=["electrolyte"],
                normalized_polymer_system=["聚合物电解质"],
                normalized_materials=["PEO"],
                performance_metrics=["0.8 mS/cm"],
                key_results=["conductivity improved"],
                evidence_spans=[EvidenceSnippet(section="results", quote="conductivity improved", page=3, source="full_text")],
            ),
        ),
        ExtractionResult(
            paper_id=2,
            title="Paper B",
            extractor_type="heuristic",
            model_name=None,
            extraction=ExtractionPayload(
                characterization_methods=["ftir"],
                normalized_methods=["FTIR"],
                innovation=["self-healing network"],
                limitations=["limited stability"],
                polymer_system=["electrolyte"],
                normalized_polymer_system=["聚合物电解质"],
                normalized_materials=["PVA"],
                performance_metrics=["85%"],
                key_results=["mechanical strength improved"],
                evidence_spans=[EvidenceSnippet(section="abstract", quote="mechanical strength improved", page=None, source="abstract")],
            ),
        ),
    ]

    analysis = service._analyze(extractions)

    assert analysis["paper_count"] == 2
    assert analysis["top_methods"][0][0] == "FTIR"
    assert analysis["top_methods"][0][1] == 2
    assert analysis["top_limitations"][0][0] == "limited stability"
    assert analysis["top_materials"][0][0] in {"PEO", "PVA"}
    assert analysis["evidence_source_distribution"][0][0] in {"full_text", "abstract"}
