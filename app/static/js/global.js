/* Global Logic for Modals and Add Inventory */

// Modal Logic
function openModal(id) {
    const modal = document.getElementById(id);
    if (modal) modal.classList.add('active');
}

function closeModal(id) {
    const modal = document.getElementById(id);
    if (modal) modal.classList.remove('active');
}

// ---------------------------------------------------------
// AI Scan Logic
// ---------------------------------------------------------
let currentAIResults = []; // Store AI results globally

async function handleAIUpload(input) {
    if (!input.files || !input.files[0]) return;

    const file = input.files[0];
    const formData = new FormData();
    formData.append('image', file);

    // Get selected mode (fridge vs receipt)
    const mode = document.querySelector('input[name="ai-mode"]:checked').value;
    formData.append('type', mode); // 'fridge' or 'receipt'

    // UI Loading State
    const loadingText = document.getElementById('ai-loading-text');
    const defaultText = document.getElementById('ai-default-text');
    if (loadingText) loadingText.classList.remove('hidden');
    if (defaultText) defaultText.classList.add('hidden');

    const token = sessionStorage.getItem('userToken');
    if (!token) {
        alert('로그인이 필요합니다.');
        return;
    }

    try {
        const res = await fetch('/api/ai/analyze', {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${token}`
            },
            body: formData
        });
        const data = await res.json();

        if (res.ok) {
            currentAIResults = data.candidates || [];
            closeModal('ai-scan-modal');
            renderBatchModal();
            openModal('ai-batch-modal');
        } else {
            alert(data.error || 'AI 분석 실패. 다시 시도해주세요.');
        }
    } catch (err) {
        console.error(err);
        alert('서버 연결 오류');
    } finally {
        // Reset Loading State
        if (loadingText) loadingText.classList.add('hidden');
        if (defaultText) defaultText.classList.remove('hidden');
        input.value = ''; // Reset input
    }
}

function renderBatchModal() {
    const list = document.getElementById('ai-result-list');
    const countSpan = document.getElementById('ai-confirm-count');
    if (!list) return;

    list.innerHTML = '';

    if (currentAIResults.length === 0) {
        list.innerHTML = `
            <div class="text-center py-8 text-gray-400">
                <i class="fas fa-search-minus text-3xl mb-2"></i>
                <p>발견된 식재료가 없습니다.</p>
            </div>`;
        if (countSpan) countSpan.textContent = '0';
        return;
    }

    if (countSpan) countSpan.textContent = currentAIResults.length;

    currentAIResults.forEach((item, index) => {
        // Safe access to item properties
        const name = item.korean_name || item.name || '알 수 없음';
        const qty = item.detected_qty || 1;
        const status = item.status || 'UNCLASSIFIED';
        const score = item.match_score || 0;

        // Determine styling based on status
        let statusBadge = '';
        let rowClass = 'bg-white border-gray-100';

        if (status === 'CONFIRMED') {
            statusBadge = `<span class="bg-green-100 text-green-700 text-[10px] px-1.5 py-0.5 rounded font-bold whitespace-nowrap flex-shrink-0">확인됨 ${(score * 100).toFixed(0)}%</span>`;
            rowClass = 'bg-green-50/50 border-green-100';
        } else if (status === 'PENDING_REVIEW') {
            statusBadge = `<span class="bg-yellow-100 text-yellow-700 text-[10px] px-1.5 py-0.5 rounded font-bold whitespace-nowrap flex-shrink-0">확인필요</span>`;
            rowClass = 'bg-yellow-50/50 border-yellow-100';
        } else {
            statusBadge = `<span class="bg-gray-100 text-gray-600 text-[10px] px-1.5 py-0.5 rounded font-bold whitespace-nowrap flex-shrink-0">미분류</span>`;
            rowClass = 'bg-gray-50 border-gray-200';
        }

        // Calculate default expiry (e.g., +7 days for now, or use logic based on category later)
        const today = new Date();
        const nextWeek = new Date(today);
        nextWeek.setDate(today.getDate() + 7);
        const defaultDate = nextWeek.toISOString().split('T')[0];

        // Unique ID for inputs
        const rowId = `ai-item-${index}`;

        // Candidate Logic
        let candidateHtml = '';
        if (item.candidates && item.candidates.length > 0) {
            const options = item.candidates.map(c =>
                `<option value="${c.plu_code}" data-name="${c.korean_name}" ${c.plu_code === item.plu_code ? 'selected' : ''}>
                    ${c.korean_name} (${(c.score * 100).toFixed(0)}%)
                </option>`
            ).join('');

            candidateHtml = `
                <div class="mt-1">
                    <select onchange="updateRowWithCandidate(${index}, this)" class="w-full text-[10px] p-1 bg-white/50 border border-gray-200 rounded text-gray-500">
                        <option value="" disabled>다른 후보 선택...</option>
                        ${options}
                    </select>
                </div>
            `;
        }

        const html = `
            <div class="flex flex-col p-3 rounded-xl border ${rowClass} relative group transition hover:shadow-sm" id="row-${rowId}">
                <!-- Remove Button -->
                <button onclick="removeAIItem(${index})" class="absolute top-2 right-2 text-gray-300 hover:text-red-500 transition">
                    <i class="fas fa-times"></i>
                </button>

                <!-- Header: Name & Badge -->
                <div class="flex flex-col mb-2 pr-6">
                    <div class="flex items-center gap-2">
                        <input type="text" id="${rowId}-name" value="${name}" 
                            class="font-bold text-gray-800 bg-transparent border-b border-dashed border-gray-300 focus:border-primary-green focus:outline-none w-full pb-0.5 text-sm"
                            placeholder="이름">
                        ${statusBadge}
                    </div>
                    ${candidateHtml}
                </div>

                <!-- Details Input -->
                <div class="flex gap-2">
                    <div class="flex-1">
                        <label class="block text-[10px] text-gray-400 mb-0.5">유통기한</label>
                        <input type="date" id="${rowId}-date" value="${defaultDate}"
                            class="w-full text-xs p-1.5 bg-white/50 border border-gray-200 rounded-lg focus:ring-1 focus:ring-primary-green focus:border-primary-green">
                    </div>
                    <div class="w-16">
                        <label class="block text-[10px] text-gray-400 mb-0.5">수량</label>
                        <input type="number" id="${rowId}-qty" value="${qty}" min="1"
                            class="w-full text-xs p-1.5 bg-white/50 border border-gray-200 rounded-lg focus:ring-1 focus:ring-primary-green text-center">
                    </div>
                    <div class="flex-1">
                        <label class="block text-[10px] text-gray-400 mb-0.5">대분류</label>
                        <input type="text" id="${rowId}-major" value="${item.major_category || item.category || '기타'}"
                            class="w-full text-xs p-1.5 bg-white/50 border border-gray-200 rounded-lg focus:ring-1 focus:ring-primary-green focus:border-primary-green">
                    </div>
                    <div class="flex-1">
                        <label class="block text-[10px] text-gray-400 mb-0.5">중분류</label>
                        <input type="text" id="${rowId}-minor" value="${item.minor_category || '기타'}"
                            class="w-full text-xs p-1.5 bg-white/50 border border-gray-200 rounded-lg focus:ring-1 focus:ring-primary-green focus:border-primary-green">
                    </div>
                </div>
                
                <!-- Hidden Data -->
                <input type="hidden" id="${rowId}-plu" value="${item.plu_code || ''}">
            </div>
        `;
        list.insertAdjacentHTML('beforeend', html);
    });
}

function updateRowWithCandidate(index, selectEl) {
    const selectedOption = selectEl.options[selectEl.selectedIndex];
    const newName = selectedOption.getAttribute('data-name');
    const newPlu = selectedOption.value;

    document.getElementById(`ai-item-${index}-name`).value = newName;
    document.getElementById(`ai-item-${index}-plu`).value = newPlu;
}

function removeAIItem(index) {
    const row = document.getElementById(`row-ai-item-${index}`);
    if (row) {
        row.remove();
        // Update count
        const currentCount = document.querySelectorAll('#ai-result-list > div').length;
        document.getElementById('ai-confirm-count').textContent = currentCount;
    }
}

async function confirmBatchItems() {
    const rows = document.querySelectorAll('#ai-result-list > div');
    const items = [];

    rows.forEach(row => {
        const id = row.id.replace('row-', ''); // ai-item-0
        const name = document.getElementById(`${id}-name`).value;
        const date = document.getElementById(`${id}-date`).value;
        const qty = document.getElementById(`${id}-qty`).value;
        const major = document.getElementById(`${id}-major`).value;
        const minor = document.getElementById(`${id}-minor`).value;
        const plu = document.getElementById(`${id}-plu`).value;

        if (name) {
            items.push({
                product_name: name,
                quantity: parseInt(qty),
                expiry_date: date,
                plu_code: plu,
                major_category: major,
                minor_category: minor
            });
        }
    });

    if (items.length === 0) {
        alert('저장할 항목이 없습니다.');
        return;
    }

    const token = sessionStorage.getItem('userToken');
    if (!token) return;

    try {
        const res = await fetch('/api/ai/confirm', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${token}`
            },
            body: JSON.stringify({ items })
        });

        if (res.ok) {
            alert(`${items.length}개 식재료가 냉장고에 저장되었습니다!`);
            closeModal('ai-batch-modal');

            // Refresh Inventory if on main page
            if (typeof loadInventory === 'function') {
                loadInventory();
            }
        } else {
            const err = await res.json();
            alert(err.error || '저장 중 오류가 발생했습니다.');
        }
    } catch (e) {
        console.error(e);
        alert('서버 통신 오류');
    }
}

// ---------------------------------------------------------
// Existing Logic (Barcode & Manual)
// ---------------------------------------------------------

async function handleBarcodeUpload(input) {
    if (input.files && input.files[0]) {
        const formData = new FormData();
        formData.append('image', input.files[0]);

        try {
            const res = await fetch('/api/recognize-barcode', {
                method: 'POST',
                body: formData
            });
            const data = await res.json();

            if (res.ok) {
                document.getElementById('barcode-result').classList.remove('hidden');
                document.getElementById('barcode-plu').textContent = data.pluCode;
                // Store PLU for registration
                document.getElementById('inv-plu').value = data.pluCode;

                // Pre-fill info
                searchPluInfo(data.pluCode);
            } else {
                alert(data.error || '바코드 인식 실패');
            }
        } catch (err) {
            console.error(err);
            alert('인식 서버 오류');
        }
    }
}

async function searchPluInfo(plu) {
    try {
        const res = await fetch('/api/search-plu', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ plu })
        });
        const data = await res.json();

        if (res.ok) {
            // Fill the Manual Modal with data and switch to it
            document.getElementById('inv-name').value = data.productName || '';
            document.getElementById('inv-major').value = data.majorCategory || '';
            document.getElementById('inv-minor').value = data.minorCategory || '';
        }
    } catch (err) {
        console.error(err);
    }
}

function proceedToRegisterWithBarcode() {
    closeModal('barcode-modal');
    openModal('manual-modal');
}

async function handleInventoryRegister(e) {
    e.preventDefault();

    const token = sessionStorage.getItem('userToken');
    if (!token) {
        alert('로그인이 필요합니다.');
        return;
    }

    const data = {
        pluCode: document.getElementById('inv-plu').value || 'MANUAL_' + Date.now(),
        productName: document.getElementById('inv-name').value,
        majorCategory: document.getElementById('inv-major').value,
        minorCategory: document.getElementById('inv-minor').value,
        expiryDate: document.getElementById('inv-date').value
    };

    try {
        const res = await fetch('/api/register-inventory', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${token}`
            },
            body: JSON.stringify(data)
        });

        if (res.ok) {
            alert('등록되었습니다!');
            closeModal('manual-modal');
            e.target.reset();
            document.getElementById('inv-plu').value = ''; // Reset PLU

            // If on Refrigerator Page, refresh list
            if (typeof loadInventory === 'function') {
                loadInventory();
            }
        } else {
            alert('등록 실패');
        }
    } catch (err) {
        alert('서버 오류');
    }
}

// Search Recipes by Ingredient (Used in Refrigerator List)
async function searchRecipesByIngredient(pluCode) {
    if (!pluCode) return;

    try {
        // Request to search recipes by PLU
        const res = await fetch('/api/search-recipes', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ pluCode })
        });
        const data = await res.json();

        if (res.ok && data.recipes && data.recipes.length > 0) {
            const listContainer = document.getElementById('recipe-search-list');
            listContainer.innerHTML = '';

            data.recipes.forEach(r => {
                const item = document.createElement('div');
                item.className = 'flex items-center space-x-3 p-2 bg-gray-50 rounded-lg hover:bg-gray-100 cursor-pointer border border-gray-100 transition';
                item.onclick = () => {
                    if (r.link) window.open(r.link, '_blank');
                    else alert('링크가 없습니다.');
                };

                const imgUrl = r.image || '/static/default_recipe.png';

                item.innerHTML = `
                    <div class="flex-shrink-0 w-16 h-16 rounded-md overflow-hidden bg-gray-200">
                        <img src="${imgUrl}" class="w-full h-full object-cover">
                    </div>
                    <div class="flex-grow min-w-0">
                        <p class="font-bold text-gray-800 truncate">${r.title}</p>
                        <p class="text-xs text-primary-green mt-1">
                            <i class="fas fa-external-link-alt"></i> 레시피 보기
                        </p>
                    </div>
                `;
                listContainer.appendChild(item);
            });

            openModal('recipe-search-modal');
        } else {
            alert('이 재료와 연관된 레시피를 찾을 수 없습니다.');
        }
    } catch (err) {
        console.error(err);
        alert('레시피 검색 중 오류 발생');
    }
}
