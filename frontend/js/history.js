// history.js
// ===============================
// หน้าที่:
//  - เพิ่มประวัติ
//  - เปิดแชทเก่า
//  - ปักดาว Favorite / เปลี่ยนชื่อ / ลบประวัติแชท
//  - แสดงรายการด้านซ้าย
// ===============================

let chatHistory = [];
let editingChatId = null;

function _tr(key, fallback) {
    if (typeof t === 'function') {
        return t(key);
    }
    return fallback;
}

function getSortedChatHistory() {
    return [...chatHistory].sort((a, b) => {
        const favDiff = Number(Boolean(b.isFavorite)) - Number(Boolean(a.isFavorite));
        if (favDiff !== 0) return favDiff;
        const timeA = Number(a.updatedAt || a.id || 0);
        const timeB = Number(b.updatedAt || b.id || 0);
        return timeB - timeA;
    });
}

function updateClearHistoryButtonState() {
    const clearBtn = document.getElementById('clear-history-btn');
    if (clearBtn) {
        clearBtn.disabled = chatHistory.length === 0;
    }
}

function addHistory(chat) {
    if (typeof chat.isFavorite !== 'boolean') {
        chat.isFavorite = false;
    }
    if (!chat.updatedAt) {
        chat.updatedAt = Date.now();
    }
    chatHistory.push(chat);
    renderHistory();
    saveChats();
}

function toggleFavoriteChat(chatId) {
    const chat = chatHistory.find((c) => c.id === chatId);
    if (!chat) return;
    chat.isFavorite = !Boolean(chat.isFavorite);
    saveChats();
    renderHistory();
}

function renameChat(chatId, newTitle) {
    const chat = chatHistory.find((c) => c.id === chatId);
    if (!chat) return;
    const trimmed = (newTitle || '').trim();
    if (trimmed) {
        chat.title = trimmed;
        saveChats();
    }
    editingChatId = null;
    renderHistory();
}

function startRenameChat(chatId) {
    editingChatId = chatId;
    renderHistory();
}

function showConfirmDialog({ title, message, confirmLabel, cancelLabel }) {
    return new Promise((resolve) => {
        const backdrop = document.createElement('div');
        backdrop.className = 'confirm-modal-backdrop';

        const modal = document.createElement('div');
        modal.className = 'confirm-modal';
        modal.setAttribute('role', 'dialog');
        modal.setAttribute('aria-modal', 'true');

        const titleEl = document.createElement('h3');
        titleEl.className = 'confirm-modal-title';
        titleEl.textContent = title;

        const messageEl = document.createElement('p');
        messageEl.className = 'confirm-modal-message';
        messageEl.textContent = message;

        const actionsEl = document.createElement('div');
        actionsEl.className = 'confirm-modal-actions';

        const cancelBtn = document.createElement('button');
        cancelBtn.type = 'button';
        cancelBtn.className = 'confirm-modal-btn confirm-modal-cancel';
        cancelBtn.textContent = cancelLabel;

        const confirmBtn = document.createElement('button');
        confirmBtn.type = 'button';
        confirmBtn.className = 'confirm-modal-btn confirm-modal-danger';
        confirmBtn.textContent = confirmLabel;

        function cleanup(result) {
            document.removeEventListener('keydown', onKeyDown);
            backdrop.remove();
            resolve(result);
        }

        function onKeyDown(e) {
            if (e.key === 'Escape') {
                cleanup(false);
            }
        }

        cancelBtn.addEventListener('click', () => cleanup(false));
        confirmBtn.addEventListener('click', () => cleanup(true));
        backdrop.addEventListener('click', (e) => {
            if (e.target === backdrop) cleanup(false);
        });
        document.addEventListener('keydown', onKeyDown);

        actionsEl.appendChild(cancelBtn);
        actionsEl.appendChild(confirmBtn);
        modal.appendChild(titleEl);
        modal.appendChild(messageEl);
        modal.appendChild(actionsEl);
        backdrop.appendChild(modal);
        document.body.appendChild(backdrop);

        confirmBtn.focus();
    });
}

async function deleteChat(chatId) {
    const chat = chatHistory.find((c) => c.id === chatId);
    if (!chat) return;

    const confirmed = await showConfirmDialog({
        title: _tr('history.confirmDeleteTitle', 'ลบประวัติแชท'),
        message: _tr('history.confirmDeleteMessage', 'ต้องการลบแชท "{title}" ใช่หรือไม่?').replace(
            '{title}',
            chat.title || ''
        ),
        confirmLabel: _tr('history.confirmDelete', 'ลบ'),
        cancelLabel: _tr('history.cancel', 'ยกเลิก'),
    });

    if (!confirmed) return;

    chatHistory = chatHistory.filter((c) => c.id !== chatId);
    saveChats();
    renderHistory();

    if (typeof deleteSessionHistory === 'function' && chat.sessionId) {
        deleteSessionHistory(chat.sessionId).catch((err) => {
            console.warn('Failed to delete server session history:', err);
        });
    }

    if (typeof currentChat !== 'undefined' && currentChat && currentChat.id === chatId) {
        currentChat = null;
        if (typeof setActiveSidebar === 'function') {
            setActiveSidebar('newchat');
        }
        if (typeof loadPage === 'function') {
            loadPage('newchat');
        }
    }
}

async function clearAllChatHistory() {
    if (chatHistory.length === 0) return;

    const confirmed = await showConfirmDialog({
        title: _tr('history.confirmClearAllTitle', 'ล้างประวัติการแชททั้งหมด'),
        message: _tr('history.confirmClearAllMessage', 'ต้องการลบประวัติการแชททั้งหมดใช่หรือไม่?'),
        confirmLabel: _tr('history.confirmDelete', 'ลบ'),
        cancelLabel: _tr('history.cancel', 'ยกเลิก'),
    });

    if (!confirmed) return;

    chatHistory = [];
    editingChatId = null;
    saveChats();
    renderHistory();

    if (typeof clearAllServerHistory === 'function') {
        clearAllServerHistory().catch((err) => {
            console.warn('Failed to clear server chat history:', err);
        });
    }

    if (typeof setActiveSidebar === 'function') {
        setActiveSidebar('newchat');
    }
    if (typeof loadPage === 'function') {
        currentChat = null;
        loadPage('newchat');
    }
}

function setupHistoryActions() {
    const clearBtn = document.getElementById('clear-history-btn');
    if (clearBtn) {
        clearBtn.addEventListener('click', () => {
            clearAllChatHistory();
        });
    }
    updateClearHistoryButtonState();
}

function _createStarSvg(isFavorite) {
    return isFavorite
        ? '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>'
        : '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>';
}

function _createRenameSvg() {
    return '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.121 2.121 0 1 1 3 3L7 19l-4 1 1-4Z"/></svg>';
}

function _createDeleteSvg() {
    return '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>';
}

function renderHistory() {
    const historyList = document.getElementById('history-list');
    if (!historyList) return;

    historyList.innerHTML = '';
    updateClearHistoryButtonState();

    const sortedChats = getSortedChatHistory();
    if (sortedChats.length === 0) {
        const empty = document.createElement('div');
        empty.className = 'history-empty';
        empty.textContent = _tr('history.empty', 'ยังไม่มีประวัติการแชท');
        historyList.appendChild(empty);
        return;
    }

    sortedChats.forEach((chat) => {
        const item = document.createElement('div');
        item.classList.add('history-item');
        item.dataset.chatId = chat.id;

        if (typeof currentChat !== 'undefined' && currentChat && currentChat.id === chat.id) {
            item.classList.add('active');
        }

        if (editingChatId === chat.id) {
            const input = document.createElement('input');
            input.type = 'text';
            input.className = 'history-rename-input';
            input.value = chat.title || '';
            input.placeholder = _tr('history.renamePlaceholder', 'ชื่อแชทใหม่');

            let finished = false;
            const commitRename = (save) => {
                if (finished) return;
                finished = true;
                if (save) {
                    renameChat(chat.id, input.value);
                } else {
                    editingChatId = null;
                    renderHistory();
                }
            };

            input.addEventListener('click', (e) => e.stopPropagation());
            input.addEventListener('keydown', (e) => {
                if (e.key === 'Enter') {
                    e.preventDefault();
                    commitRename(true);
                } else if (e.key === 'Escape') {
                    e.preventDefault();
                    commitRename(false);
                }
            });
            input.addEventListener('blur', () => commitRename(true));

            item.appendChild(input);
            historyList.appendChild(item);

            requestAnimationFrame(() => {
                input.focus();
                input.select();
            });
            return;
        }

        const titleSpan = document.createElement('span');
        titleSpan.className = 'history-item-title';
        titleSpan.textContent = chat.title || '';
        titleSpan.title = chat.title || '';

        const actions = document.createElement('div');
        actions.className = 'history-actions';

        const isFav = Boolean(chat.isFavorite);
        const favBtn = document.createElement('button');
        favBtn.type = 'button';
        favBtn.className = `history-action-btn favorite-btn${isFav ? ' is-favorite' : ''}`;
        favBtn.title = isFav
            ? _tr('history.favoriteRemove', 'นำออกจากรายการโปรด')
            : _tr('history.favoriteAdd', 'ปักดาวรายการโปรด');
        favBtn.setAttribute('aria-label', favBtn.title);
        favBtn.innerHTML = _createStarSvg(isFav);
        favBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            toggleFavoriteChat(chat.id);
        });

        const renameBtn = document.createElement('button');
        renameBtn.type = 'button';
        renameBtn.className = 'history-action-btn rename-btn';
        renameBtn.title = _tr('history.rename', 'เปลี่ยนชื่อแชท');
        renameBtn.setAttribute('aria-label', renameBtn.title);
        renameBtn.innerHTML = _createRenameSvg();
        renameBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            startRenameChat(chat.id);
        });

        const deleteBtn = document.createElement('button');
        deleteBtn.type = 'button';
        deleteBtn.className = 'history-action-btn delete-btn';
        deleteBtn.title = _tr('history.delete', 'ลบแชทนี้');
        deleteBtn.setAttribute('aria-label', deleteBtn.title);
        deleteBtn.innerHTML = _createDeleteSvg();
        deleteBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            deleteChat(chat.id);
        });

        actions.appendChild(favBtn);
        actions.appendChild(renameBtn);
        actions.appendChild(deleteBtn);

        item.appendChild(titleSpan);
        item.appendChild(actions);

        item.addEventListener('click', () => {
            openChat(chat.id);
            setActiveHistory(chat.id);
        });

        historyList.appendChild(item);
    });
}

function setActiveHistory(chatId) {
    document
        .querySelectorAll('.history-item')
        .forEach((item) => item.classList.remove('active'));

    document
        .querySelectorAll('.sidebar-item')
        .forEach((item) => item.classList.remove('active'));

    const target = document.querySelector(`[data-chat-id="${chatId}"]`);

    if (target) {
        target.classList.add('active');
    }
}

async function openChat(chatId) {
    console.log('OPEN CHAT', chatId);
    const navigationToken = await loadPage('newchat');

    const chat = chatHistory.find((c) => c.id === chatId);

    if (!chat) return;

    if (navigationToken !== activeNavigationToken) return;

    currentChat = chat;

    setActiveHistory(chatId);

    const chatArea = document.getElementById('chat-area');
    if (!chatArea) return;

    chatArea.innerHTML = '';

    chat.messages.forEach((msg) => {
        const bubble = document.createElement('div');

        bubble.classList.add(
            msg.role === 'user' ? 'user-message' : 'bot-message'
        );

        if (msg.isWelcome) {
            bubble.dataset.welcomeBubble = 'true';
        }

        if (msg.role === 'bot') {
            bubble.innerHTML = msg.content.replace(/\n/g, '<br>');
        } else {
            bubble.textContent = msg.content;
        }

        chatArea.appendChild(bubble);
    });
}
