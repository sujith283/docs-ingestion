# docs-ingestor

A production-ready ingestion tool to crawl official documentation sites, segment by headings,
embed with **MiniLM-L6-v2 (384-dim)**, and upsert vectors into **Pinecone** with rich metadata and stable IDs.

## Features
- Sitemap / Search-Index / Recursive crawling / Repo Markdown
- Robots.txt respect and per-host rate limiting
- Heading-based segmentation with code blocks preserved
- Sliding token windows for long sections (≈1k tokens, 12% overlap)
- Pinecone upsert with stable IDs and `product@version` namespaces

## Setup
1. `python -m venv .venv && source .venv/bin/activate`
2. `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and fill your Pinecone settings.
4. Edit `docs_sources.yaml` to list products and versions you want to ingest.
5. Run: `bash scripts/crawl_and_ingest.sh`

## Data Model
- **Namespace**: `product@version` (e.g., `react@18`)
- **Vector metadata**:
  - `url`, `title`, `anchor`, `section_heading`, `position`
  - `product`, `version`, `source_type`
  - `hash`, `fetched_at`, `text_preview`

## Stable IDs
IDs are deterministic: `host|path|anchor|position|hashprefix`
so re-ingestion updates the same vectors; unchanged content is cached.

## Notes
- Keep `allow_paths` tight for recursive crawling to avoid blog/search clutter.
- For Sphinx/MkDocs/Docusaurus, prefer `search_index` mode when available (cleanest URLs & sections).
- For private or rate-limited docs, set smaller concurrency and higher politeness.

## Refreshing
Re-run the same command periodically (e.g., weekly). Only changed content gets re-embedded (cache) and upserted.

