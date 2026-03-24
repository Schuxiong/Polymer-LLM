# System Design

## Goal

Build an evidence-grounded literature review system for polymer research.

The system should turn a user keyword into:

1. a relevant paper set
2. a citation-expanded literature network
3. structured evidence about methods, innovations, limitations, and gaps
4. a review draft whose claims can be traced back to source papers

## Product Definition

The project is not a generic chatbot over papers. It is a research workflow system with four responsibilities:

1. `retrieval`
2. `evidence extraction`
3. `corpus analysis`
4. `review synthesis`

That distinction matters because accuracy depends more on corpus construction and evidence handling than on the final writer model.

## End-to-End Flow

```text
keyword
-> query expansion
-> seed paper retrieval
-> citation / related work expansion
-> deduplication and ranking
-> PDF acquisition
-> full-text parsing
-> structured extraction
-> corpus analysis
-> review planning
-> section-level review generation
-> claim-to-source validation
```

## MVP Scope

The code in this repository implements a smaller but runnable first milestone:

```text
keyword
-> OpenAlex search
-> citation network expansion
-> local persistence
-> title/abstract extraction
-> structured evidence JSON
-> deterministic review synthesis
```

Why this scope:

- it keeps dependencies light
- it runs without proprietary datasets
- it is enough to validate the architecture
- it leaves a clean path to full-text and vector retrieval later

## Recommended Full Architecture

### 1. Retrieval Layer

Inputs:

- keyword
- optional year range
- optional sub-domain constraints

Responsibilities:

- generate expanded queries with synonyms, abbreviations, and material aliases
- retrieve seed papers from external scholarly APIs
- rank papers by relevance, recency, and scholarly influence

Recommended sources:

- OpenAlex for works and citation links
- Semantic Scholar for complementary graph fields
- Crossref for metadata normalization
- Unpaywall for open-access PDF links

### 2. Literature Network Layer

Graph entities:

- `Paper`
- `Author`
- `Venue`
- `Keyword`
- `Method`
- `Material`

Graph relations:

- `cites`
- `cited_by`
- `similar_to`
- `uses_method`
- `studies_material`
- `reports_property`

MVP storage:

- relational schema in SQLite or Postgres

Upgrade path:

- Neo4j for graph-native exploration
- Postgres + graph views if you want to keep operational simplicity

### 3. Full-Text Processing Layer

Responsibilities:

- acquire PDFs
- parse titles, sections, tables, and references
- segment the paper into evidence-friendly chunks

Recommended component:

- `GROBID`

Reason:

- PDF parsing quality is a much bigger source of downstream error than most people expect

### 4. Evidence Extraction Layer

Each paper should be converted into a structured record instead of a free-form summary.

Recommended extraction schema:

```json
{
  "research_problem": "...",
  "polymer_system": ["..."],
  "materials_components": ["..."],
  "synthesis_or_fabrication": ["..."],
  "characterization_methods": ["..."],
  "key_results": ["..."],
  "innovation": ["..."],
  "limitations": ["..."],
  "future_work": ["..."],
  "evidence_spans": [
    {
      "section": "...",
      "quote": "...",
      "page": 0
    }
  ]
}
```

Design rule:

- every extracted claim should be tied to an evidence span

### 5. Corpus Analysis Layer

Responsibilities:

- cluster papers into topical sub-areas
- count recurring methods and materials
- build time trends
- surface research gaps

Gap detection should combine:

- frequent limitations
- repeated future-work statements
- underexplored method-material combinations
- missing benchmark comparisons

### 6. Review Synthesis Layer

Responsibilities:

- create an outline first
- assign evidence bundles to each section
- generate section drafts with inline source references
- validate that each claim is supported

Output sections:

1. Background and scope
2. Taxonomy of polymer systems
3. Experimental and characterization methods
4. Main innovations and performance trends
5. Limitations and disagreements
6. Research gaps
7. Future directions

## Database Design

### MVP Tables

`papers`

- local primary key
- external paper id
- DOI
- title
- abstract
- year
- venue
- authors
- keywords
- citation count
- OA flags
- source metadata

`citation_edges`

- citing paper id
- cited external id
- cited local paper id if known
- relation type

`paper_extractions`

- paper id
- keyword
- extractor type
- model name
- extraction JSON

`review_runs`

- keyword
- outline markdown
- review markdown
- analysis JSON

### Production Upgrade

Add:

- embeddings
- parsed full-text sections
- tables / figures
- author disambiguation
- material and property canonicalization

## Ranking Strategy

For the first serious version, rank papers with a weighted score:

```text
score
= 0.45 * keyword relevance
+ 0.20 * citation influence
+ 0.15 * recency
+ 0.20 * semantic similarity
```

For polymer-specific use, add boosts for:

- papers with concrete experimental details
- benchmark comparisons
- strong materials/property reporting

## Evaluation

You need three kinds of evaluation, not one.

### Retrieval quality

- precision@k on known relevant papers
- recall against manually curated seed sets

### Extraction quality

- field-level accuracy on a labeled subset
- evidence alignment accuracy

### Review quality

- unsupported claim rate
- coverage of core subtopics
- expert usefulness score

## Build Order

1. Keyword search and paper persistence
2. Citation expansion
3. Structured extraction from abstracts
4. Deterministic review synthesis
5. Full-text parsing with GROBID
6. Vector search and reranking
7. Evidence-grounded LLM section generation

## Why This Design Works

This architecture avoids the main failure mode of literature-review agents: letting a model improvise over a weak corpus.

Instead, it enforces a stronger sequence:

- retrieve broadly
- extract structurally
- synthesize from evidence

That is the right way to make the final review both useful and auditable.
