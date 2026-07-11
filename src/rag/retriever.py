"""
Loads the persisted FAISS index and wraps similarity search with a score
threshold, so low-confidence retrievals can trigger a fallback instead of
feeding irrelevant context to the LLM.
"""
from pathlib import Path
from typing import List, Tuple

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document

from src.config import settings

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORSTORE_DIR = REPO_ROOT / "vectorstore"


def _get_embeddings():
    provider = settings.EMBEDDING_PROVIDER.lower()
    if provider == "local":
        from langchain_community.embeddings import HuggingFaceEmbeddings
        return HuggingFaceEmbeddings(
            model_name=f"sentence-transformers/{settings.LOCAL_EMBEDDING_MODEL}"
        )
    if provider == "gemini":
        from langchain_google_genai import GoogleGenerativeAIEmbeddings
        return GoogleGenerativeAIEmbeddings(
            model=settings.GEMINI_EMBEDDING_MODEL,
            google_api_key=settings.google_api_key,
        )
    raise ValueError(f"Unknown EMBEDDING_PROVIDER: {settings.EMBEDDING_PROVIDER}")


class Retriever:
    def __init__(self):
        if not VECTORSTORE_DIR.exists():
            raise RuntimeError(
                f"Vector store not found at {VECTORSTORE_DIR}. Run `python ingest.py` first."
            )
        embeddings = _get_embeddings()
        self.vectorstore = FAISS.load_local(
            str(VECTORSTORE_DIR), embeddings, allow_dangerous_deserialization=True
        )

    def retrieve(self, query: str) -> List[Tuple[Document, float]]:
        """
        Returns (document, score) pairs above the configured similarity
        threshold, up to TOP_K results. FAISS's default score is a distance
        (lower = more similar), so we keep raw scores and let the caller
        interpret them via SIMILARITY_THRESHOLD as a max-distance cutoff.
        """
        results = self.vectorstore.similarity_search_with_score(
            query, k=settings.TOP_K
        )
        filtered = [
            (doc, score) for doc, score in results
            if score <= settings.SIMILARITY_THRESHOLD
        ]
        return filtered if filtered else results[:1] if _is_close_enough(results) else []


def _is_close_enough(results) -> bool:
    """
    Safety net: if nothing passed the strict threshold but the best result
    is reasonably close, still surface it rather than forcing a fallback
    on borderline queries. Tune SIMILARITY_THRESHOLD in .env if this feels
    too permissive or too strict for your embedding model.
    """
    if not results:
        return False
    _, best_score = results[0]
    return best_score <= settings.SIMILARITY_THRESHOLD * 1.5