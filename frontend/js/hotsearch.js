// hotsearch.js
// ===============================
// หน้าที่:
//  - จัดการฟีเจอร์การค้นหาที่นิยม
// ===============================

async function loadHotSearch() {

    const container =
        document.getElementById(
            'hotsearch-list'
        );

    if (!container) return;

    try {

        const result =
            await getTopSearches();

        container.innerHTML = '';

        if (!result.items || result.items.length === 0) {
            container.innerHTML = `<p>${t('hotsearch.empty')}</p>`;
            return;
        }

        result.items.forEach(item => {

            const card =
                document.createElement('div');

            card.classList.add(
                'hotsearch-item'
            );

            const isEn = typeof getCurrentLanguage === 'function' && getCurrentLanguage() === 'en';
            const label = isEn && item.keyword_en ? item.keyword_en : item.keyword;

            const labelSpan = document.createElement('span');
            labelSpan.textContent = label;
            const countSpan = document.createElement('span');
            countSpan.textContent = `${item.count} ${t('hotsearch.timesSuffix')}`;

            card.appendChild(labelSpan);
            card.appendChild(countSpan);

            container.appendChild(card);
        });

    } catch (error) {

        console.error(error);

        container.innerHTML =
            `<p>${t('hotsearch.loadError')}</p>`;
    }
}