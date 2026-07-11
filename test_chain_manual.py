"""
Manual verification script for Phase 3. Run this directly:

    python test_chain_manual.py

Confirms:
1. Basic retrieval + answer + citations work.
2. Multi-turn memory correctly resolves "there" -> India.
3. An off-topic question triggers the fallback instead of hallucinating.
"""
from src.rag.chain import RagChain
from src.memory.session_memory import SessionMemory


def print_response(question, response):
    print(f"\nUser: {question}")
    print(f"Assistant: {response.answer}")
    if response.citations:
        print("Sources:")
        for c in response.citations:
            print(f"  - {c.source} — \"{c.section}\" (lines {c.start_line}-{c.end_line})")
    else:
        print("Sources: (none)")


if __name__ == "__main__":
    chain = RagChain()
    memory = SessionMemory()

    r1 = chain.ask("Do you ship to India?", memory)
    print_response("Do you ship to India?", r1)

    r2 = chain.ask("How much does it cost to ship there?", memory)
    print_response("How much does it cost to ship there?", r2)

    r3 = chain.ask("What's your policy on shipping live animals?", memory)
    print_response("What's your policy on shipping live animals?", r3)