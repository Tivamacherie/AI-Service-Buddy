// utils.js
// ===============================
// หน้าที่:
//  - จัดการฟังก์ชันพื้นฐานและระบบภาษา (TH / EN)
// ===============================

const LANGUAGE_STORAGE_KEY = 'aiServiceBuddyLang';

const I18N = {
    th: {
        'nav.newChat': 'แชทใหม่',
        'nav.dashboard': 'แดชบอร์ด',
        'nav.hotsearch': 'คำค้นหายอดฮิต',
        'nav.history': 'ประวัติ',
        'history.clearAll': 'ล้างทั้งหมด',
        'history.clearAllTitle': 'ล้างประวัติการแชททั้งหมด',
        'history.empty': 'ยังไม่มีประวัติการแชท',
        'history.favoriteAdd': 'ปักดาวรายการโปรด',
        'history.favoriteRemove': 'นำออกจากรายการโปรด',
        'history.rename': 'เปลี่ยนชื่อแชท',
        'history.delete': 'ลบแชทนี้',
        'history.renamePlaceholder': 'ชื่อแชทใหม่',
        'history.confirmDeleteTitle': 'ลบประวัติแชท',
        'history.confirmDeleteMessage': 'ต้องการลบแชท "{title}" ใช่หรือไม่?',
        'history.confirmClearAllTitle': 'ล้างประวัติการแชททั้งหมด',
        'history.confirmClearAllMessage': 'ต้องการลบประวัติการแชททั้งหมดใช่หรือไม่? การกระทำนี้ไม่สามารถย้อนกลับได้',
        'history.cancel': 'ยกเลิก',
        'history.confirmDelete': 'ลบ',
        'chat.welcome': 'สวัสดีครับ ผมเป็นช่างที่ปรึกษาสำหรับช่างหน้างาน\nส่งอาการและข้อมูลที่ตรวจมาแล้วได้เลย เดี๋ยวผมช่วยวางแผนเช็กก่อนซ่อมให้เป็นขั้นตอน',
        'chat.quickPrompts': [
            'รถสตาร์ทไม่ติด ควรเช็คจุดไหนก่อน',
            'ไฟเครื่องโชว์ ขับต่อได้ไหม',
            'แอร์ไม่เย็น น่าจะเสียที่อะไร',
            'รถสั่นตอนออกตัว เกิดจากอะไร',
            'เบรกแล้วมีเสียงดัง ต้องเช็คอะไร',
        ],
        'chat.inputPlaceholder': 'อธิบายอาการรถ เช่น สตาร์ทติดยากตอนเช้า',
        'chat.send': 'ส่ง',
        'chat.backendError': 'เชื่อมต่อ Backend ไม่สำเร็จ',
        'hotsearch.title': 'คำค้นหายอดฮิต',
        'hotsearch.timesSuffix': 'ครั้ง',
        'hotsearch.loadError': 'ไม่สามารถโหลดข้อมูลได้',
        'hotsearch.empty': 'ยังไม่มีข้อมูลคำค้นหา',
        'dashboard.title': 'แดชบอร์ด',
        'dashboard.subtitle': 'ภาพรวมการใช้งานระบบ',
        'dashboard.refresh': 'รีเฟรช',
        'dashboard.refreshTitle': 'รีเฟรชข้อมูล',
        'dashboard.loading': 'กำลังโหลดข้อมูล...',
        'dashboard.errorLoad': 'ไม่สามารถโหลดข้อมูลแดชบอร์ดได้',
        'dashboard.retry': 'ลองใหม่',
        'dashboard.statTotalChats': 'จำนวนการสนทนาทั้งหมด',
        'dashboard.statTotalSessions': 'จำนวนผู้ใช้งาน (เซสชัน)',
        'dashboard.statTotalSearches': 'จำนวนการค้นหาทั้งหมด',
        'dashboard.statUniqueKeywords': 'คำค้นหาที่ไม่ซ้ำ',
        'dashboard.chartDailyUsage': 'การใช้งานรายวัน (7 วัน)',
        'dashboard.chartDailySearches': 'การค้นหารายวัน (7 วัน)',
        'dashboard.chartHourlyUsage': 'การใช้งานตามชั่วโมง (7 วัน)',
        'dashboard.chartTopSearches': 'คำค้นหายอดนิยม (Top Searches)',
        'dashboard.chartSourceBreakdown': 'แหล่งที่มาของคำตอบ',
        'dashboard.noUsageData': 'ยังไม่มีข้อมูลการใช้งาน',
        'dashboard.noSearchData': 'ยังไม่มีข้อมูลการค้นหา',
        'dashboard.noSourceData': 'ยังไม่มีข้อมูลแหล่งที่มา',
        'dashboard.chartError': 'ไม่สามารถแสดงกราฟได้',
        'dashboard.cannotLoad': 'ไม่สามารถโหลดข้อมูลได้',
        'dashboard.chatCountLabel': 'จำนวนการสนทนา',
        'dashboard.searchCountLabel': 'จำนวนการค้นหา',
        'dashboard.lastUpdatedPrefix': 'อัปเดตล่าสุด:',
        'aiLimit.buttonTitle': 'เช็คลิมิตและการใช้ Token ของ AI',
        'aiLimit.title': 'สถานะและการใช้ Token AI',
        'aiLimit.dashboardTitle': 'สถานะและการใช้ Token ของ AI',
        'aiLimit.refresh': 'รีเฟรช',
        'aiLimit.statusOk': 'พร้อมใช้งาน',
        'aiLimit.statusWarning': 'ใกล้ถึงลิมิต',
        'aiLimit.statusLimit': 'ติดลิมิต / หมดโควตา',
        'aiLimit.statusNotConfigured': 'ยังไม่ตั้งค่า API key',
        'aiLimit.model': 'โมเดล',
        'aiLimit.tokensToday': 'Token ใช้ไปวันนี้',
        'aiLimit.tokensTotal': 'Token สะสมทั้งหมด',
        'aiLimit.limitLabel': 'ลิมิต / คงเหลือ',
        'aiLimit.rateLimitLabel': 'สถานะติดลิมิต',
        'aiLimit.maxOutput': 'ลิมิตต่อครั้ง',
        'aiLimit.keyLimit': 'ลิมิตเครดิตคีย์',
        'aiLimit.unlimited': 'ไม่จำกัด (ตามเครดิตบัญชี)',
        'aiLimit.freeTier': 'Free Tier',
        'aiLimit.rateLimitHits': 'ติดลิมิต (429/402)',
        'aiLimit.times': 'ครั้ง',
        'aiLimit.requests': 'คำขอ',
        'aiLimit.normal': 'ปกติ',
        'aiLimit.hitLimit': 'ติดลิมิต',
        'aiLimit.noKey': 'ไม่มีคีย์',
        'aiLimit.loadError': 'ไม่สามารถโหลดสถานะ AI ได้',
        'aiLimit.usedPrefix': 'ใช้ไป',
        'aiLimit.remainingPrefix': 'คงเหลือ',
    },
    en: {
        'nav.newChat': 'New Chat',
        'nav.dashboard': 'Dashboard',
        'nav.hotsearch': 'Hot Search',
        'nav.history': 'History',
        'history.clearAll': 'Clear all',
        'history.clearAllTitle': 'Clear all chat history',
        'history.empty': 'No chat history yet',
        'history.favoriteAdd': 'Add to favorites',
        'history.favoriteRemove': 'Remove from favorites',
        'history.rename': 'Rename chat',
        'history.delete': 'Delete chat',
        'history.renamePlaceholder': 'New chat title',
        'history.confirmDeleteTitle': 'Delete Chat',
        'history.confirmDeleteMessage': 'Delete "{title}"?',
        'history.confirmClearAllTitle': 'Clear All Chat History',
        'history.confirmClearAllMessage': 'Delete all chat history? This action cannot be undone.',
        'history.cancel': 'Cancel',
        'history.confirmDelete': 'Delete',
        'chat.welcome': 'Hello! I am your workshop service advisor.\nShare the symptoms and what you have checked so far, and I will help plan the diagnostic steps.',
        'chat.quickPrompts': [
            'Car won\'t start, what should I check first?',
            'Check engine light is on, is it safe to drive?',
            'AC is not cooling, what is likely faulty?',
            'Car vibrates on takeoff, what causes it?',
            'Brakes make noise, what should I inspect?',
        ],
        'chat.inputPlaceholder': 'Describe the car issue, e.g. hard to start in the morning',
        'chat.send': 'Send',
        'chat.backendError': 'Unable to connect to backend',
        'hotsearch.title': 'Hot Search',
        'hotsearch.timesSuffix': 'times',
        'hotsearch.loadError': 'Unable to load data',
        'hotsearch.empty': 'No search data yet',
        'dashboard.title': 'Dashboard',
        'dashboard.subtitle': 'System Usage Overview',
        'dashboard.refresh': 'Refresh',
        'dashboard.refreshTitle': 'Refresh data',
        'dashboard.loading': 'Loading data...',
        'dashboard.errorLoad': 'Unable to load dashboard data',
        'dashboard.retry': 'Retry',
        'dashboard.statTotalChats': 'Total Conversations',
        'dashboard.statTotalSessions': 'Total Users (Sessions)',
        'dashboard.statTotalSearches': 'Total Searches',
        'dashboard.statUniqueKeywords': 'Unique Keywords',
        'dashboard.chartDailyUsage': 'Daily Usage (7 Days)',
        'dashboard.chartDailySearches': 'Daily Searches (7 Days)',
        'dashboard.chartHourlyUsage': 'Hourly Usage (7 Days)',
        'dashboard.chartTopSearches': 'Top Searches',
        'dashboard.chartSourceBreakdown': 'Answer Sources',
        'dashboard.noUsageData': 'No usage data yet',
        'dashboard.noSearchData': 'No search data yet',
        'dashboard.noSourceData': 'No source data yet',
        'dashboard.chartError': 'Unable to display chart',
        'dashboard.cannotLoad': 'Unable to load data',
        'dashboard.chatCountLabel': 'Conversations',
        'dashboard.searchCountLabel': 'Searches',
        'dashboard.lastUpdatedPrefix': 'Last updated:',
        'aiLimit.buttonTitle': 'Check AI token usage & limit',
        'aiLimit.title': 'AI Token Usage & Limit',
        'aiLimit.dashboardTitle': 'AI Token Usage & Limit',
        'aiLimit.refresh': 'Refresh',
        'aiLimit.statusOk': 'Ready',
        'aiLimit.statusWarning': 'Near Limit',
        'aiLimit.statusLimit': 'Limit Reached',
        'aiLimit.statusNotConfigured': 'API Key Not Set',
        'aiLimit.model': 'Model',
        'aiLimit.tokensToday': 'Tokens Today',
        'aiLimit.tokensTotal': 'Total Tokens',
        'aiLimit.limitLabel': 'Limit / Remaining',
        'aiLimit.rateLimitLabel': 'Rate Limit Status',
        'aiLimit.maxOutput': 'Max Output / Reply',
        'aiLimit.keyLimit': 'Key Credit Limit',
        'aiLimit.unlimited': 'Unlimited (Account balance)',
        'aiLimit.freeTier': 'Free Tier',
        'aiLimit.rateLimitHits': 'Rate Limit Hits (429/402)',
        'aiLimit.times': 'hits',
        'aiLimit.requests': 'calls',
        'aiLimit.normal': 'Normal',
        'aiLimit.hitLimit': 'Limited',
        'aiLimit.noKey': 'No Key',
        'aiLimit.loadError': 'Unable to load AI status',
        'aiLimit.usedPrefix': 'Used',
        'aiLimit.remainingPrefix': 'Remaining',
    },
};

function getCurrentLanguage() {
    const saved = (localStorage.getItem(LANGUAGE_STORAGE_KEY) || 'th').toLowerCase();
    return saved === 'en' ? 'en' : 'th';
}

function t(key) {
    const lang = getCurrentLanguage();
    const dict = I18N[lang] || I18N.th;
    if (Object.prototype.hasOwnProperty.call(dict, key)) {
        return dict[key];
    }
    return I18N.th[key] || key;
}

function applyStaticTranslations(root = document) {
    const lang = getCurrentLanguage();
    document.documentElement.lang = lang;

    root.querySelectorAll('[data-i18n]').forEach((el) => {
        const key = el.getAttribute('data-i18n');
        if (key) {
            el.textContent = t(key);
        }
    });

    root.querySelectorAll('[data-i18n-placeholder]').forEach((el) => {
        const key = el.getAttribute('data-i18n-placeholder');
        if (key) {
            el.setAttribute('placeholder', t(key));
        }
    });

    root.querySelectorAll('[data-i18n-title]').forEach((el) => {
        const key = el.getAttribute('data-i18n-title');
        if (key) {
            el.setAttribute('title', t(key));
        }
    });

    document.querySelectorAll('.lang-btn[data-lang]').forEach((btn) => {
        btn.classList.toggle('active', btn.dataset.lang === lang);
    });
}

function setCurrentLanguage(lang) {
    const normalized = lang === 'en' ? 'en' : 'th';
    localStorage.setItem(LANGUAGE_STORAGE_KEY, normalized);
    applyStaticTranslations(document);

    if (typeof refreshChatLanguage === 'function') {
        refreshChatLanguage();
    }

    if (typeof renderHistory === 'function') {
        renderHistory();
    }

    if (typeof renderAiLimitIndicator === 'function' && latestAiStatus) {
        renderAiLimitIndicator(latestAiStatus);
    }

    if (typeof currentPage !== 'undefined') {
        if (currentPage === 'dashboard') {
            if (typeof destroyCharts === 'function') destroyCharts();
            if (typeof loadDashboard === 'function') loadDashboard();
        } else if (currentPage === 'hotsearch') {
            if (typeof loadHotSearch === 'function') loadHotSearch();
        }
    }
}

function setupLanguageSwitcher() {
    applyStaticTranslations(document);
    document.querySelectorAll('.lang-btn[data-lang]').forEach((btn) => {
        btn.addEventListener('click', () => {
            const targetLang = btn.dataset.lang;
            if (targetLang && targetLang !== getCurrentLanguage()) {
                setCurrentLanguage(targetLang);
            }
        });
    });
}

let latestAiStatus = null;

function formatAiNumber(value) {
    const num = Number(value) || 0;
    const locale = getCurrentLanguage() === 'en' ? 'en-US' : 'th-TH';
    return num.toLocaleString(locale);
}

function getAiStatusLabel(status) {
    if (status === 'not_configured') return t('aiLimit.statusNotConfigured');
    if (status === 'limit_reached') return t('aiLimit.statusLimit');
    if (status === 'warning') return t('aiLimit.statusWarning');
    return t('aiLimit.statusOk');
}

function formatUsd(value) {
    const num = Number(value);
    if (!Number.isFinite(num)) return '-';
    return `$${num.toFixed(4).replace(/\.?0+$/, '') || '0'}`;
}

function _appendPopoverRow(container, label, valueText, badgeStatus = null) {
    const row = document.createElement('div');
    row.className = 'ai-limit-row';

    const labelEl = document.createElement('span');
    labelEl.className = 'ai-limit-row-label';
    labelEl.textContent = label;

    const valEl = document.createElement('span');
    if (badgeStatus) {
        valEl.className = `ai-limit-badge status-${badgeStatus}`;
    } else {
        valEl.className = 'ai-limit-row-val';
    }
    valEl.textContent = valueText;

    row.appendChild(labelEl);
    row.appendChild(valEl);
    container.appendChild(row);
}

function renderAiLimitIndicator(data) {
    latestAiStatus = data;
    const dot = document.getElementById('ai-limit-dot');
    const btnText = document.getElementById('ai-limit-btn-text');
    const popoverBody = document.getElementById('ai-limit-popover-body');

    const status = (data && data.status) || 'ok';
    const usage = (data && data.usage) || {};
    const provider = (data && data.provider) || {};
    const tokensToday = Number(usage.tokens_today) || 0;
    const tokensTotal = Number(usage.tokens_total) || 0;
    const dailyLimit = data && data.daily_token_limit ? Number(data.daily_token_limit) : null;

    if (dot) {
        dot.className = `ai-limit-dot status-${status}`;
    }

    if (btnText) {
        if (status === 'not_configured') {
            btnText.textContent = `AI: ${t('aiLimit.noKey')}`;
        } else if (status === 'limit_reached') {
            btnText.textContent = `AI: ${t('aiLimit.hitLimit')}`;
        } else if (dailyLimit) {
            btnText.textContent = `${formatAiNumber(tokensToday)} / ${formatAiNumber(dailyLimit)} tok`;
        } else {
            btnText.textContent = `${formatAiNumber(tokensToday)} tok`;
        }
    }

    if (!popoverBody) return;
    popoverBody.innerHTML = '';

    _appendPopoverRow(popoverBody, t('aiLimit.rateLimitLabel'), getAiStatusLabel(status), status);
    _appendPopoverRow(popoverBody, t('aiLimit.model'), (data && data.model) || '-');

    const todayVal = dailyLimit
        ? `${formatAiNumber(tokensToday)} / ${formatAiNumber(dailyLimit)} tok`
        : `${formatAiNumber(tokensToday)} tok`;
    _appendPopoverRow(popoverBody, t('aiLimit.tokensToday'), todayVal);
    _appendPopoverRow(
        popoverBody,
        t('aiLimit.tokensTotal'),
        `${formatAiNumber(tokensTotal)} tok (${formatAiNumber(usage.prompt_tokens_total || 0)} in / ${formatAiNumber(usage.completion_tokens_total || 0)} out)`
    );
    _appendPopoverRow(
        popoverBody,
        t('aiLimit.maxOutput'),
        `${formatAiNumber((data && data.max_output_tokens) || 0)} tok`
    );

    let keyLimitText = t('aiLimit.unlimited');
    if (provider && provider.supported) {
        if (typeof provider.limit === 'number') {
            const remText =
                typeof provider.limit_remaining === 'number'
                    ? `${t('aiLimit.remainingPrefix')} ${formatUsd(provider.limit_remaining)}`
                    : '';
            keyLimitText = `${formatUsd(provider.usage || 0)} / ${formatUsd(provider.limit)}${remText ? ` (${remText})` : ''}`;
        } else if (provider.is_free_tier) {
            keyLimitText = t('aiLimit.freeTier');
        } else if (typeof provider.usage_daily === 'number') {
            keyLimitText = `${t('aiLimit.usedPrefix')} ${formatUsd(provider.usage_daily)} / ${t('aiLimit.unlimited')}`;
        }
    }
    _appendPopoverRow(popoverBody, t('aiLimit.keyLimit'), keyLimitText);

    const rateHits = Number(usage.rate_limited_today) || 0;
    _appendPopoverRow(
        popoverBody,
        t('aiLimit.rateLimitHits'),
        `${formatAiNumber(rateHits)} ${t('aiLimit.times')}`
    );
}

async function refreshAiLimitStatus(forceRefresh = false) {
    if (typeof getAiStatus !== 'function') return null;
    try {
        const data = await getAiStatus(forceRefresh);
        renderAiLimitIndicator(data);
        return data;
    } catch (err) {
        console.warn('Failed to refresh AI status:', err);
        const popoverBody = document.getElementById('ai-limit-popover-body');
        if (popoverBody && !latestAiStatus) {
            popoverBody.textContent = t('aiLimit.loadError');
        }
        return null;
    }
}

function setupAiLimitIndicator() {
    const btn = document.getElementById('ai-limit-btn');
    const popover = document.getElementById('ai-limit-popover');
    const wrap = document.getElementById('ai-limit-wrap');
    const refreshBtn = document.getElementById('ai-limit-refresh-btn');

    if (btn && popover && wrap) {
        btn.addEventListener('click', (e) => {
            e.stopPropagation();
            const isHidden = popover.hasAttribute('hidden');
            if (isHidden) {
                popover.removeAttribute('hidden');
                btn.setAttribute('aria-expanded', 'true');
                refreshAiLimitStatus(false);
            } else {
                popover.setAttribute('hidden', '');
                btn.setAttribute('aria-expanded', 'false');
            }
        });

        document.addEventListener('click', (e) => {
            if (!wrap.contains(e.target) && !popover.hasAttribute('hidden')) {
                popover.setAttribute('hidden', '');
                btn.setAttribute('aria-expanded', 'false');
            }
        });

        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape' && !popover.hasAttribute('hidden')) {
                popover.setAttribute('hidden', '');
                btn.setAttribute('aria-expanded', 'false');
            }
        });
    }

    if (refreshBtn) {
        refreshBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            refreshAiLimitStatus(true);
        });
    }

    refreshAiLimitStatus(false);
}
