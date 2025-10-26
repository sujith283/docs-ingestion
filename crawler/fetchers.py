import re, asyncio, httpx, orjson, urllib.parse
from typing import Iterable, List, Dict, Set, Optional
from bs4 import BeautifulSoup
from .utils import canonicalize_url

HEADERS = lambda ua: {"User-Agent": ua, "Accept": "text/html,application/json;q=0.9,*/*;q=0.8"}

async def fetch_text(client:httpx.AsyncClient, url:str) -> Optional[str]:
    try:
        r = await client.get(url, timeout=30)
        r.raise_for_status()
        ct = r.headers.get("content-type","")
        if "text" in ct or "json" in ct or "javascript" in ct:
            return r.text
        return None
    except Exception:
        return None

async def load_sitemap_urls(client:httpx.AsyncClient, sitemap_url:str) -> List[str]:
    txt = await fetch_text(client, sitemap_url)
    if not txt: return []
    # naive parse of <loc> tags
    return re.findall(r"<loc>(.*?)</loc>", txt)

async def discover_from_sitemaps(client:httpx.AsyncClient, sitemap_urls:List[str]) -> List[str]:
    urls = set()
    for sm in sitemap_urls:
        locs = await load_sitemap_urls(client, sm)
        for u in locs:
            urls.add(canonicalize_url(u))
    return list(urls)

async def discover_from_searchindex(client:httpx.AsyncClient, index_url:str, base_url:str) -> List[str]:
    txt = await fetch_text(client, index_url)
    if not txt: return []
    urls:set[str] = set()
    # MkDocs: JSON with {"docs":[{"location":"...","title":"..."}]}
    try:
        data = orjson.loads(txt)
        docs = data.get("docs") or data.get("documents") or []
        for d in docs:
            loc = d.get("location") or d.get("loc")
            if not loc: continue
            full = urllib.parse.urljoin(base_url, loc)
            urls.add(canonicalize_url(full))
        if urls: return list(urls)
    except Exception:
        pass
    # Sphinx searchindex.js: window.Search.setIndex(...)
    m = re.search(r"Search\.setIndex\((\{.*\})\)", txt, re.S)
    if m:
        try:
            js = m.group(1)
            data = orjson.loads(js)
            # data["docnames"] plus data["filenames"]
            docnames = data.get("docnames") or []
            for dn in docnames:
                full = urllib.parse.urljoin(base_url, dn if dn.endswith(".html") else dn + ".html")
                urls.add(canonicalize_url(full))
        except Exception:
            pass
    # Docusaurus: search.json or Algolia feed (path list)
    if not urls:
        try:
            data = orjson.loads(txt)
            for item in data:
                loc = item.get("url") or item.get("loc")
                if loc:
                    urls.add(canonicalize_url(urllib.parse.urljoin(base_url, loc)))
        except Exception:
            pass
    return list(urls)

async def discover_recursive(client:httpx.AsyncClient, base_url:str, allow_paths:List[str], deny_paths:List[str], max_pages:int=5000) -> List[str]:
    from collections import deque
    seen:set[str] = set()
    q = deque([base_url])
    results:list[str] = []
    def allowed_path(u:str)->bool:
        p = urllib.parse.urlparse(u).path or "/"
        if any(p.startswith(d) for d in deny_paths): return False
        return any(p.startswith(a) for a in allow_paths) if allow_paths else True

    while q and len(results) < max_pages:
        url = q.popleft()
        if url in seen: continue
        seen.add(url)
        try:
            r = await client.get(url, timeout=20)
            if r.status_code != 200: continue
            results.append(canonicalize_url(url))
            soup = BeautifulSoup(r.text, "lxml")
            for a in soup.select("a[href]"):
                href = a["href"]
                nxt = urllib.parse.urljoin(url, href)
                if not nxt.startswith(base_url): continue
                if allowed_path(nxt):
                    if nxt not in seen:
                        q.append(nxt)
        except Exception:
            continue
    return results

def list_markdown_paths(local_docs_dir:str) -> List[str]:
    import os
    md = []
    for root, _, files in os.walk(local_docs_dir):
        for f in files:
            if f.lower().endswith((".md",".mdx",".markdown")):
                md.append(os.path.join(root, f))
    return md
