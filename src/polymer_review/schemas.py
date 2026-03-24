from typing import Optional

from pydantic import BaseModel, Field


class PaperRecord(BaseModel):
    id: Optional[int] = None
    external_id: str
    doi: Optional[str] = None
    title: str
    abstract: Optional[str] = None
    publication_year: Optional[int] = None
    venue: Optional[str] = None
    authors: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    cited_by_count: int = 0
    is_open_access: bool = False
    pdf_url: Optional[str] = None
    local_pdf_path: Optional[str] = None
    full_text_status: str = "not_available"
    source_metadata: dict = Field(default_factory=dict)


class SearchRequest(BaseModel):
    keyword: str
    max_results: int = Field(default=20, ge=1, le=100)


class SearchResponse(BaseModel):
    keyword: str
    papers: list[PaperRecord]


class NetworkExpandRequest(BaseModel):
    keyword: Optional[str] = None
    seed_external_ids: Optional[list[str]] = None
    max_seed_papers: int = Field(default=5, ge=1, le=50)
    max_references_per_seed: int = Field(default=8, ge=1, le=50)
    max_citing_per_seed: int = Field(default=8, ge=0, le=50)


class NetworkExpandResponse(BaseModel):
    seed_count: int
    new_papers: int
    citation_edges: int
    seed_external_ids: list[str]


class EvidenceSnippet(BaseModel):
    section: str
    quote: str
    page: Optional[int] = None
    source: str = "abstract"


class ExtractionPayload(BaseModel):
    research_problem: str = ""
    polymer_system: list[str] = Field(default_factory=list)
    normalized_polymer_system: list[str] = Field(default_factory=list)
    materials_components: list[str] = Field(default_factory=list)
    normalized_materials: list[str] = Field(default_factory=list)
    synthesis_or_fabrication: list[str] = Field(default_factory=list)
    characterization_methods: list[str] = Field(default_factory=list)
    normalized_methods: list[str] = Field(default_factory=list)
    key_results: list[str] = Field(default_factory=list)
    performance_metrics: list[str] = Field(default_factory=list)
    innovation: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    future_work: list[str] = Field(default_factory=list)
    evidence_spans: list[EvidenceSnippet] = Field(default_factory=list)


class ExtractionRunRequest(BaseModel):
    keyword: str
    paper_ids: Optional[list[int]] = None
    max_papers: int = Field(default=10, ge=1, le=50)
    use_llm: bool = True
    llm_provider: Optional[str] = None
    llm_model: Optional[str] = None


class ExtractionResult(BaseModel):
    paper_id: int
    title: str
    extractor_type: str
    model_name: Optional[str] = None
    extraction: ExtractionPayload


class PaperSectionResponse(BaseModel):
    id: int
    section_label: str
    chunk_index: int
    page_start: Optional[int] = None
    page_end: Optional[int] = None
    content: str


class PaperDetailResponse(BaseModel):
    paper: PaperRecord
    sections: list[PaperSectionResponse]
    latest_extraction: Optional[ExtractionPayload] = None


class ExtractionRunResponse(BaseModel):
    keyword: str
    results: list[ExtractionResult]


class ReviewBuildRequest(BaseModel):
    keyword: str
    search_max_results: int = Field(default=10, ge=1, le=100)
    max_seed_papers: int = Field(default=5, ge=1, le=50)
    max_references_per_seed: int = Field(default=4, ge=1, le=50)
    max_citing_per_seed: int = Field(default=4, ge=0, le=50)
    extraction_paper_limit: int = Field(default=5, ge=1, le=50)
    use_llm: bool = True
    llm_provider: Optional[str] = None
    llm_model: Optional[str] = None


class ReviewBuildResponse(BaseModel):
    keyword: str
    paper_count: int
    outline_markdown: str
    review_markdown: str
    analysis: dict


class LlmProviderSchema(BaseModel):
    id: str
    label: str
    enabled: bool
    base_url: str
    default_model: str
    models: list[str]


class LlmProviderListResponse(BaseModel):
    default_provider: str
    providers: list[LlmProviderSchema]
