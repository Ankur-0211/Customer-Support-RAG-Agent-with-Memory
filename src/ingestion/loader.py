"""
Loads the GigaCorp FAQ markdown file and splits it into citation-friendly
chunks. Each chunk keeps the exact source line range it was pulled from,
so citations are always resolved from real metadata, never guessed by the LLM.
"""
import os
import re
from dataclasses import dataclass
from typing import List

SECTION_HEADER_RE = re.compile(r"^##\s+(.*)$")
MAX_CHUNK_CHARS = 500  # soft cap; a section only splits further if it exceeds this


@dataclass
class Chunk:
    chunk_id: str
    source: str
    section: str
    start_line: int
    end_line: int
    text: str


def _group_lines_into_chunks(section_name, lines_with_numbers, source, section_index):
    """
    lines_with_numbers: list of (line_number, line_text) for this section's
    content lines (header excluded). Groups consecutive lines into chunks
    up to MAX_CHUNK_CHARS, preserving exact start/end line numbers.
    """
    chunks = []
    current_lines = []
    current_start = None
    chunk_counter = 0
    running_len = 0

    def flush():
        nonlocal current_lines, current_start, chunk_counter, running_len
        if not current_lines:
            return
        end_line = current_lines[-1][0]
        body = "\n".join(text for _, text in current_lines)
        chunk_text = f"{section_name}: {body}"
        chunk_id = f"{os.path.splitext(source)[0]}-s{section_index}-c{chunk_counter}"
        chunks.append(
            Chunk(
                chunk_id=chunk_id,
                source=source,
                section=section_name,
                start_line=current_start,
                end_line=end_line,
                text=chunk_text,
            )
        )
        chunk_counter += 1
        current_lines = []
        current_start = None
        running_len = 0

    for line_no, text in lines_with_numbers:
        if not text.strip():
            continue
        if current_start is None:
            current_start = line_no
        current_lines.append((line_no, text))
        running_len += len(text)
        if running_len >= MAX_CHUNK_CHARS:
            flush()
    flush()
    return chunks


def load_and_chunk(filepath: str) -> List[Chunk]:
    """
    Parses a markdown FAQ file into Chunk objects, one section becoming one
    or more chunks depending on length. Skips unreadable files with a
    warning rather than crashing ingestion entirely.
    """
    if not os.path.isfile(filepath):
        raise FileNotFoundError(f"Knowledge base file not found: {filepath}")

    source_name = os.path.basename(filepath)

    try:
        with open(filepath, "r", encoding="utf-8") as f:
            raw_lines = f.readlines()
    except (OSError, UnicodeDecodeError) as e:
        print(f"[loader] WARNING: could not read {filepath}: {e}")
        return []

    all_chunks: List[Chunk] = []
    current_section = None
    current_section_lines = []
    section_index = -1

    def flush_section():
        if current_section is not None and current_section_lines:
            all_chunks.extend(
                _group_lines_into_chunks(
                    current_section, current_section_lines, source_name, section_index
                )
            )

    for i, raw_line in enumerate(raw_lines, start=1):
        line = raw_line.rstrip("\n")
        header_match = SECTION_HEADER_RE.match(line)
        if header_match:
            flush_section()
            current_section_lines = []
            current_section = header_match.group(1).strip()
            section_index += 1
            continue
        if line.startswith("# "):
            continue  # top-level document title, not a citable section
        current_section_lines.append((i, line))

    flush_section()

    if not all_chunks:
        print(f"[loader] WARNING: no chunks produced from {filepath} — check formatting")

    return all_chunks


if __name__ == "__main__":
    from pathlib import Path

    kb_path = Path(__file__).resolve().parents[2] / "knowledge_base" / "gigacorp_faq.md"
    result = load_and_chunk(str(kb_path))
    for c in result:
        print(f"[{c.chunk_id}] {c.section} (lines {c.start_line}-{c.end_line})")
        print(f"    {c.text[:100]}...")