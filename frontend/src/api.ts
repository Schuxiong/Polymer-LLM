import type {
  ExtractionRunResponse,
  LlmProviderListResponse,
  NetworkExpandResponse,
  PaperDetailResponse,
  ReviewBuildResponse,
  SearchResponse,
} from './types'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, '') ?? ''

async function request<T>(path: string, init: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(init.headers ?? {}),
    },
  })

  if (!response.ok) {
    let detail = response.statusText
    try {
      const body = (await response.json()) as { detail?: string }
      detail = body.detail ?? detail
    } catch {
      detail = response.statusText
    }
    throw new Error(detail)
  }

  return (await response.json()) as T
}

export async function searchPapers(keyword: string, maxResults: number): Promise<SearchResponse> {
  return request<SearchResponse>('/api/v1/search', {
    method: 'POST',
    body: JSON.stringify({
      keyword,
      max_results: maxResults,
    }),
  })
}

export async function listLlmProviders(): Promise<LlmProviderListResponse> {
  return request<LlmProviderListResponse>('/api/v1/llm/providers', {
    method: 'GET',
  })
}

export async function expandNetwork(payload: {
  keyword: string
  maxSeedPapers: number
  maxReferencesPerSeed: number
  maxCitingPerSeed: number
}): Promise<NetworkExpandResponse> {
  return request<NetworkExpandResponse>('/api/v1/network/expand', {
    method: 'POST',
    body: JSON.stringify({
      keyword: payload.keyword,
      max_seed_papers: payload.maxSeedPapers,
      max_references_per_seed: payload.maxReferencesPerSeed,
      max_citing_per_seed: payload.maxCitingPerSeed,
    }),
  })
}

export async function runExtraction(payload: {
  keyword: string
  maxPapers: number
  useLlm: boolean
  llmProvider: string | null
  llmModel: string | null
}): Promise<ExtractionRunResponse> {
  return request<ExtractionRunResponse>('/api/v1/extractions/run', {
    method: 'POST',
    body: JSON.stringify({
      keyword: payload.keyword,
      max_papers: payload.maxPapers,
      use_llm: payload.useLlm,
      llm_provider: payload.llmProvider,
      llm_model: payload.llmModel,
    }),
  })
}

export async function buildReview(payload: {
  keyword: string
  searchMaxResults: number
  maxSeedPapers: number
  maxReferencesPerSeed: number
  maxCitingPerSeed: number
  extractionPaperLimit: number
  useLlm: boolean
  llmProvider: string | null
  llmModel: string | null
}): Promise<ReviewBuildResponse> {
  return request<ReviewBuildResponse>('/api/v1/reviews/build', {
    method: 'POST',
    body: JSON.stringify({
      keyword: payload.keyword,
      search_max_results: payload.searchMaxResults,
      max_seed_papers: payload.maxSeedPapers,
      max_references_per_seed: payload.maxReferencesPerSeed,
      max_citing_per_seed: payload.maxCitingPerSeed,
      extraction_paper_limit: payload.extractionPaperLimit,
      use_llm: payload.useLlm,
      llm_provider: payload.llmProvider,
      llm_model: payload.llmModel,
    }),
  })
}

export async function getPaperDetail(paperId: number): Promise<PaperDetailResponse> {
  return request<PaperDetailResponse>(`/api/v1/papers/${paperId}`, {
    method: 'GET',
  })
}

export async function uploadPaperPdf(paperId: number, file: File): Promise<PaperDetailResponse> {
  const form = new FormData()
  form.append('file', file)

  const response = await fetch(`${API_BASE_URL}/api/v1/papers/${paperId}/upload-pdf`, {
    method: 'POST',
    body: form,
  })

  if (!response.ok) {
    let detail = response.statusText
    try {
      const body = (await response.json()) as { detail?: string }
      detail = body.detail ?? detail
    } catch {
      detail = response.statusText
    }
    throw new Error(detail)
  }

  return (await response.json()) as PaperDetailResponse
}
