"""
Embeds chunks produced by loader.py and persists a FAISS index to
vectorstore/. Run via ingest.py at the repo root. Fails loudly on
embedding errors rather than writing a partial/corrupt index.
"""
import sys
from pathlib import Path

from langchain_core.documents import Document
from langchain_community.vectorstores import FAISS

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # repo root

from src.config import settings
from src.ingestion.loader import load_and_chunk

REPO_ROOT = Path(__file__).resolve().parents[2]
KB_PATH = REPO_ROOT / "knowledge_base" / "gigacorp_faq.md"
VECTORSTORE_DIR = REPO_ROOT / "vectorstore"


def get_embeddings():
    """
    Returns the configured embedding client. Defaults to Gemini; set
    EMBEDDING_PROVIDER=local in .env to use a fully free local model instead.
    """
    provider = settings.EMBEDDING_PROVIDER.lower()

    if provider == "local":
        from langchain_community.embeddings import HuggingFaceEmbeddings
        print(f"[build_index] Using local embedding model: {settings.LOCAL_EMBEDDING_MODEL}")
        return HuggingFaceEmbeddings(
            model_name=f"sentence-transformers/{settings.LOCAL_EMBEDDING_MODEL}"
        )

    if provider == "gemini":
        from langchain_google_genai import GoogleGenerativeAIEmbeddings
        print(f"[build_index] Using Gemini embedding model: {settings.GEMINI_EMBEDDING_MODEL}")
        return GoogleGenerativeAIEmbeddings(
            model=settings.GEMINI_EMBEDDING_MODEL,
            google_api_key=settings.google_api_key,
        )

    raise ValueError(f"Unknown EMBEDDING_PROVIDER: {settings.EMBEDDING_PROVIDER}")


def build_index():
    print(f"[build_index] Loading and chunking: {KB_PATH}")
    chunks = load_and_chunk(str(KB_PATH))

    if not chunks:
        raise RuntimeError(
            "No chunks were produced from the knowledge base. Refusing to build an empty index."
        )

    print(f"[build_index] Produced {len(chunks)} chunks. Embedding now...")

    documents = [
        Document(
            page_content=chunk.text,
            metadata={
                "chunk_id": chunk.chunk_id,
                "source": chunk.source,
                "section": chunk.section,
                "start_line": chunk.start_line,
                "end_line": chunk.end_line,
            },
        )
        for chunk in chunks
    ]

    try:
        embeddings = get_embeddings()
        vectorstore = FAISS.from_documents(documents, embeddings)
    except Exception as e:
        raise RuntimeError(
            f"Embedding/index build failed: {e}. No partial index was written. "
            f"Check your API key/quota, or set EMBEDDING_PROVIDER=local in .env."
        ) from e

    VECTORSTORE_DIR.mkdir(parents=True, exist_ok=True)
    vectorstore.save_local(str(VECTORSTORE_DIR))

    print(f"[build_index] Saved FAISS index to {VECTORSTORE_DIR}")
    print("[build_index] Chunk summary:")
    for chunk in chunks:
        print(f"  - {chunk.chunk_id}: {chunk.section} (lines {chunk.start_line}-{chunk.end_line})")


if __name__ == "__main__":
    build_index()