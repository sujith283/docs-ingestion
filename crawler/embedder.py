from sentence_transformers import SentenceTransformer
import numpy as np, os, json, hashlib
from typing import List

class MiniLMEmbedder:
    def __init__(self, model_name:str, cache_dir:str=".emb_cache"):
        self.model = SentenceTransformer(model_name, trust_remote_code=True)
        self.cache_dir = cache_dir
        os.makedirs(cache_dir, exist_ok=True)

    def _cache_path(self, key:str) -> str:
        return os.path.join(self.cache_dir, f"{key}.npy")

    def _hash(self, text:str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def embed_texts(self, texts:List[str], batch_size:int=64) -> np.ndarray:
        # very light caching (per-chunk)
        vecs = []
        to_compute_idx = []
        cached = {}

        for i, t in enumerate(texts):
            h = self._hash(t)
            p = self._cache_path(h)
            if os.path.exists(p):
                cached[i] = np.load(p)
                vecs.append(cached[i])
            else:
                to_compute_idx.append(i)
                vecs.append(None)

        if to_compute_idx:
            batched = [texts[i] for i in to_compute_idx]
            embs = self.model.encode(batched, batch_size=batch_size, show_progress_bar=True, normalize_embeddings=True)
            for j, i in enumerate(to_compute_idx):
                h = self._hash(texts[i])
                p = self._cache_path(h)
                np.save(p, embs[j])
                vecs[i] = embs[j]

        return np.stack(vecs, axis=0)
