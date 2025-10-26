from typing import List, Dict, Any
from datetime import datetime
import pinecone, numpy as np
from .config import settings
from .utils import stable_id

class PineWrapper:
    def __init__(self):
        pinecone.init(api_key=settings.PINECONE_API_KEY)
        self.index = pinecone.IndexHosted(
            index_name=settings.PINECONE_INDEX,
            cloud=settings.PINECONE_CLOUD,
            region=settings.PINECONE_REGION
        )

    def upsert_segments(self, segments:List[Dict[str,Any]], embeddings:np.ndarray, namespace:str):
        vectors = []
        now = datetime.utcnow().isoformat()
        for seg, vec in zip(segments, embeddings):
            content_hash = seg.get("hash","")
            _id = stable_id(seg["url"], seg["anchor"] or "", seg["position"], content_hash)
            meta = {
                "url": seg["url"],
                "title": seg["title"],
                "anchor": seg["anchor"] or "",
                "section_heading": seg["section_heading"],
                "position": seg["position"],
                "product": seg["product"],
                "version": seg["version"],
                "source_type": seg["source_type"],
                "hash": content_hash,
                "fetched_at": seg.get("fetched_at", now),
                "text_preview": (seg["text"][:320]).strip()
            }
            vectors.append({"id": _id, "values": vec.tolist(), "metadata": meta})

        # batch upsert
        B = 200
        for i in range(0, len(vectors), B):
            batch = vectors[i:i+B]
            self.index.upsert(vectors=batch, namespace=namespace)
