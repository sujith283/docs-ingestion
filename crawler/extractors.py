import os, re, pathlib, urllib.parse
from typing import List, Dict, Any
from bs4 import BeautifulSoup
import trafilatura
from .utils import slug_anchor, H_TAGS

def extract_html_sections(url:str, html:str) -> Dict[str, Any]:
    """
    Return { 'url','title','h1','sections':[ {anchor, heading, level, text, code_blocks} ] }
    """
    soup = BeautifulSoup(html, "lxml")

    # Title
    title = (soup.title.string.strip() if soup.title and soup.title.string else "")

    # Try to isolate main content; fallback to body
    main = soup.find("main") or soup.body or soup
    # Keep code blocks verbatim
    for code in main.find_all(["pre","code"]):
        code.attrs["data-preserve"] = "1"
    # Remove nav/footer/aside
    for junk in main.find_all(["nav","footer","aside"]):
        junk.decompose()

    # Collect headings and text
    sections = []
    current = {"anchor": "", "heading": "", "level": 1, "paras": [], "codes": []}

    for node in main.descendants:
        if getattr(node, "name", None) in H_TAGS:
            # push previous
            if current["heading"]:
                sections.append({
                    "anchor": current["anchor"], "heading": current["heading"],
                    "level": current["level"], "text": "\n".join(current["paras"]).strip(),
                    "code_blocks": current["codes"]
                })
            head = node.get_text(" ", strip=True)
            anc = node.get("id") or slug_anchor(head)
            current = {"anchor": anc, "heading": head, "level": int(node.name[1]), "paras": [], "codes": []}
        elif getattr(node, "name", None) == "pre":
            if node.get("data-preserve") == "1":
                current["codes"].append(node.get_text())
        elif getattr(node, "name", None) is None:
            # NavigableString text
            txt = str(node).strip()
            if txt:
                current["paras"].append(txt)

    if current["heading"]:
        sections.append({
            "anchor": current["anchor"], "heading": current["heading"],
            "level": current["level"], "text": "\n".join(current["paras"]).strip(),
            "code_blocks": current["codes"]
        })

    # Fallback when no headings: one section with all content extracted by trafilatura
    if not sections:
        extracted = trafilatura.extract(html, include_comments=False, include_tables=True) or ""
        if extracted.strip():
            sections = [{
                "anchor": "",
                "heading": title or "Document",
                "level": 1,
                "text": extracted.strip(),
                "code_blocks": []
            }]

    h1 = next((s["heading"] for s in sections if s["level"] == 1), title)
    return {"url": url, "title": title, "h1": h1, "sections": sections}

def read_markdown_sections(base_url:str, fpath:str) -> Dict[str, Any]:
    text = pathlib.Path(fpath).read_text(encoding="utf-8", errors="ignore")
    # Split by ATX headings
    lines = text.splitlines()
    sections = []
    current = {"anchor": "", "heading": "", "level": 1, "paras": [], "codes": []}
    code_on = False
    for ln in lines:
        if ln.strip().startswith("```"):
            code_on = not code_on
            if code_on:
                current["codes"].append("")
            continue
        m = re.match(r"^(#{1,4})\s+(.+)", ln)
        if not code_on and m:
            if current["heading"]:
                sections.append({
                    "anchor": current["anchor"], "heading": current["heading"],
                    "level": current["level"], "text": "\n".join(current["paras"]).strip(),
                    "code_blocks": current["codes"]
                })
            level = len(m.group(1))
            head = m.group(2).strip()
            anc = slug_anchor(head)
            current = {"anchor": anc, "heading": head, "level": level, "paras": [], "codes": []}
        else:
            if code_on:
                current["codes"][-1] += ln + "\n"
            else:
                current["paras"].append(ln)

    if current["heading"]:
        sections.append({
            "anchor": current["anchor"], "heading": current["heading"],
            "level": current["level"], "text": "\n".join(current["paras"]).strip(),
            "code_blocks": current["codes"]
        })

    rel = os.path.relpath(fpath, start=os.path.commonpath([fpath, fpath]))
    url = urllib.parse.urljoin(base_url, rel.replace("\\","/"))
    title = sections[0]["heading"] if sections else os.path.basename(fpath)
    h1 = next((s["heading"] for s in sections if s["level"] == 1), title)
    return {"url": url, "title": title, "h1": h1, "sections": sections}
