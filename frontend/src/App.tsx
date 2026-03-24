import { startTransition, useDeferredValue, useEffect, useState, type ChangeEvent } from 'react'
import { buildReview, expandNetwork, getPaperDetail, listLlmProviders, runExtraction, searchPapers, uploadPaperPdf } from './api'
import './App.css'
import type { AppState, LlmProvider, PaperRecord } from './types'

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
  const [state, setState] = useState<AppState>({})

  const deferredState = useDeferredValue(state)
  const selectedPaper = deferredState.search?.papers.find((paper) => paper.id === selectedPaperId) ?? null
  const activeProvider = providers.find((provider) => provider.id === selectedProvider) ?? null
  const stats = [
    {
      label: '检索论文',
      value: deferredState.search?.papers.length ?? 0,
    },
    {
      label: '引文边',
      value: deferredState.network?.citation_edges ?? 0,
    },
    {
      label: '抽取结果',
      value: deferredState.extraction?.results.length ?? deferredState.review?.paper_count ?? 0,
    },
    {
      label: '研究空白',
      value: deferredState.review?.analysis.gap_hypotheses.length ?? 0,
    },
  ]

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
      })
    } catch (uploadError) {
      setError(uploadError instanceof Error ? uploadError.message : 'PDF 上传失败。')
    } finally {
      event.target.value = ''
      setBusyAction(null)
    }
  }

  return (
    <div className="app-shell">
      <header className="hero-panel">
        <div className="eyebrow">聚合物文献综述工作台</div>
        <h1>基于证据链的聚合物文献综述自动生成</h1>
        <p className="hero-copy">
          这个界面覆盖从关键词检索、引文网络扩展、PDF 全文解析、结构化抽取到中文综述生成的整条主链。
          当前版本强调“可追溯证据”和“可迭代调参”，而不是黑盒输出。
        </p>
        <div className="stats-grid">
          {stats.map((stat) => (
            <article key={stat.label} className="stat-card">
              <span className="stat-value">{stat.value}</span>
              <span className="stat-label">{stat.label}</span>
            </article>
          ))}
        </div>
      </header>

      <main className="workspace-grid">
        <section className="panel control-panel">
          <div className="panel-heading">
            <h2>参数控制</h2>
            <p>先调语料规模，再调扩展深度，最后决定是否启用 LLM 生成。</p>
          </div>

          <label className="field">
            <span>关键词</span>
            <textarea
              value={keyword}
              onChange={(event) => setKeyword(event.target.value)}
              rows={3}
              placeholder="例如：自修复聚合物电解质"
            />
          </label>

          <div className="control-grid">
            <label className="field">
              <span>检索篇数</span>
              <input type="number" min={1} max={100} value={searchMaxResults} onChange={(event) => setSearchMaxResults(Number(event.target.value))} />
            </label>
            <label className="field">
              <span>种子论文数</span>
              <input type="number" min={1} max={50} value={maxSeedPapers} onChange={(event) => setMaxSeedPapers(Number(event.target.value))} />
            </label>
            <label className="field">
              <span>每篇参考文献扩展数</span>
              <input type="number" min={1} max={50} value={maxReferencesPerSeed} onChange={(event) => setMaxReferencesPerSeed(Number(event.target.value))} />
            </label>
            <label className="field">
              <span>每篇被引扩展数</span>
              <input type="number" min={0} max={50} value={maxCitingPerSeed} onChange={(event) => setMaxCitingPerSeed(Number(event.target.value))} />
            </label>
            <label className="field">
              <span>抽取论文上限</span>
              <input type="number" min={1} max={50} value={extractionPaperLimit} onChange={(event) => setExtractionPaperLimit(Number(event.target.value))} />
            </label>
          </div>

          <label className="toggle-row">
            <input type="checkbox" checked={useLlm} onChange={(event) => setUseLlm(event.target.checked)} />
            <span>启用后会使用所选提供商与模型。API Key 只在后端 `.env` 中配置，前端不保存密钥。</span>
          </label>

          <div className="control-grid provider-grid">
            <label className="field">
              <span>模型提供商</span>
              <select
                value={selectedProvider ?? ''}
                onChange={(event) => {
                  const nextProvider = providers.find((provider) => provider.id === event.target.value) ?? null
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
              <select value={selectedModel ?? ''} onChange={(event) => setSelectedModel(event.target.value)}>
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
              提供商状态：{activeProvider.enabled ? '后台已配置 Key' : '后台未配置 Key'}，Base URL：{activeProvider.base_url || '默认官方地址'}
            </div>
          ) : null}

          <div className="action-grid">
            <button onClick={handleSearch} disabled={busyAction !== null}>
              {busyAction === 'search' ? '检索中...' : '1. 检索论文'}
            </button>
            <button onClick={handleExpand} disabled={busyAction !== null}>
              {busyAction === 'expand' ? '扩展中...' : '2. 扩展文献网络'}
            </button>
            <button onClick={handleExtraction} disabled={busyAction !== null}>
              {busyAction === 'extract' ? '抽取中...' : '3. 结构化抽取'}
            </button>
            <button className="primary-button" onClick={handleBuildReview} disabled={busyAction !== null}>
              {busyAction === 'review' ? '生成中...' : '4. 生成综述'}
            </button>
          </div>

          {error ? <div className="error-banner">{error}</div> : null}
        </section>

        <section className="panel timeline-panel">
          <div className="panel-heading">
            <h2>流程状态</h2>
            <p>每一步都会把数据写入本地数据库，便于后续调试和迭代。</p>
          </div>
          <div className="timeline">
            <article className={deferredState.search ? 'timeline-step active' : 'timeline-step'}>
              <span className="step-index">01</span>
              <div>
                <h3>检索与入库</h3>
                <p>{deferredState.search ? `已入库 ${deferredState.search.papers.length} 篇候选论文。` : '尚未执行关键词检索。'}</p>
              </div>
            </article>
            <article className={deferredState.network ? 'timeline-step active' : 'timeline-step'}>
              <span className="step-index">02</span>
              <div>
                <h3>文献网络扩展</h3>
                <p>
                  {deferredState.network
                    ? `已从 ${deferredState.network.seed_count} 篇种子论文扩展出 ${deferredState.network.citation_edges} 条引文边。`
                    : '尚未扩展引用与被引关系。'}
                </p>
              </div>
            </article>
            <article className={deferredState.paperDetail?.sections.length ? 'timeline-step active' : 'timeline-step'}>
              <span className="step-index">03</span>
              <div>
                <h3>PDF 全文解析</h3>
                <p>
                  {deferredState.paperDetail?.sections.length
                    ? `当前选中文章已解析 ${deferredState.paperDetail.sections.length} 个 section。`
                    : '可为选中文章上传 PDF，系统会自动切分全文 section。'}
                </p>
              </div>
            </article>
            <article className={deferredState.extraction ? 'timeline-step active' : 'timeline-step'}>
              <span className="step-index">04</span>
              <div>
                <h3>结构化证据抽取</h3>
                <p>
                  {deferredState.extraction
                    ? `已生成 ${deferredState.extraction.results.length} 条结构化抽取记录。`
                    : '尚未进行方法、材料、创新点和局限性抽取。'}
                </p>
              </div>
            </article>
            <article className={deferredState.review ? 'timeline-step active' : 'timeline-step'}>
              <span className="step-index">05</span>
              <div>
                <h3>综述与研究空白</h3>
                <p>
                  {deferredState.review
                    ? `已生成 ${deferredState.review.analysis.gap_hypotheses.length} 条研究空白假设。`
                    : '尚未根据证据生成综述草稿。'}
                </p>
              </div>
            </article>
          </div>
        </section>

        <section className="panel results-panel">
          <div className="panel-heading">
            <h2>候选论文</h2>
            <p>点击论文查看详情，并可为单篇论文上传 PDF 触发全文解析。</p>
          </div>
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
              <div className="empty-state">先执行检索，候选论文列表才会出现。</div>
            )}
          </div>
        </section>

        <section className="panel detail-panel">
          <div className="panel-heading">
            <h2>论文详情与 PDF 解析</h2>
            <p>这里展示当前选中文章的全文解析 section，以及最近一次抽取结果。</p>
          </div>
          {selectedPaper ? (
            <div className="review-layout">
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
              <article className="review-block">
                <div className="block-label">全文 Section</div>
                {deferredState.paperDetail?.sections.length ? (
                  <div className="section-list">
                    {deferredState.paperDetail.sections.map((section) => (
                      <article key={section.id} className="section-card">
                        <div className="paper-meta">
                          <span>{section.section_label}</span>
                          <span>chunk {section.chunk_index}</span>
                          <span>
                            p.{section.page_start ?? '?'}
                            {section.page_end && section.page_end !== section.page_start ? `-${section.page_end}` : ''}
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
              <article className="review-block">
                <div className="block-label">最新抽取</div>
                {deferredState.paperDetail?.latest_extraction ? (
                  <div className="signal-grid">
                    <div>
                      <h4>归一化方法</h4>
                      <ul>
                        {(deferredState.paperDetail.latest_extraction.normalized_methods || []).map((item) => (
                          <li key={item}>{item}</li>
                        ))}
                      </ul>
                    </div>
                    <div>
                      <h4>归一化材料</h4>
                      <ul>
                        {(deferredState.paperDetail.latest_extraction.normalized_materials || []).map((item) => (
                          <li key={item}>{item}</li>
                        ))}
                      </ul>
                    </div>
                    <div>
                      <h4>性能指标</h4>
                      <ul>
                        {(deferredState.paperDetail.latest_extraction.performance_metrics || []).map((item) => (
                          <li key={item}>{item}</li>
                        ))}
                      </ul>
                    </div>
                  </div>
                ) : (
                  <div className="empty-state">尚未为这篇论文生成结构化抽取。</div>
                )}
              </article>
            </div>
          ) : (
            <div className="empty-state">从左侧候选论文列表中选择一篇，即可查看详情并上传 PDF。</div>
          )}
        </section>

        <section className="panel extraction-panel">
          <div className="panel-heading">
            <h2>抽取信号</h2>
            <p>展示方法、材料、创新点、局限性和证据片段，便于快速构建综述底稿。</p>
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
                        {result.extraction.normalized_methods.length ? result.extraction.normalized_methods.map((item) => <li key={item}>{item}</li>) : <li>暂无</li>}
                      </ul>
                    </div>
                    <div>
                      <h4>规范化材料</h4>
                      <ul>
                        {result.extraction.normalized_materials.length ? result.extraction.normalized_materials.map((item) => <li key={item}>{item}</li>) : <li>暂无</li>}
                      </ul>
                    </div>
                    <div>
                      <h4>性能指标</h4>
                      <ul>
                        {result.extraction.performance_metrics.length ? result.extraction.performance_metrics.map((item) => <li key={item}>{item}</li>) : <li>暂无</li>}
                      </ul>
                    </div>
                    <div>
                      <h4>创新点</h4>
                      <ul>
                        {result.extraction.innovation.length ? result.extraction.innovation.map((item) => <li key={item}>{item}</li>) : <li>暂无</li>}
                      </ul>
                    </div>
                    <div>
                      <h4>局限性</h4>
                      <ul>
                        {result.extraction.limitations.length ? result.extraction.limitations.map((item) => <li key={item}>{item}</li>) : <li>暂无</li>}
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
              <div className="empty-state">执行结构化抽取后，这里会显示方法、材料、局限性和证据片段。</div>
            )}
          </div>
        </section>

        <section className="panel review-panel">
          <div className="panel-heading">
            <h2>综述与研究空白</h2>
            <p>这里展示综述提纲、综述初稿以及当前分析得到的研究空白假设。</p>
          </div>
          {deferredState.review ? (
            <div className="review-layout">
              <article className="review-block">
                <div className="block-label">综述提纲</div>
                <pre>{deferredState.review.outline_markdown}</pre>
              </article>
              <article className="review-block">
                <div className="block-label">综述草稿</div>
                <pre>{deferredState.review.review_markdown}</pre>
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
            <div className="empty-state">执行综述生成后，这里会显示提纲、草稿和研究空白分析。</div>
          )}
        </section>
      </main>
    </div>
  )
}

export default App
