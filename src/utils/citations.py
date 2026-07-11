"""
Extracts [[chunk_id]] markers from the LLM's raw answer text and resolves
them against retrieved document metadata. Citations are never trusted as
free text from the LLM -- always resolved from the actual chunk metadata.
"""
import re
from dataclasses import dataclass
from typing import List

from langchain_core.documents import Document

CITATION_MARKER_RE = re.compile(r"\[\[([^\]]+)\]\]")


@dataclass
class Citation:
    chunk_id: str
    source: str
    section: str
    start_line: int
    end_line: int


def parse_citations(answer_text: str, retrieved_docs: List[Document]) -> List[Citation]:
    doc_lookup = {doc.metadata["chunk_id"]: doc for doc in retrieved_docs}

    seen = set()
    citations = []
    for match in CITATION_MARKER_RE.finditer(answer_text):
        chunk_id = match.group(1).strip()
        if chunk_id in seen:
            continue
        doc = doc_lookup.get(chunk_id)
        if doc is None:
            # LLM referenced a chunk_id we didn't actually retrieve -- skip
            # it rather than fabricate a citation.
            continue
        seen.add(chunk_id)
        meta = doc.metadata
        citations.append(
            Citation(
                chunk_id=chunk_id,
                source=meta["source"],
                section=meta["section"],
                start_line=meta["start_line"],
                end_line=meta["end_line"],
            )
        )
    return citations


def strip_citation_markers(answer_text: str) -> str:
    """Returns the answer text with [[chunk_id]] markers removed, for clean display."""
    return CITATION_MARKER_RE.sub("", answer_text).strip()