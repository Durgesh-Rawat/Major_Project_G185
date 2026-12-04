"""Embedding provider.

Primary: Sentence Transformers (default all-MiniLM-L6-v2), loaded lazily from the hub or from `model_path`.
Fallback: TF-IDF cosine (keyword-level, NOT semantic). The fallback is always reported through `backend`
so callers/UI can show that the semantic score is approximate.
"""
from __future__ import annotations

import logging
import threading

import numpy as np

from ..config import EmbeddingConfig
from .similarity import cosine_matrix

log = logging.getLogger("ai_engine.embeddings")


class EmbeddingUnavailable(RuntimeError):
    pass


class EmbeddingProvider:
    def __init__(self, config: EmbeddingConfig | None = None):
        self.config = config or EmbeddingConfig()
        self._model = None
        self._tried = False
        self.load_error: str | None = None
        self._lock = threading.Lock()

    # ---------------------------------------------------------------- loading
    def _load(self) -> None:
        with self._lock:
            if self._tried:
                return
            self._tried = True
            cfg = self.config
            source = cfg.model_path or cfg.model_name
            try:
                from sentence_transformers import SentenceTransformer  # heavy import (torch)

                kwargs = {}
                if cfg.cache_folder:
                    kwargs["cache_folder"] = cfg.cache_folder
                if cfg.local_files_only:
                    kwargs["local_files_only"] = True
                self._model = SentenceTransformer(source, **kwargs)
                log.info("Loaded embedding model %s", source)
            except Exception as exc:  # ImportError, OSError (offline), invalid path...
                self.load_error = f"{type(exc).__name__}: {str(exc)[:200]}"
                log.warning("Embedding model '%s' unavailable (%s)", source, self.load_error)
                if not cfg.allow_fallback:
                    raise EmbeddingUnavailable(self.load_error) from exc

    @property
    def available(self) -> bool:
        self._load()
        return self._model is not None

    @property
    def backend(self) -> str:
        self._load()
        if self._model is not None:
            return f"sentence-transformers:{self.config.model_path or self.config.model_name}"
        return "tfidf-fallback"

    @property
    def is_semantic(self) -> bool:
        return self.available

    # ---------------------------------------------------------------- encoding
    def encode(self, texts: list[str]) -> np.ndarray:
        self._load()
        if self._model is None:
            raise EmbeddingUnavailable(self.load_error or "model not loaded")
        return np.asarray(self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False))

    def similarity_matrix(self, a_texts: list[str], b_texts: list[str]) -> np.ndarray:
        """Cosine similarity matrix (len(a) x len(b))."""
        if not a_texts or not b_texts:
            return np.zeros((len(a_texts), len(b_texts)))
        self._load()
        if self._model is not None:
            return cosine_matrix(self.encode(a_texts), self.encode(b_texts))
        return self._tfidf_matrix(a_texts, b_texts)

    @staticmethod
    def _tfidf_matrix(a_texts: list[str], b_texts: list[str]) -> np.ndarray:
        from sklearn.feature_extraction.text import TfidfVectorizer

        vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True, min_df=1, token_pattern=r"(?u)\b[\w+#.]{2,}\b")
        try:
            m = vec.fit_transform([*a_texts, *b_texts])
        except ValueError:  # empty vocabulary
            return np.zeros((len(a_texts), len(b_texts)))
        a, b = m[: len(a_texts)], m[len(a_texts) :]
        return (a @ b.T).toarray()


_providers: dict[tuple, EmbeddingProvider] = {}
_providers_lock = threading.Lock()


def get_provider(config: EmbeddingConfig | None = None) -> EmbeddingProvider:
    """Process-wide provider per configuration (so the model is loaded once)."""
    cfg = config or EmbeddingConfig.from_env()
    key = (cfg.model_name, cfg.model_path, cfg.local_files_only, cfg.allow_fallback, cfg.cache_folder)
    with _providers_lock:
        if key not in _providers:
            _providers[key] = EmbeddingProvider(cfg)
        return _providers[key]
