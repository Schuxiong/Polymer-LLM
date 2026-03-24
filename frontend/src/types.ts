export type PaperRecord = {
  id?: number
  external_id: string
  doi: string | null
  title: string
  abstract: string | null
  publication_year: number | null
  venue: string | null
  authors: string[]
  keywords: string[]
  cited_by_count: number
  is_open_access: boolean
  pdf_url: string | null
  local_pdf_path: string | null
  full_text_status: string
  source_metadata: Record<string, unknown>
}

export type SearchResponse = {
  keyword: string
  papers: PaperRecord[]
}

export type NetworkExpandResponse = {
  seed_count: number
  new_papers: number
  citation_edges: number
  seed_external_ids: string[]
}

export type EvidenceSnippet = {
  section: string
  quote: string
  page: number | null
  source: string
}

export type ExtractionPayload = {
  research_problem: string
  polymer_system: string[]
  normalized_polymer_system: string[]
  materials_components: string[]
  normalized_materials: string[]
  synthesis_or_fabrication: string[]
  characterization_methods: string[]
  normalized_methods: string[]
  key_results: string[]
  performance_metrics: string[]
  innovation: string[]
  limitations: string[]
  future_work: string[]
  evidence_spans: EvidenceSnippet[]
}

export type ExtractionResult = {
  paper_id: number
  title: string
  extractor_type: string
  model_name: string | null
  extraction: ExtractionPayload
}

export type ExtractionRunResponse = {
  keyword: string
  results: ExtractionResult[]
}

export type PaperSectionResponse = {
  id: number
  section_label: string
  chunk_index: number
  page_start: number | null
  page_end: number | null
  content: string
}

export type PaperDetailResponse = {
  paper: PaperRecord
  sections: PaperSectionResponse[]
  latest_extraction: ExtractionPayload | null
}

export type ReviewBuildResponse = {
  keyword: string
  paper_count: number
  outline_markdown: string
  review_markdown: string
  analysis: {
    paper_count: number
    top_polymer_systems: [string, number][]
    top_methods: [string, number][]
    top_materials: [string, number][]
    top_innovations: [string, number][]
    top_limitations: [string, number][]
    top_performance_metrics: [string, number][]
    top_method_material_pairs: [string, number][]
    evidence_source_distribution: [string, number][]
    section_distribution: [string, number][]
    gap_hypotheses: string[]
  }
}

export type AppState = {
  search?: SearchResponse
  network?: NetworkExpandResponse
  extraction?: ExtractionRunResponse
  review?: ReviewBuildResponse
  paperDetail?: PaperDetailResponse
}

export type LlmProvider = {
  id: string
  label: string
  enabled: boolean
  base_url: string
  default_model: string
  models: string[]
}

export type LlmProviderListResponse = {
  default_provider: string
  providers: LlmProvider[]
}
