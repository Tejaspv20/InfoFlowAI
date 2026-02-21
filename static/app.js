/* ============================================================
   InfoFlow AI — Client Application v2.0
   Features: Chat, Multi-turn, Feedback, Conversation History,
             Export, Document Management, Category Filters
   ============================================================ */

const API = '';
let activeCategory = '';
let isProcessing = false;
let sessionId = generateId();
let conversationMessages = []; // For multi-turn context
let currentFeedbackQuery = '';

// ---- Helpers ----
function generateId() { return Date.now().toString(36) + Math.random().toString(36).slice(2, 8); }
function $(id) { return document.getElementById(id); }
function escapeHtml(s) { const d = document.createElement('div'); d.textContent = s; return d.innerHTML; }

// ---- DOM Refs ----
const messagesContainer = $('messagesContainer');
const messagesEl = $('messages');
const welcomeScreen = $('welcomeScreen');
const queryInput = $('queryInput');
const sendBtn = $('sendBtn');
const sidebar = $('sidebar');

// ---- Init ----
document.addEventListener('DOMContentLoaded', () => {
    loadStats();
    loadCategories();
    loadConversations();
    setupEvents();
});

function setupEvents() {
    // Send
    sendBtn.addEventListener('click', sendMessage);
    queryInput.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage(); } });
    queryInput.addEventListener('input', () => {
        queryInput.style.height = 'auto';
        queryInput.style.height = Math.min(queryInput.scrollHeight, 120) + 'px';
        sendBtn.disabled = !queryInput.value.trim() || isProcessing;
    });

    // Sidebar
    $('menuToggle').addEventListener('click', () => sidebar.classList.add('open'));
    $('sidebarClose').addEventListener('click', () => sidebar.classList.remove('open'));

    // Top bar actions
    $('btnNewChat').addEventListener('click', newChat);
    $('btnClearChat').addEventListener('click', clearChat);
    $('btnExportChat').addEventListener('click', exportChat);

    // Category clear
    $('clearCategory').addEventListener('click', () => {
        activeCategory = '';
        $('selectedCategory').style.display = 'none';
        document.querySelectorAll('.category-btn').forEach(b => b.classList.remove('active'));
        const allBtn = document.querySelector('.category-btn[data-category=""]');
        if (allBtn) allBtn.classList.add('active');
    });

    // Suggestion chips
    document.querySelectorAll('.suggestion-chip').forEach(chip => {
        chip.addEventListener('click', () => { queryInput.value = chip.dataset.query; sendBtn.disabled = false; sendMessage(); });
    });

    // Welcome cards
    document.querySelectorAll('.welcome-card').forEach(card => {
        card.addEventListener('click', () => { queryInput.value = card.dataset.query; sendBtn.disabled = false; sendMessage(); });
    });

    // Document modal
    $('btnManageDocs').addEventListener('click', openDocModal);
    $('docModalClose').addEventListener('click', closeDocModal);
    $('docModal').addEventListener('click', e => { if (e.target === $('docModal')) closeDocModal(); });
    $('uploadLink').addEventListener('click', () => $('fileInput').click());
    $('fileInput').addEventListener('change', e => handleFiles(e.target.files));

    const uploadArea = $('uploadArea');
    uploadArea.addEventListener('dragover', e => { e.preventDefault(); uploadArea.classList.add('drag-over'); });
    uploadArea.addEventListener('dragleave', () => uploadArea.classList.remove('drag-over'));
    uploadArea.addEventListener('drop', e => { e.preventDefault(); uploadArea.classList.remove('drag-over'); handleFiles(e.dataTransfer.files); });

    // Feedback modal
    $('feedbackModalClose').addEventListener('click', () => $('feedbackModal').classList.remove('active'));
    $('feedbackModal').addEventListener('click', e => { if (e.target === $('feedbackModal')) $('feedbackModal').classList.remove('active'); });
    $('sendFeedbackBtn').addEventListener('click', submitFeedbackComment);
}

// ============================================================
// CHAT
// ============================================================
async function sendMessage() {
    const query = queryInput.value.trim();
    if (!query || isProcessing) return;
    isProcessing = true;
    sendBtn.disabled = true;

    if (welcomeScreen) welcomeScreen.style.display = 'none';

    addMessage('user', query);
    conversationMessages.push({ role: 'user', content: query });

    queryInput.value = '';
    queryInput.style.height = 'auto';

    const typingEl = addTypingIndicator();

    try {
        const res = await fetch(`${API}/api/chat`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                query,
                category: activeCategory || null,
                session_id: sessionId,
                conversation_history: conversationMessages.slice(-6),
            }),
        });

        if (!res.ok) {
            const errData = await res.json().catch(() => ({}));
            throw new Error(errData.detail || `Server returned ${res.status}`);
        }

        const data = await res.json();
        typingEl.remove();

        addMessage('assistant', data.answer || 'No answer received.', data.sources, data.response_time, query);
        conversationMessages.push({ role: 'assistant', content: data.answer });

        // Save conversation
        saveConversation();
        loadStats();
    } catch (err) {
        typingEl.remove();
        addMessage('assistant', `⚠️ ${err.message || 'Failed to connect to the server. Please ensure the backend is running.'}`);
    }

    isProcessing = false;
    sendBtn.disabled = false;
}

function addMessage(role, content, sources = [], responseTime = null, query = '') {
    const msgDiv = document.createElement('div');
    msgDiv.className = `message ${role}`;

    const avatar = document.createElement('div');
    avatar.className = 'message-avatar';
    avatar.textContent = role === 'user' ? '👤' : '🤖';

    const body = document.createElement('div');
    body.className = 'message-body';

    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    contentDiv.innerHTML = renderMarkdown(content);

    // Sources
    if (sources && sources.length > 0) {
        const sourcesDiv = document.createElement('div');
        sourcesDiv.className = 'sources-list';
        sourcesDiv.innerHTML = `<div class="source-label">📎 ${sources.length} Source${sources.length > 1 ? 's' : ''}</div>`;
        sources.forEach(src => {
            const card = document.createElement('div');
            card.className = 'source-card';
            card.innerHTML = `
                <div class="source-header">
                    <span>📄 ${escapeHtml(src.filename)}</span>
                    <span class="source-relevance">${src.relevance}% match</span>
                </div>
                <div class="source-category">${escapeHtml(src.category)}</div>
                <div class="source-excerpt">${escapeHtml(src.excerpt)}</div>
            `;
            card.addEventListener('click', () => card.classList.toggle('expanded'));
            sourcesDiv.appendChild(card);
        });
        contentDiv.appendChild(sourcesDiv);
    }

    body.appendChild(contentDiv);

    // Response time + Feedback (for assistant messages)
    if (role === 'assistant' && responseTime !== null) {
        const timeBadge = document.createElement('div');
        timeBadge.className = 'response-time';
        timeBadge.textContent = `⚡ ${responseTime}s`;
        body.appendChild(timeBadge);

        const fbRow = document.createElement('div');
        fbRow.className = 'feedback-row';
        const btnUp = document.createElement('button');
        btnUp.className = 'feedback-btn';
        btnUp.innerHTML = '👍 Helpful';
        btnUp.addEventListener('click', () => { submitFeedback(query, 'up', btnUp, btnDown); });
        const btnDown = document.createElement('button');
        btnDown.className = 'feedback-btn';
        btnDown.innerHTML = '👎 Not helpful';
        btnDown.addEventListener('click', () => { openFeedbackModal(query, btnUp, btnDown); });
        fbRow.appendChild(btnUp);
        fbRow.appendChild(btnDown);
        body.appendChild(fbRow);
    }

    msgDiv.appendChild(avatar);
    msgDiv.appendChild(body);
    messagesEl.appendChild(msgDiv);
    scrollToBottom();
}

function addTypingIndicator() {
    const msgDiv = document.createElement('div');
    msgDiv.className = 'message assistant';
    msgDiv.innerHTML = `<div class="message-avatar">🤖</div><div class="message-body"><div class="message-content"><div class="typing-indicator"><div class="typing-dot"></div><div class="typing-dot"></div><div class="typing-dot"></div></div></div></div>`;
    messagesEl.appendChild(msgDiv);
    scrollToBottom();
    return msgDiv;
}

function scrollToBottom() { messagesContainer.scrollTop = messagesContainer.scrollHeight; }

// ============================================================
// MARKDOWN RENDERER
// ============================================================
function renderMarkdown(text) {
    if (!text) return '';
    let html = escapeHtml(text);
    html = html.replace(/^### (.+)$/gm, '<h4>$1</h4>');
    html = html.replace(/^## (.+)$/gm, '<h3>$1</h3>');
    html = html.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
    html = html.replace(/\*(.+?)\*/g, '<em>$1</em>');
    html = html.replace(/`([^`]+)`/g, '<code>$1</code>');
    html = html.replace(/^[-•] (.+)$/gm, '<li>$1</li>');
    html = html.replace(/(<li>.*<\/li>\n?)+/g, '<ul>$&</ul>');
    html = html.replace(/^\d+\. (.+)$/gm, '<li>$1</li>');
    html = html.replace(/\n\n/g, '</p><p>');
    html = html.replace(/\n/g, '<br>');
    html = `<p>${html}</p>`;
    html = html.replace(/<p><\/p>/g, '');
    return html;
}

// ============================================================
// FEEDBACK
// ============================================================
let pendingFeedbackBtnUp = null, pendingFeedbackBtnDown = null;

async function submitFeedback(query, rating, btnUp, btnDown) {
    try {
        await fetch(`${API}/api/feedback`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ query, rating }),
        });
        btnUp.classList.toggle('active-up', rating === 'up');
        btnDown.classList.toggle('active-down', rating === 'down');
        btnUp.style.pointerEvents = 'none';
        btnDown.style.pointerEvents = 'none';
    } catch (e) { /* silent */ }
}

function openFeedbackModal(query, btnUp, btnDown) {
    currentFeedbackQuery = query;
    pendingFeedbackBtnUp = btnUp;
    pendingFeedbackBtnDown = btnDown;
    $('feedbackComment').value = '';
    $('feedbackModal').classList.add('active');
}

async function submitFeedbackComment() {
    const comment = $('feedbackComment').value.trim();
    try {
        await fetch(`${API}/api/feedback`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ query: currentFeedbackQuery, rating: 'down', comment }),
        });
        if (pendingFeedbackBtnUp) pendingFeedbackBtnUp.style.pointerEvents = 'none';
        if (pendingFeedbackBtnDown) {
            pendingFeedbackBtnDown.classList.add('active-down');
            pendingFeedbackBtnDown.style.pointerEvents = 'none';
        }
    } catch (e) { /* silent */ }
    $('feedbackModal').classList.remove('active');
}

// ============================================================
// CONVERSATION HISTORY
// ============================================================
function newChat() {
    if (conversationMessages.length > 0) saveConversation();
    sessionId = generateId();
    conversationMessages = [];
    messagesEl.innerHTML = '';
    if (welcomeScreen) welcomeScreen.style.display = '';
    loadConversations();
}

function clearChat() {
    messagesEl.innerHTML = '';
    conversationMessages = [];
    if (welcomeScreen) welcomeScreen.style.display = '';
}

async function saveConversation() {
    if (conversationMessages.length === 0) return;
    try {
        await fetch(`${API}/api/conversations`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ session_id: sessionId, messages: conversationMessages }),
        });
        loadConversations();
    } catch (e) { /* silent */ }
}

async function loadConversations() {
    try {
        const res = await fetch(`${API}/api/conversations`);
        const data = await res.json();
        const list = $('conversationList');
        if (!data.conversations || data.conversations.length === 0) {
            list.innerHTML = '<div class="conv-empty">No conversations yet</div>';
            return;
        }
        list.innerHTML = data.conversations.slice(0, 10).map(c => `
            <div class="conv-item ${c.session_id === sessionId ? 'active' : ''}" data-sid="${c.session_id}">
                <div class="conv-icon">💬</div>
                <div class="conv-info">
                    <div class="conv-title">${escapeHtml(c.title)}</div>
                    <div class="conv-meta">${c.message_count} messages</div>
                </div>
                <button class="conv-delete" data-sid="${c.session_id}" title="Delete">✕</button>
            </div>
        `).join('');

        // Bind click events
        list.querySelectorAll('.conv-item').forEach(item => {
            item.addEventListener('click', (e) => {
                if (e.target.classList.contains('conv-delete')) return;
                loadConversation(item.dataset.sid);
            });
        });
        list.querySelectorAll('.conv-delete').forEach(btn => {
            btn.addEventListener('click', (e) => { e.stopPropagation(); deleteConversation(btn.dataset.sid); });
        });
    } catch (e) { /* silent */ }
}

async function loadConversation(sid) {
    try {
        const res = await fetch(`${API}/api/conversations/${sid}`);
        const data = await res.json();
        sessionId = sid;
        conversationMessages = data.messages || [];
        messagesEl.innerHTML = '';
        if (welcomeScreen) welcomeScreen.style.display = 'none';

        for (const msg of conversationMessages) {
            addMessageSimple(msg.role, msg.content);
        }
        loadConversations();
        scrollToBottom();
    } catch (e) { /* silent */ }
}

function addMessageSimple(role, content) {
    const msgDiv = document.createElement('div');
    msgDiv.className = `message ${role}`;
    const avatar = document.createElement('div');
    avatar.className = 'message-avatar';
    avatar.textContent = role === 'user' ? '👤' : '🤖';
    const body = document.createElement('div');
    body.className = 'message-body';
    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    contentDiv.innerHTML = renderMarkdown(content);
    body.appendChild(contentDiv);
    msgDiv.appendChild(avatar);
    msgDiv.appendChild(body);
    messagesEl.appendChild(msgDiv);
}

async function deleteConversation(sid) {
    try {
        await fetch(`${API}/api/conversations/${sid}`, { method: 'DELETE' });
        if (sid === sessionId) { sessionId = generateId(); conversationMessages = []; clearChat(); }
        loadConversations();
    } catch (e) { /* silent */ }
}

// ============================================================
// EXPORT
// ============================================================
function exportChat() {
    if (conversationMessages.length === 0) { alert('No messages to export.'); return; }
    let text = '=== InfoFlow AI — Chat Export ===\n';
    text += `Date: ${new Date().toLocaleString()}\n\n`;
    for (const msg of conversationMessages) {
        const role = msg.role === 'user' ? 'You' : 'InfoFlow AI';
        text += `[${role}]\n${msg.content}\n\n`;
    }
    const blob = new Blob([text], { type: 'text/plain' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `infoflow-chat-${new Date().toISOString().slice(0, 10)}.txt`;
    a.click();
    URL.revokeObjectURL(a.href);
}

// ============================================================
// STATS & CATEGORIES
// ============================================================
async function loadStats() {
    try {
        const res = await fetch(`${API}/api/stats`);
        const data = await res.json();
        $('statDocs').textContent = data.total_documents;
        $('statChunks').textContent = data.total_chunks;
        $('statCategories').textContent = data.categories;
        $('statQueries').textContent = data.total_queries;
    } catch (e) { /* silent */ }
}

async function loadCategories() {
    try {
        const res = await fetch(`${API}/api/categories`);
        const data = await res.json();
        const iconMap = {
            'Human Resources': '👥', 'IT Support': '💻', 'Company Info': '🏢',
            'Onboarding': '🚀', 'Training & Development': '📖', 'Holiday Calendar': '📅',
            'Security': '🔒', 'Finance & Expenses': '💰', 'General': '📁',
            'Work From Home': '🏠', 'Performance & Growth': '📊', 'DEI & Culture': '🌈',
            'Communication & Tools': '🔗', 'Legal & Compliance': '⚖️',
            'Engineering': '⚙️', 'Facilities': '🏗️',
        };
        const list = $('categoryList');
        list.innerHTML = `<button class="category-btn active" data-category=""><span class="cat-icon">📚</span> All Categories</button>`;
        data.categories.forEach(cat => {
            const btn = document.createElement('button');
            btn.className = 'category-btn';
            btn.dataset.category = cat;
            btn.innerHTML = `<span class="cat-icon">${iconMap[cat] || '📁'}</span> ${cat}`;
            btn.addEventListener('click', () => selectCategory(cat, btn));
            list.appendChild(btn);
        });
        list.querySelector('[data-category=""]').addEventListener('click', e => {
            activeCategory = '';
            $('selectedCategory').style.display = 'none';
            list.querySelectorAll('.category-btn').forEach(b => b.classList.remove('active'));
            e.currentTarget.classList.add('active');
        });
    } catch (e) { /* silent */ }
}

function selectCategory(cat, btn) {
    activeCategory = cat;
    $('selectedCategory').style.display = 'flex';
    $('selectedCategoryText').textContent = cat;
    $('categoryList').querySelectorAll('.category-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
}

// ============================================================
// DOCUMENT MANAGEMENT
// ============================================================
function openDocModal() { $('docModal').classList.add('active'); loadDocuments(); }
function closeDocModal() { $('docModal').classList.remove('active'); }

async function loadDocuments() {
    try {
        const res = await fetch(`${API}/api/documents`);
        const data = await res.json();
        const docs = data.documents;
        $('docCount').textContent = `${docs.length} document${docs.length !== 1 ? 's' : ''}`;
        if (docs.length === 0) { $('docList').innerHTML = '<div class="doc-list-empty">No documents indexed yet.</div>'; return; }
        const iconMap = { '.md': '📝', '.txt': '📄', '.pdf': '📕', '.csv': '📊' };
        $('docList').innerHTML = docs.map(doc => {
            const ext = '.' + doc.filename.split('.').pop().toLowerCase();
            return `<div class="doc-item" data-id="${doc.doc_id}">
                <div class="doc-icon">${iconMap[ext] || '📄'}</div>
                <div class="doc-info">
                    <div class="doc-name">${escapeHtml(doc.filename)}</div>
                    <div class="doc-meta">${doc.category} · ${doc.chunk_count} chunks · ${(doc.size / 1024).toFixed(1)} KB</div>
                </div>
                <button class="doc-delete" onclick="deleteDocument('${doc.doc_id}')" title="Delete">🗑️</button>
            </div>`;
        }).join('');
    } catch (e) { $('docList').innerHTML = '<div class="doc-list-empty">Failed to load documents.</div>'; }
}

async function deleteDocument(docId) {
    if (!confirm('Delete this document from the knowledge base?')) return;
    try { await fetch(`${API}/api/documents/${docId}`, { method: 'DELETE' }); loadDocuments(); loadStats(); loadCategories(); } catch (e) { alert('Failed to delete.'); }
}

async function handleFiles(fileList) {
    if (!fileList || fileList.length === 0) return;
    const formData = new FormData();
    Array.from(fileList).forEach(f => formData.append('files', f));
    $('uploadProgress').style.display = 'block';
    $('uploadProgressFill').style.width = '30%';
    $('uploadProgressText').textContent = `Uploading ${fileList.length} file(s)...`;
    try {
        $('uploadProgressFill').style.width = '60%';
        const res = await fetch(`${API}/api/upload`, { method: 'POST', body: formData });
        const data = await res.json();
        $('uploadProgressFill').style.width = '100%';
        let msg = data.message;
        if (data.errors && data.errors.length) msg += ' | Errors: ' + data.errors.map(e => e.filename + ': ' + e.error).join(', ');
        $('uploadProgressText').textContent = msg;
        setTimeout(() => { $('uploadProgress').style.display = 'none'; }, 3000);
        loadDocuments(); loadStats(); loadCategories();
    } catch (e) {
        $('uploadProgressFill').style.width = '100%';
        $('uploadProgressFill').style.background = 'var(--error)';
        $('uploadProgressText').textContent = 'Upload failed.';
        setTimeout(() => { $('uploadProgress').style.display = 'none'; $('uploadProgressFill').style.background = ''; }, 3000);
    }
    $('fileInput').value = '';
}
