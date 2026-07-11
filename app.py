"""
Streamlit entrypoint for the GigaCorp Support Assistant. Owns UI rendering
and session state only -- all RAG/memory logic lives in src/.
"""
import streamlit as st

from src.config import settings
from src.rag.chain import RagChain
from src.memory.session_memory import SessionMemory

st.set_page_config(page_title="GigaCorp Support Assistant", page_icon="💬")
st.markdown("""
<style>
.chat-row { display: flex; margin: 8px 0; }
.chat-row.user { justify-content: flex-end; }
.chat-row.assistant { justify-content: flex-start; }

.bubble {
    max-width: 70%;
    padding: 10px 14px;
    border-radius: 14px;
    line-height: 1.4;
}
.bubble.user {
    background-color: #DCF2FF;
    border-bottom-right-radius: 4px;
}
.bubble.assistant {
    background-color: #F0F0F0;
    border-bottom-left-radius: 4px;
}

.suggestion-box {
    border: 1px solid #E0E0E0;
    border-radius: 10px;
    padding: 14px 16px;
    margin-bottom: 12px;
    background-color: #FAFAFA;
}
</style>
""", unsafe_allow_html=True)

EXAMPLE_QUESTIONS = [
    "Do you ship to India?",
    "How long do I have to return an item?",
    "What's included in the Premium tier?",
]


@st.cache_resource(show_spinner=False)
def load_chain():
    """
    Loaded once per server process: builds the FAISS-backed retriever and
    LLM client. Cached so we don't reload the index or reconnect on every
    Streamlit rerun (which happens on every user interaction).
    """
    return RagChain()


def get_chain():
    try:
        return load_chain(), None
    except Exception as e:
        return None, str(e)


def init_session_state():
    if "memory" not in st.session_state:
        st.session_state.memory = SessionMemory()
    if "display_history" not in st.session_state:
        # Separate from SessionMemory: this holds citations too, for rendering.
        st.session_state.display_history = []


import html as html_lib

def render_message(role, content, citations=None):
    safe_content = html_lib.escape(content).replace("\n", "<br>")
    st.markdown(
        f"""<div class="chat-row {role}">
                <div class="bubble {role}">{safe_content}</div>
            </div>""",
        unsafe_allow_html=True,
    )
    if citations:
        with st.expander("Sources"):
            for c in citations:
                st.markdown(
                    f"**{c.source}** — *{c.section}* (lines {c.start_line}-{c.end_line})"
                )


def handle_question(question: str, chain: RagChain):
    with st.spinner("Looking that up..."):
        response = chain.ask(question, st.session_state.memory)
    st.session_state.display_history.append(
        {"role": "user", "content": question, "citations": None}
    )
    st.session_state.display_history.append(
        {"role": "assistant", "content": response.answer, "citations": response.citations}
    )


def main():
    st.title("💬 GigaCorp Support Assistant")
    st.caption("Ask me about GigaCorp shipping, returns, business hours, or service tiers.")

    init_session_state()
    chain, error = get_chain()

    if error:
        st.error(
            f"Setup error: {error}\n\n"
            f"If this mentions a missing environment variable, check your .env "
            f"(local) or Secrets (deployed) configuration."
        )
        st.stop()

    col1, col2 = st.columns([5, 1])
    with col2:
        if st.button("Clear conversation"):
            st.session_state.memory.clear()
            st.session_state.display_history = []
            st.rerun()

    # Empty state: show example questions only before any conversation starts
    if not st.session_state.display_history:
        st.markdown('<div class="suggestion-box">', unsafe_allow_html=True)
        st.markdown("**Try asking:**")
        cols = st.columns(len(EXAMPLE_QUESTIONS))
        for i, q in enumerate(EXAMPLE_QUESTIONS):
            if cols[i].button(q, key=f"example_{i}"):
                handle_question(q, chain)
                st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)

    for msg in st.session_state.display_history:
        render_message(msg["role"], msg["content"], msg["citations"])

    user_input = st.chat_input("Type your question...")
    if user_input:
        handle_question(user_input, chain)
        st.rerun()


if __name__ == "__main__":
    main()