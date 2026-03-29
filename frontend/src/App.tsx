import { startTransition, useDeferredValue, useEffect, useMemo, useState, type ChangeEvent } from 'react'
import ReactMarkdown from 'react-markdown'

import {
  buildReview,
  expandNetwork,
  getPaperDetail,
  listLlmProviders,
  runExtraction,
  searchPapers,
  uploadPaperPdf,
} from './api'
import './App.css'
import type { AppState, LlmProvider, PaperRecord } from './types'

type StepKey = 'search' | 'network' | 'fulltext' | 'extraction' | 'review'

const STEP_CONFIG: Array<{ key: StepKey; label: string; hint: string }> = [
  { key: 'search', label: '1. 检索', hint: '关键词检索与候选论文' },
  { key: 'network', label: '2. 网络', hint: '引文扩展与覆盖范围' },
  { key: 'fulltext', label: '3. 全文', hint: 'PDF 上传与 section 解析' },
  { key: 'extraction', label: '4. 抽取', hint: '结构化字段与证据片段' },
  { key: 'review', label: '5. 综述', hint: 'Markdown 综述与研究空白' },
]

function App() {
  const [keyword, setKeyword] = useState('self-healing polymer electrolyte')
  const [searchMaxResults, setSearchMaxResults] = useState(12)
  const [maxSeedPapers, setMaxSeedPapers] = useState(6)
  const [maxReferencesPerSeed, setMaxReferencesPerSeed] = useState(6)
  const [maxCitingPerSeed, setMaxCitingPerSeed] = useState(4)
  const [extractionPaperLimit, setExtractionPaperLimit] = useState(6)
  const [useLlm, setUseLlm] = useState(false)
  const [providers, setProviders] = useState<LlmProvider[]>([])
  const [selectedProvider, setSelectedProvider] = useState<string | null>(null)
  const [selectedModel, setSelectedModel] = useState<string | null>(null)
  const [busyAction, setBusyAction] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [selectedPaperId, setSelectedPaperId] = useState<number | null>(null)
  const [activeStep, setActiveStep] = useState<StepKey>('search')
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [state, setState] = useState<AppState>({})

  const deferredState = useDeferredValue(state)
  const selectedPaper =
    deferredState.search?.papers.find((paper) => paper.id === selectedPaperId) ?? null
  const activeProvider = providers.find((provider) => provider.id === selectedProvider) ?? null

  useEffect(() => {
    async function loadProviders() {
      try {
        const response = await listLlmProviders()
        setProviders(response.providers)
        const preferred =
          response.providers.find((provider) => provider.id === response.default_provider) ??
          response.providers[0]
        if (preferred) {
          setSelectedProvider(preferred.id)
          setSelectedModel(preferred.default_model)
        }
      } catch (providerError) {
        setError(providerError instanceof Error ? providerError.message : '模型配置加载失败。')
      }
    }

    void loadProviders()
  }, [])

  const stats = useMemo(
    () => [
      { label: '候选论文', value: deferredState.search?.papers.length ?? 0 },
      { label: '引文边', value: deferredState.network?.citation_edges ?? 0 },
      { label: '抽取结果', value: deferredState.extraction?.results.length ?? 0 },
      { label: '研究空白', value: deferredState.review?.analysis.gap_hypotheses.length ?? 0 },
    ],
    [deferredState],
  )

  async function handleSearch() {
    setBusyAction('search')
    setError(null)
    try {
      const response = await searchPapers(keyword, searchMaxResults)
      startTransition(() => {
        setSelectedPaperId(response.papers[0]?.id ?? null)
        setState((current) => ({
          ...current,
          search: response,
          paperDetail: undefined,
        }))
        setActiveStep('search')
      })
      if (response.papers[0]?.id) {
        await handlePaperSelect(response.papers[0] as PaperRecord)
      }
    } catch (searchError) {
      setError(searchError instanceof Error ? searchError.message : '检索失败。')
    } finally {
      setBusyAction(null)
    }
  }

  async function handleExpand() {
    setBusyAction('expand')
    setError(null)
    try {
      const response = await expandNetwork({
        keyword,
        maxSeedPapers,
        maxReferencesPerSeed,
        maxCitingPerSeed,
      })
      startTransition(() => {
        setState((current) => ({
          ...current,
          network: response,
        }))
        setActiveStep('network')
      })
    } catch (expandError) {
      setError(expandError instanceof Error ? expandError.message : '文献网络扩展失败。')
    } finally {
      setBusyAction(null)
    }
  }

  async function handleExtraction() {
    setBusyAction('extract')
    setError(null)
    try {
      const response = await runExtraction({
        keyword,
        maxPapers: extractionPaperLimit,
        useLlm,
        llmProvider: selectedProvider,
        llmModel: selectedModel,
      })
      startTransition(() => {
        setState((current) => ({
          ...current,
          extraction: response,
        }))
        setActiveStep('extraction')
      })
    } catch (extractionError) {
      setError(extractionError instanceof Error ? extractionError.message : '结构化抽取失败。')
    } finally {
      setBusyAction(null)
    }
  }

  async function handleBuildReview() {
    setBusyAction('review')
    setError(null)
    try {
      const response = await buildReview({
        keyword,
        searchMaxResults,
        maxSeedPapers,
        maxReferencesPerSeed,
        maxCitingPerSeed,
        extractionPaperLimit,
        useLlm,
        llmProvider: selectedProvider,
        llmModel: selectedModel,
      })
      startTransition(() => {
        setState((current) => ({
          ...current,
          review: response,
        }))
        setActiveStep('review')
      })
    } catch (reviewError) {
      setError(reviewError instanceof Error ? reviewError.message : '综述生成失败。')
    } finally {
      setBusyAction(null)
    }
  }

  async function handlePaperSelect(paper: PaperRecord) {
    if (!paper.id) {
      return
    }
    setSelectedPaperId(paper.id)
    setBusyAction('detail')
    setError(null)
    try {
      const detail = await getPaperDetail(paper.id)
      startTransition(() => {
        setState((current) => ({
          ...current,
          paperDetail: detail,
        }))
        setActiveStep('fulltext')
      })
    } catch (detailError) {
      setError(detailError instanceof Error ? detailError.message : '论文详情加载失败。')
    } finally {
      setBusyAction(null)
    }
  }

  async function handlePdfUpload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    if (!file || !selectedPaperId) {
      return
    }
    setBusyAction('upload')
    setError(null)
    try {
      const detail = await uploadPaperPdf(selectedPaperId, file)
      startTransition(() => {
        setState((current) => ({
          ...current,
          paperDetail: detail,
          search: current.search
            ? {
                ...current.search,
                papers: current.search.papers.map((paper) =>
                  paper.id === selectedPaperId ? detail.paper : paper,
                ),
              }
            : current.search,
        }))
        setActiveStep('fulltext')
      })
    } catch (uploadError) {
      setError(uploadError instanceof Error ? uploadError.message : 'PDF 上传失败。')
    } finally {
      event.target.value = ''
      setBusyAction(null)
    }
  }

  function getStepStatus(step: StepKey): string {
    switch (step) {
      case 'search':
        return deferredState.search ? `${deferredState.search.papers.length} 篇` : '未开始'
      case 'network':
        return deferredState.network
          ? `${deferredState.network.citation_edges} 条边`
          : '未开始'
      case 'fulltext':
        return deferredState.paperDetail?.sections.length
          ? `${deferredState.paperDetail.sections.length} sections`
          : '未开始'
      case 'extraction':
        return deferredState.extraction
          ? `${deferredState.extraction.results.length} 条`
          : '未开始'
      case 'review':
        return deferredState.review
          ? `${deferredState.review.analysis.gap_hypotheses.length} 个空白`
          : '未开始'
    }
  }

  function renderSearchStep() {
    return (
      <section className="step-panel">
        <div className="step-header">
          <div>
            <div className="panel-eyebrow">关键词检索</div>
            <h2>从主题词开始构建候选语料</h2>
            <p>输入主题关键词，先拉一批候选论文；点论文卡片会自动跳到“全文”步骤查看详情。</p>
          </div>
          <button className="primary-button step-action" onClick={handleSearch} disabled={busyAction !== null}>
            {busyAction === 'search' ? '检索中...' : '检索论文'}
          </button>
        </div>

        <label className="field main-keyword-field">
          <span>主题关键词</span>
          <textarea
            value={keyword}
            onChange={(event) => setKeyword(event.target.value)}
            rows={3}
            placeholder="例如：自修复聚合物电解质"
          />
        </label>

        <div className="step-body">
          <div className="step-column">
            <div className="subpanel-title">候选论文列表</div>
            <div className="stack-list">
              {deferredState.search?.papers.length ? (
                deferredState.search.papers.map((paper) => (
                  <button
                    key={paper.external_id}
                    className={paper.id === selectedPaperId ? 'paper-card paper-card-active' : 'paper-card'}
                    onClick={() => handlePaperSelect(paper)}
                    type="button"
                  >
                    <div className="paper-meta">
                      <span>{paper.publication_year ?? '年份未知'}</span>
                      <span>{paper.venue ?? '期刊未知'}</span>
                      <span>{paper.cited_by_count} 次引用</span>
                      <span>{paper.full_text_status === 'parsed' ? '已解析全文' : '未解析全文'}</span>
                    </div>
                    <h3>{paper.title}</h3>
                    <p>{paper.abstract ?? '暂无摘要。'}</p>
                    <div className="chip-row">
                      {paper.keywords.slice(0, 5).map((keywordChip) => (
                        <span key={`${paper.external_id}-${keywordChip}`} className="chip">
                          {keywordChip}
                        </span>
                      ))}
                    </div>
                  </button>
                ))
              ) : (
                <div className="empty-state">先执行检索，这里才会出现候选论文。</div>
              )}
            </div>
          </div>

          <div className="step-column side-column">
            <div className="subpanel-title">当前概览</div>
            <div className="info-card-grid">
              {stats.map((stat) => (
                <article key={stat.label} className="mini-stat-card">
                  <span className="mini-stat-value">{stat.value}</span>
                  <span className="mini-stat-label">{stat.label}</span>
                </article>
              ))}
            </div>
          </div>
        </div>
      </section>
    )
  }

  function renderNetworkStep() {
    return (
      <section className="step-panel">
        <div className="step-header">
          <div>
            <div className="panel-eyebrow">文献网络</div>
            <h2>扩展引用与被引关系</h2>
            <p>这一步会围绕种子论文继续拉参考文献和被引文献，扩大综述覆盖范围。</p>
          </div>
          <button className="primary-button step-action" onClick={handleExpand} disabled={busyAction !== null}>
            {busyAction === 'expand' ? '扩展中...' : '扩展文献网络'}
          </button>
        </div>

        {deferredState.network ? (
          <div className="network-summary">
            <article className="summary-card">
              <span className="summary-label">种子论文</span>
              <strong>{deferredState.network.seed_count}</strong>
            </article>
            <article className="summary-card">
              <span className="summary-label">新增论文</span>
              <strong>{deferredState.network.new_papers}</strong>
            </article>
            <article className="summary-card">
              <span className="summary-label">引文边</span>
              <strong>{deferredState.network.citation_edges}</strong>
            </article>
          </div>
        ) : (
          <div className="empty-state">还没有网络扩展结果。检索完成后点击右上角按钮即可扩展。</div>
        )}
      </section>
    )
  }

  function renderFullTextStep() {
    return (
      <section className="step-panel">
        <div className="step-header">
          <div>
            <div className="panel-eyebrow">全文解析</div>
            <h2>查看论文详情并上传 PDF</h2>
            <p>这里展示论文来源、外部 ID、DOI、开放获取链接和解析后的全文 sections。</p>
          </div>
        </div>

        {selectedPaper ? (
          <div className="step-body two-column-layout">
            <div className="step-column">
              <article className="review-block">
                <div className="block-label">当前论文</div>
                <h3>{selectedPaper.title}</h3>
                <p className="detail-copy">{selectedPaper.abstract ?? '暂无摘要。'}</p>
                <div className="metadata-grid">
                  <span>来源：OpenAlex</span>
                  <span>外部 ID：{selectedPaper.external_id}</span>
                  <span>DOI：{selectedPaper.doi ?? '无'}</span>
                  <span>开放获取 PDF：{selectedPaper.pdf_url ? '有' : '无'}</span>
                </div>
                <div className="upload-row">
                  <label className="upload-button">
                    <input type="file" accept="application/pdf" onChange={handlePdfUpload} />
                    {busyAction === 'upload' ? '上传并解析中...' : '上传 PDF 并解析全文'}
                  </label>
                  <span className="upload-hint">
                    状态：{deferredState.paperDetail?.paper.full_text_status ?? selectedPaper.full_text_status}
                  </span>
                </div>
                {selectedPaper.pdf_url ? (
                  <a className="external-link" href={selectedPaper.pdf_url} target="_blank" rel="noreferrer">
                    打开开放获取 PDF
                  </a>
                ) : null}
              </article>
            </div>

            <div className="step-column">
              <article className="review-block">
                <div className="block-label">全文 Sections</div>
                {deferredState.paperDetail?.sections.length ? (
                  <div className="section-list">
                    {deferredState.paperDetail.sections.map((section) => (
                      <article key={section.id} className="section-card">
                        <div className="paper-meta">
                          <span>{section.section_label}</span>
                          <span>chunk {section.chunk_index}</span>
                          <span>
                            p.{section.page_start ?? '?'}
                            {section.page_end && section.page_end !== section.page_start
                              ? `-${section.page_end}`
                              : ''}
                          </span>
                        </div>
                        <p>{section.content}</p>
                      </article>
                    ))}
                  </div>
                ) : (
                  <div className="empty-state">还没有全文 section。上传 PDF 后这里会显示解析结果。</div>
                )}
              </article>
            </div>
          </div>
        ) : (
          <div className="empty-state">先在“检索”步骤选中一篇论文，这里才会显示详情和上传入口。</div>
        )}
      </section>
    )
  }

  function renderExtractionStep() {
    return (
      <section className="step-panel">
        <div className="step-header">
          <div>
            <div className="panel-eyebrow">结构化抽取</div>
            <h2>抽取方法、材料、性能和证据片段</h2>
            <p>系统会优先使用全文 section，没有全文时退回摘要，并输出规范化术语。</p>
          </div>
          <button className="primary-button step-action" onClick={handleExtraction} disabled={busyAction !== null}>
            {busyAction === 'extract' ? '抽取中...' : '运行结构化抽取'}
          </button>
        </div>

        <div className="stack-list">
          {deferredState.extraction?.results.length ? (
            deferredState.extraction.results.map((result) => (
              <article key={result.paper_id} className="extraction-card">
                <div className="card-topline">
                  <span>论文 {result.paper_id}</span>
                  <span>{result.extractor_type}</span>
                  <span>{result.model_name ?? 'heuristic'}</span>
                </div>
                <h3>{result.title}</h3>
                <p>{result.extraction.research_problem}</p>
                <div className="signal-grid">
                  <div>
                    <h4>规范化方法</h4>
                    <ul>
                      {result.extraction.normalized_methods.length ? (
                        result.extraction.normalized_methods.map((item) => <li key={item}>{item}</li>)
                      ) : (
                        <li>暂无</li>
                      )}
                    </ul>
                  </div>
                  <div>
                    <h4>规范化材料</h4>
                    <ul>
                      {result.extraction.normalized_materials.length ? (
                        result.extraction.normalized_materials.map((item) => <li key={item}>{item}</li>)
                      ) : (
                        <li>暂无</li>
                      )}
                    </ul>
                  </div>
                  <div>
                    <h4>性能指标</h4>
                    <ul>
                      {result.extraction.performance_metrics.length ? (
                        result.extraction.performance_metrics.map((item) => <li key={item}>{item}</li>)
                      ) : (
                        <li>暂无</li>
                      )}
                    </ul>
                  </div>
                  <div>
                    <h4>创新点</h4>
                    <ul>
                      {result.extraction.innovation.length ? (
                        result.extraction.innovation.map((item) => <li key={item}>{item}</li>)
                      ) : (
                        <li>暂无</li>
                      )}
                    </ul>
                  </div>
                  <div>
                    <h4>局限性</h4>
                    <ul>
                      {result.extraction.limitations.length ? (
                        result.extraction.limitations.map((item) => <li key={item}>{item}</li>)
                      ) : (
                        <li>暂无</li>
                      )}
                    </ul>
                  </div>
                  <div>
                    <h4>证据片段</h4>
                    <ul>
                      {result.extraction.evidence_spans.length ? (
                        result.extraction.evidence_spans.map((item, index) => (
                          <li key={`${item.section}-${index}`}>
                            [{item.source}] {item.section} / p.{item.page ?? '?'}: {item.quote}
                          </li>
                        ))
                      ) : (
                        <li>暂无</li>
                      )}
                    </ul>
                  </div>
                </div>
              </article>
            ))
          ) : (
            <div className="empty-state">还没有抽取结果。点击右上角按钮即可开始。</div>
          )}
        </div>
      </section>
    )
  }

  function renderReviewStep() {
    return (
      <section className="step-panel">
        <div className="step-header">
          <div>
            <div className="panel-eyebrow">综述生成</div>
            <h2>输出 Markdown 综述与研究空白</h2>
            <p>这里会把综述提纲和正文按 Markdown 渲染，不再只是纯文本块。</p>
          </div>
          <button className="primary-button step-action" onClick={handleBuildReview} disabled={busyAction !== null}>
            {busyAction === 'review' ? '生成中...' : '生成综述'}
          </button>
        </div>

        {deferredState.review ? (
          <div className="review-tab-layout">
            <article className="review-block">
              <div className="block-label">综述提纲</div>
              <div className="markdown-body">
                <ReactMarkdown>{deferredState.review.outline_markdown}</ReactMarkdown>
              </div>
            </article>
            <article className="review-block">
              <div className="block-label">综述草稿</div>
              <div className="markdown-body">
                <ReactMarkdown>{deferredState.review.review_markdown}</ReactMarkdown>
              </div>
            </article>
            <article className="review-block">
              <div className="block-label">分析摘要</div>
              <div className="signal-grid">
                <div>
                  <h4>高频方法</h4>
                  <ul>
                    {deferredState.review.analysis.top_methods.map(([name, count]) => (
                      <li key={name}>
                        {name}（{count}）
                      </li>
                    ))}
                  </ul>
                </div>
                <div>
                  <h4>高频材料</h4>
                  <ul>
                    {deferredState.review.analysis.top_materials.map(([name, count]) => (
                      <li key={name}>
                        {name}（{count}）
                      </li>
                    ))}
                  </ul>
                </div>
                <div>
                  <h4>研究空白</h4>
                  <ul>
                    {deferredState.review.analysis.gap_hypotheses.map((gap) => (
                      <li key={gap}>{gap}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </article>
          </div>
        ) : (
          <div className="empty-state">还没有综述结果。完成前面步骤后点击右上角按钮即可生成。</div>
        )}
      </section>
    )
  }

  function renderActiveStep() {
    switch (activeStep) {
      case 'search':
        return renderSearchStep()
      case 'network':
        return renderNetworkStep()
      case 'fulltext':
        return renderFullTextStep()
      case 'extraction':
        return renderExtractionStep()
      case 'review':
        return renderReviewStep()
    }
  }

  return (
    <div className="app-shell">
      <header className="hero-panel compact-hero">
        <div>
          <div className="eyebrow">聚合物文献综述工作台</div>
          <h1>基于证据链的聚合物综述生成</h1>
          <p className="hero-copy">
            按步骤推进：检索、扩展网络、解析全文、结构化抽取、生成 Markdown 综述。
          </p>
        </div>
        <div className="stats-inline">
          {stats.map((stat) => (
            <article key={stat.label} className="compact-stat">
              <span className="compact-stat-value">{stat.value}</span>
              <span className="compact-stat-label">{stat.label}</span>
            </article>
          ))}
        </div>
      </header>

      <nav className="step-tabs" aria-label="工作流步骤">
        {STEP_CONFIG.map((step) => (
          <button
            key={step.key}
            type="button"
            className={activeStep === step.key ? 'step-tab step-tab-active' : 'step-tab'}
            onClick={() => setActiveStep(step.key)}
          >
            <span className="step-tab-label">{step.label}</span>
            <span className="step-tab-hint">{step.hint}</span>
            <span className="step-tab-status">{getStepStatus(step.key)}</span>
          </button>
        ))}
      </nav>

      {error ? <div className="error-banner global-error">{error}</div> : null}

      <main className="tab-workspace">{renderActiveStep()}</main>

      <button
        type="button"
        className={settingsOpen ? 'floating-settings floating-settings-open' : 'floating-settings'}
        onClick={() => setSettingsOpen((open) => !open)}
        aria-label="展开参数设置"
      >
        {settingsOpen ? '×' : '参数'}
      </button>

      {settingsOpen ? (
        <aside className="settings-drawer">
          <div className="settings-header">
            <div>
              <div className="panel-eyebrow">参数控制</div>
              <h3>高级配置</h3>
            </div>
            <button
              type="button"
              className="settings-close"
              onClick={() => setSettingsOpen(false)}
              aria-label="收起参数设置"
            >
              ×
            </button>
          </div>

          <div className="settings-content">
            <div className="control-grid drawer-grid">
              <label className="field">
                <span>检索篇数</span>
                <input
                  type="number"
                  min={1}
                  max={100}
                  value={searchMaxResults}
                  onChange={(event) => setSearchMaxResults(Number(event.target.value))}
                />
              </label>
              <label className="field">
                <span>种子论文数</span>
                <input
                  type="number"
                  min={1}
                  max={50}
                  value={maxSeedPapers}
                  onChange={(event) => setMaxSeedPapers(Number(event.target.value))}
                />
              </label>
              <label className="field">
                <span>参考文献扩展数</span>
                <input
                  type="number"
                  min={1}
                  max={50}
                  value={maxReferencesPerSeed}
                  onChange={(event) => setMaxReferencesPerSeed(Number(event.target.value))}
                />
              </label>
              <label className="field">
                <span>被引扩展数</span>
                <input
                  type="number"
                  min={0}
                  max={50}
                  value={maxCitingPerSeed}
                  onChange={(event) => setMaxCitingPerSeed(Number(event.target.value))}
                />
              </label>
              <label className="field">
                <span>抽取论文上限</span>
                <input
                  type="number"
                  min={1}
                  max={50}
                  value={extractionPaperLimit}
                  onChange={(event) => setExtractionPaperLimit(Number(event.target.value))}
                />
              </label>
            </div>

            <label className="toggle-row">
              <input
                type="checkbox"
                checked={useLlm}
                onChange={(event) => setUseLlm(event.target.checked)}
              />
              <span>启用所选提供商与模型进行结构化抽取和综述生成。</span>
            </label>

            <div className="control-grid provider-grid drawer-grid">
              <label className="field">
                <span>模型提供商</span>
                <select
                  value={selectedProvider ?? ''}
                  onChange={(event) => {
                    const nextProvider =
                      providers.find((provider) => provider.id === event.target.value) ?? null
                    setSelectedProvider(nextProvider?.id ?? null)
                    setSelectedModel(nextProvider?.default_model ?? null)
                  }}
                >
                  {providers.map((provider) => (
                    <option key={provider.id} value={provider.id}>
                      {provider.label} {provider.enabled ? '' : '（后台未配置）'}
                    </option>
                  ))}
                </select>
              </label>
              <label className="field">
                <span>模型</span>
                <select
                  value={selectedModel ?? ''}
                  onChange={(event) => setSelectedModel(event.target.value)}
                >
                  {(activeProvider?.models ?? []).map((model) => (
                    <option key={model} value={model}>
                      {model}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            {activeProvider ? (
              <div className="provider-hint">
                提供商状态：{activeProvider.enabled ? '后台已配置 Key' : '后台未配置 Key'}，Base URL：
                {activeProvider.base_url || '默认官方地址'}
              </div>
            ) : null}
          </div>
        </aside>
      ) : null}
    </div>
  )
}

export default App
