from __future__ import annotations

from typing import Dict, List, Tuple

import numpy as np
import faiss


class SemanticIndex:
    """Índice FAISS exacto (IndexFlatIP) sobre vectores normalizados, unificado
    entre varios tipos de contenido ("kind"). Producto interno de vectores
    unitarios == similitud coseno."""

    def __init__(self, dim: int = 384):
        self.dim = dim
        self.index = faiss.IndexIDMap(faiss.IndexFlatIP(dim))
        self._id_to_entry: Dict[int, Tuple[str, str]] = {}  # id -> (kind, natural_key)

    def build(self, ids: List[int], kinds: List[str], keys: List[str], vectors: np.ndarray) -> None:
        vectors = np.ascontiguousarray(vectors.astype("float32"))
        self.index.add_with_ids(vectors, np.array(ids, dtype="int64"))
        self._id_to_entry.update({i: (k, key) for i, k, key in zip(ids, kinds, keys)})

    @property
    def ntotal(self) -> int:
        return self.index.ntotal

    def search(self, query_vector: np.ndarray, k: int = 5) -> List[Tuple[str, str, float]]:
        """Devuelve [(kind, natural_key, score), ...] ordenado por score descendente."""
        query_vector = np.ascontiguousarray(query_vector.astype("float32")).reshape(1, -1)
        scores, ids = self.index.search(query_vector, k)
        results = []
        for s, i in zip(scores[0], ids[0]):
            if i == -1:
                continue
            kind, key = self._id_to_entry[int(i)]
            results.append((kind, key, float(s)))
        return results
