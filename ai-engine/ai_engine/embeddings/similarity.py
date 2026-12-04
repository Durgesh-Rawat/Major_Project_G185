from __future__ import annotations

import numpy as np


def cosine_matrix(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Cosine similarity between every row of `a` and every row of `b`."""
    a = np.atleast_2d(np.asarray(a, dtype=float))
    b = np.atleast_2d(np.asarray(b, dtype=float))
    an = np.linalg.norm(a, axis=1, keepdims=True)
    bn = np.linalg.norm(b, axis=1, keepdims=True)
    an[an == 0] = 1.0
    bn[bn == 0] = 1.0
    return (a / an) @ (b / bn).T


def aggregate_chunk_similarity(sims: np.ndarray, top_k: int = 3) -> float:
    """Resume-vs-job similarity from per-chunk cosines: mean of the best `top_k` chunks.

    A resume is long and mixed (contact info, education, many projects); the best-matching chunks
    represent how relevant its most relevant parts are, and a handful of off-topic chunks do not drown them.
    """
    sims = np.asarray(sims, dtype=float).ravel()
    if sims.size == 0:
        return 0.0
    k = min(top_k, sims.size)
    return float(np.sort(sims)[-k:].mean())


def calibrate(cosine: float, floor: float, ceiling: float) -> float:
    """Linear map of raw cosine to 0..100 (clipped). floor -> 0, ceiling -> 100."""
    if ceiling <= floor:
        return float(max(0.0, min(100.0, cosine * 100)))
    return float(max(0.0, min(100.0, (cosine - floor) / (ceiling - floor) * 100)))
