const chatArea = document.getElementById('chatArea');
const emptyState = document.getElementById('emptyState');
const messageInput = document.getElementById('messageInput');
const sendBtn = document.getElementById('sendBtn');
const tokenCounter = document.getElementById('tokenCounter');
const newChatBtn = document.getElementById('newChatBtn');

function formatTime() {
    return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

function hideEmptyState() {
    if (emptyState) emptyState.style.display = 'none';
}

function renderMessage(role, content) {
    hideEmptyState();
    const row = document.createElement('div');
    row.className = `msg-row ${role}`;

    const avatar = document.createElement('div');
    avatar.className = `avatar ${role === 'user' ? 'user' : 'bot'}`;
    avatar.textContent = role === 'user' ? '🧑' : '🤖';

    const wrap = document.createElement('div');
    wrap.className = 'bubble-wrap';

    const bubble = document.createElement('div');
    bubble.className = `bubble ${role}`;
    bubble.textContent = content;
    wrap.appendChild(bubble);

    const time = document.createElement('div');
    time.className = 'timestamp';
    time.textContent = formatTime();
    wrap.appendChild(time);

    if (role === 'user') {
        row.appendChild(wrap);
        row.appendChild(avatar);
    } else {
        row.appendChild(avatar);
        row.appendChild(wrap);
    }

    chatArea.appendChild(row);
    return wrap;
}

function renderCitations(wrap, citations) {
    if (!citations || citations.length === 0) return;

    const toggle = document.createElement('button');
    toggle.className = 'sources-toggle';
    toggle.textContent = 'Show sources';

    const panel = document.createElement('div');
    panel.className = 'sources-panel';
    citations.forEach(c => {
        const line = document.createElement('div');
        line.textContent = `${c.source} — "${c.section}" (lines ${c.start_line}-${c.end_line})`;
        panel.appendChild(line);
    });

    toggle.addEventListener('click', () => {
        panel.classList.toggle('open');
        toggle.textContent = panel.classList.contains('open') ? 'Hide sources' : 'Show sources';
    });

    wrap.appendChild(toggle);
    wrap.appendChild(panel);
}

function renderError(message) {
    hideEmptyState();
    const banner = document.createElement('div');
    banner.className = 'error-banner';
    banner.textContent = message;
    chatArea.appendChild(banner);
    chatArea.scrollTop = chatArea.scrollHeight;
}

function renderTypingIndicator() {
    hideEmptyState();
    const row = document.createElement('div');
    row.className = 'msg-row assistant';
    row.id = 'typingRow';

    const avatar = document.createElement('div');
    avatar.className = 'avatar bot';
    avatar.textContent = '🤖';

    const wrap = document.createElement('div');
    wrap.className = 'bubble-wrap';

    const bubble = document.createElement('div');
    bubble.className = 'bubble assistant';
    bubble.innerHTML = '<div class="typing-dots"><span></span><span></span><span></span></div>';
    wrap.appendChild(bubble);

    row.appendChild(avatar);
    row.appendChild(wrap);
    chatArea.appendChild(row);
    chatArea.scrollTop = chatArea.scrollHeight;
}

function removeTypingIndicator() {
    const row = document.getElementById('typingRow');
    if (row) row.remove();
}

async function sendMessage(text) {
    if (!text.trim()) return;

    renderMessage('user', text);
    chatArea.scrollTop = chatArea.scrollHeight;
    messageInput.value = '';
    updateTokenCounter();
    sendBtn.disabled = true;

    renderTypingIndicator();

    try {
        const res = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message: text })
        });
        const data = await res.json();

        removeTypingIndicator();

        if (!res.ok) {
            renderError(data.error || 'Something went wrong. Please try again.');
            return;
        }

        const wrap = renderMessage('assistant', data.answer);
        renderCitations(wrap, data.citations);
    } catch (err) {
        removeTypingIndicator();
        renderError('Network error. Please check your connection and try again.');
    } finally {
        sendBtn.disabled = false;
        chatArea.scrollTop = chatArea.scrollHeight;
    }
}

function updateTokenCounter() {
    const len = messageInput.value.length;
    tokenCounter.textContent = `${len} / 2000`;
}

sendBtn.addEventListener('click', () => sendMessage(messageInput.value));

messageInput.addEventListener('input', () => {
    updateTokenCounter();
    messageInput.style.height = 'auto';
    messageInput.style.height = messageInput.scrollHeight + 'px';
});

messageInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendMessage(messageInput.value);
    }
});

document.querySelectorAll('.suggestion-btn').forEach(btn => {
    btn.addEventListener('click', () => sendMessage(btn.dataset.question));
});

newChatBtn.addEventListener('click', async () => {
    await fetch('/api/clear', { method: 'POST' });
    chatArea.innerHTML = '';
    chatArea.appendChild(emptyState);
    emptyState.style.display = 'flex';
});