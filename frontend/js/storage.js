// storage.js
// ===============================
// หน้าที่:
//  - Local Storage ทั้งหมด
// ===============================


function saveChats() {

    localStorage.setItem(
        "chatHistory",
        JSON.stringify(chatHistory)
    );
}

function loadChats() {

    const data =
        localStorage.getItem(
            "chatHistory"
        );

    if (!data) {
        if (typeof renderHistory === 'function') renderHistory();
        return;
    }

    try {
        const parsed = JSON.parse(data);
        chatHistory = Array.isArray(parsed) ? parsed : [];
    } catch (_) {
        chatHistory = [];
    }

    if (typeof renderHistory === 'function') {
        renderHistory();
    }
}