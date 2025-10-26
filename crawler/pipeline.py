import asyncio, httpx, os, time, orjson, urllib.parse
from typing import Dict, Any, List
from tqdm import tqdm
from .config import settings
from .utils import RobotsCache, HostRateLimiter, canonicalize_url, sha256_text
from .fetchers import (
    discover_from_sitemaps, discover_from_searchindex, discover_recursive,
    fetch_text, list_markdown_paths
)
from .extractors import extract_html_sections, read_markdown_sections
from .segmenter import segment_document
from .embedder import MiniLMEmbedder
from .pine import PineWrapper

async def _fetch_html_guarded(client, robots, limiter, base, url):
    if not await robots.allowed(base, url): return None, None
    await limiter.acquire(url)
    try:
        html = await fetch_text(client, url)
        return url, html
    finally:
        limiter.release(url)

async def discover_urls(entry:Dict[str,Any]) -> List[str]:
    base_url = entry.get("base_url")
    mode = entry["mode"]
    async with httpx.AsyncClient(headers={"User-Agent": settings.USER_AGENT}) as client:
        if mode == "sitemap":
            return await discover_from_sitemaps(client, entry["sitemap_urls"])
        elif mode == "search_index":
            return await discover_from_searchindex(client, entry["search_index"], base_url)
        elif mode == "recursive":
            allow = entry.get("allow_paths", [])
            deny = entry.get("deny_paths", [])
            maxp = entry.get("max_pages", 5000)
            return await discover_recursive(client, base_url, allow, deny, maxp)
        elif mode == "repo_markdown":
            # handled later; here we return []
            return []
        else:
            return []

async def fetch_and_extract_http(entry:Dict[str,Any], urls:List[str]) -> List[Dict[str,Any]]:
    base_url = entry["base_url"]
    robots = RobotsCache(settings.USER_AGENT)
    limiter = HostRateLimiter(settings.HTTP_RATE_LIMIT_PER_HOST)
    docs = []
    async with httpx.AsyncClient(headers={"User-Agent": settings.USER_AGENT}) as client:
        tasks = [ _fetch_html_guarded(client, robots, limiter, base_url, u) for u in urls ]
        for fut in tqdm(asyncio.as_completed(tasks), total=len(tasks), desc="Fetch"):
            url, html = await fut
            if not html: continue
            doc = extract_html_sections(url, html)
            docs.append(doc)
    return docs

def extract_repo_markdown(entry:Dict[str,Any]) -> List[Dict[str,Any]]:
    base_url = entry["base_url"]
    local = entry["local_docs_dir"]
    fpaths = list_markdown_paths(local)
    out = []
    for f in fpaths:
        try:
            doc = read_markdown_sections(base_url, f)
            out.append(doc)
        except Exception:
            continue
    return out

def segments_with_meta(docs:List[Dict[str,Any]], entry:Dict[str,Any]) -> List[Dict[str,Any]]:
    segs = []
    for d in docs:
        s = segment_document(d, chunk_size_tokens=settings.CHUNK_SIZE_TOKENS, overlap_ratio=settings.CHUNK_OVERLAP_RATIO)
        for x in s:
            x["product"] = entry["product"]
            x["version"] = entry["version"]
            x["source_type"] = entry["mode"]
            # hash includes text + code blocks
            code_concat = "\n\n".join(x.get("code_blocks", []))
            xhash = sha256_text(x["text"] + "\n" + code_concat)
            x["hash"] = xhash
        segs.extend(s)
    return segs

def embed_and_upsert(segments:List[Dict[str,Any]], embedder:MiniLMEmbedder, pine:PineWrapper, namespace:str):
    # Prepare texts (append code blocks to help retrieval)
    payloads = []
    for s in segments:
        code = "\n\n".join(s.get("code_blocks", []))
        text = s["text"].strip()
        if code.strip():
            text = text + "\n\n```code\n" + code.strip() + "\n```"
        payloads.append(text)

    embs = embedder.embed_texts(payloads, batch_size=64)
    pine.upsert_segments(segments, embs, namespace=namespace)

async def run_entry(entry:Dict[str,Any], embedder:MiniLMEmbedder, pine:PineWrapper):
    mode = entry["mode"]
    product = entry["product"]
    version = entry["version"]
    namespace = f"{product}@{version}"

    if mode == "repo_markdown":
        docs = extract_repo_markdown(entry)
    else:
        discovered = await discover_urls(entry)
        docs = await fetch_and_extract_http(entry, discovered)

    segs = segments_with_meta(docs, entry)
    if not segs:
        print(f"[{namespace}] No segments extracted.")
        return
    embed_and_upsert(segs, embedder, pine, namespace)
    print(f"[{namespace}] Upserted {len(segs)} segments.")

async def run_all(entries:List[Dict[str,Any]]):
    embedder = MiniLMEmbedder(settings.EMBEDDING_MODEL)
    pine = PineWrapper()
    for e in entries:
        await run_entry(e, embedder, pine)
