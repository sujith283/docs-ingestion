from typing import List, Dict, Any
import math

def token_estimate(text:str) -> int:
    # rough: 1 token ~ 4 chars in English for planning window size
    return max(1, len(text) // 4)

def window_segments(section:Dict[str,Any], target_tokens:int, overlap_ratio:float) -> List[Dict[str,Any]]:
    text = section["text"]
    if not text.strip():
        return []
    t = token_estimate(text)
    if t <= target_tokens:
        return [section | {"_window": 0}]
    # sliding windows on char length approximating tokens
    total = len(text)
    approx_per_token = max(1, len(text) // t)
    win_chars = target_tokens * approx_per_token
    step = int(win_chars * (1 - overlap_ratio))
    out = []
    i = 0
    w = 0
    while i < total:
        chunk = text[i:i+win_chars]
        if not chunk.strip(): break
        out.append({
            "anchor": section["anchor"],
            "heading": section["heading"],
            "level": section["level"],
            "text": chunk,
            "code_blocks": section.get("code_blocks", []),
            "_window": w
        })
        if i + win_chars >= total: break
        i += step
        w += 1
    return out

def segment_document(doc:Dict[str,Any], chunk_size_tokens:int, overlap_ratio:float) -> List[Dict[str,Any]]:
    segments = []
    pos = 0
    for sec in doc["sections"]:
        windows = window_segments(sec, chunk_size_tokens, overlap_ratio)
        for wseg in windows:
            seg = {
                "url": doc["url"],
                "title": doc["title"],
                "anchor": wseg["anchor"],
                "section_heading": wseg["heading"],
                "section_level": wseg["level"],
                "text": wseg["text"],
                "code_blocks": wseg.get("code_blocks", []),
                "position": pos
            }
            pos += 1
            segments.append(seg)
    return segments
