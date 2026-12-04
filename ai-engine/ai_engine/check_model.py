"""Sanity check for the embedding model:  python -m ai_engine.check_model"""
from .config import EmbeddingConfig
from .embeddings.embedding_model import get_provider


def main() -> int:
    cfg = EmbeddingConfig.from_env()
    cfg.allow_fallback = False
    try:
        prov = get_provider(cfg)
        sims = prov.similarity_matrix(
            ["Experienced Python backend developer building REST APIs with FastAPI and PostgreSQL."],
            ["We need a backend engineer to design web services in Python.", "Looking for a pastry chef to bake bread and cakes."])
    except Exception as exc:
        print(f"MODEL NOT AVAILABLE: {exc}\nSee ai-engine/README.md (Model setup).")
        return 1
    print(f"backend: {prov.backend}\nrelated job cosine:   {sims[0][0]:.3f}\nunrelated job cosine: {sims[0][1]:.3f}")
    ok = sims[0][0] > sims[0][1] + 0.2
    print("OK - related text scores clearly higher." if ok else "WARNING - unexpected similarity values.")
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
