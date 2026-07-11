"""
The orchestrator: condense -> retrieve -> answer. This is the one object
that ties the retriever, memory, and LLM together, per the SDD.
"""
from dataclasses import dataclass
from typing import List

from langchain_google_genai import ChatGoogleGenerativeAI

from src.config import settings
from src.rag.prompts import CONDENSE_QUESTION_PROMPT, ANSWER_SYSTEM_PROMPT
from src.rag.retriever import Retriever
from src.memory.session_memory import SessionMemory
from src.utils.citations import parse_citations, strip_citation_markers, Citation

FALLBACK_MESSAGE = (
    "I'm sorry, that's not covered in our FAQ. "
    "Please contact support@gigacorp.example for further help."
)

def _extract_text(llm_result) -> str:
    """
    Newer langchain-google-genai versions can return `content` as either a
    plain string or a list of content parts (e.g. [{"type": "text", "text": "..."}]).
    This normalizes both cases into a single string.
    """
    content = llm_result.content
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict):
                parts.append(part.get("text", ""))
        return "".join(parts).strip()
    return str(content).strip()

@dataclass
class ChainResponse:
    answer: str
    citations: List[Citation]


def _get_llm():
    return ChatGoogleGenerativeAI(
        model=settings.GEMINI_MODEL,
        google_api_key=settings.google_api_key,
        temperature=0.2,
    )


class RagChain:
    def __init__(self):
        self.retriever = Retriever()
        self.llm = _get_llm()

    def _condense_question(self, question: str, memory: SessionMemory) -> str:
        if not memory.turns:
            return question
        prompt = CONDENSE_QUESTION_PROMPT.format(
            chat_history=memory.as_prompt_text(), question=question
        )
        try:
            result = self.llm.invoke(prompt)
            condensed = _extract_text(result)
            return condensed if condensed else question
        except Exception as e:
            print(f"[chain] WARNING: condense step failed ({e}); using raw question")
            return question

    def ask(self, question: str, memory: SessionMemory) -> ChainResponse:
        if not question or not question.strip():
            return ChainResponse(answer="Please enter a question.", citations=[])

        try:
            standalone_question = self._condense_question(question, memory)
            retrieved = self.retriever.retrieve(standalone_question)

            if not retrieved:
                memory.add_turn(question, FALLBACK_MESSAGE)
                return ChainResponse(answer=FALLBACK_MESSAGE, citations=[])

            docs = [doc for doc, _score in retrieved]
            context = "\n\n".join(
                f"[chunk_id: {doc.metadata['chunk_id']}] {doc.page_content}" for doc in docs
            )

            answer_prompt = ANSWER_SYSTEM_PROMPT.format(
                context=context,
                chat_history=memory.as_prompt_text(),
                question=standalone_question,
            )
            result = self.llm.invoke(answer_prompt)
            raw_answer = _extract_text(result)

            citations = parse_citations(raw_answer, docs)
            clean_answer = strip_citation_markers(raw_answer)

            memory.add_turn(question, clean_answer)
            return ChainResponse(answer=clean_answer, citations=citations)

        except Exception as e:
            error_str = str(e).lower()
            if "quota" in error_str or "rate limit" in error_str or "429" in error_str:
                error_msg = (
                    "I'm getting a lot of requests right now and hit a rate limit. "
                    "Please wait a moment and try again."
                )
            else:
                error_msg = (
                    "Sorry, something went wrong answering that question. Please try again."
                )
            print(f"[chain] ERROR: {e}")
            return ChainResponse(answer=error_msg, citations=[])