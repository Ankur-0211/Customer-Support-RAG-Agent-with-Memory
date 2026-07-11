"""
One-time (or idempotent) CLI entrypoint for building the FAISS vector index
from knowledge_base/gigacorp_faq.md. Run this whenever the FAQ content changes:

    python ingest.py
"""
from src.ingestion.build_index import build_index

if __name__ == "__main__":
    build_index()