// DOM Elements
const authSection = document.getElementById('auth-section');
const appSection = document.getElementById('app-section');
const mainHeader = document.getElementById('main-header');
const bottomNav = document.getElementById('bottom-nav');

// Init
document.addEventListener('DOMContentLoaded', () => {
    checkAuth();
});

// Authentication Logic
function checkAuth() {
    const token = sessionStorage.getItem('userToken');
    if (token) {
        // Logged In
        if (authSection) {
            authSection.classList.add('hidden');
            authSection.classList.remove('flex'); // Remove flex to hide completely
        }
        if (appSection) appSection.classList.remove('hidden');
        if (mainHeader) mainHeader.classList.remove('hidden');
        if (bottomNav) bottomNav.classList.remove('hidden');

        // Update User Name
        const userInfo = JSON.parse(sessionStorage.getItem('userInfo') || '{}');
        const nameDisplay = document.getElementById('user-name-display');
        if (nameDisplay && userInfo.full_name) {
            nameDisplay.textContent = userInfo.full_name;
        }

        loadInventory();
    } else {
        // Logged Out
        if (authSection) {
            authSection.classList.remove('hidden');
            authSection.classList.add('flex'); // Add flex for centering
        }
        if (appSection) appSection.classList.add('hidden');
        if (mainHeader) mainHeader.classList.add('hidden');
        if (bottomNav) bottomNav.classList.add('hidden');
    }
}

function toggleAuthMode(mode) {
    const loginBox = document.getElementById('login-box');
    const registerBox = document.getElementById('register-box');

    if (mode === 'register') {
        loginBox.classList.add('hidden');
        registerBox.classList.remove('hidden');
    } else {
        loginBox.classList.remove('hidden');
        registerBox.classList.add('hidden');
    }
}

async function handleLogin(e) {
    e.preventDefault();
    const id = document.getElementById('login-id').value;
    const pw = document.getElementById('login-pw').value;

    try {
        const res = await fetch('/api/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ id, password: pw })
        });
        const data = await res.json();

        if (res.ok) {
            sessionStorage.setItem('userToken', data.token);
            sessionStorage.setItem('userInfo', JSON.stringify(data));
            checkAuth();
        } else {
            alert(data.error || '로그인 실패');
        }
    } catch (err) {
        console.error(err);
        alert('서버 오류 발생');
    }
}

async function handleRegister(event) {
    event.preventDefault();   // ⭐ 이거 반드시 있어야 함

    const id = document.getElementById("reg-id").value;
    const name = document.getElementById("reg-name").value;
    const password = document.getElementById("reg-pw").value;
    const confirm = document.getElementById("reg-pw-confirm").value;

    if (password !== confirm) {
        alert("비밀번호가 일치하지 않습니다.");
        return;
    }

    try {
        const response = await fetch("http://127.0.0.1:5001/api/register", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                id: id,
                full_name: name,
                password: password
            })
        });

        const result = await response.json();
        alert(result.message || result.error);

    } catch (err) {
        console.error(err);
        alert("서버 오류 발생");
    }
}

// Inventory Logic
async function loadInventory() {
    const token = sessionStorage.getItem('userToken');
    if (!token) return;

    try {
        const res = await fetch('/api/get-inventory', {
            headers: { 'Authorization': `Bearer ${token}` }
        });
        if (res.status === 401) {
            alert('세션이 만료되었습니다. 다시 로그인해주세요.');
            sessionStorage.removeItem('userToken');
            checkAuth();
            return;
        }
        const data = await res.json();

        const listContainer = document.getElementById('inventory-list');
        const countSpan = document.getElementById('inventory-count');

        if (!listContainer) return;
        listContainer.innerHTML = '';

        if (data.inventory && data.inventory.length > 0) {
            countSpan.textContent = data.inventory.length;

            // 1. Calculate Status Counts
            const today = new Date();
            today.setHours(0, 0, 0, 0);

            let countFresh = 0;
            let countSoon = 0;
            let countUrgent = 0;

            const groups = {};

            data.inventory.forEach(item => {
                const expiryDate = new Date(item.expiryDate);
                const diffTime = expiryDate - today;
                const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24));

                // Status Counting
                if (diffDays < 0) {
                    countUrgent++; // Expired
                } else if (diffDays <= 3) {
                    countSoon++; // 0~3 days
                } else {
                    countFresh++; // >3 days
                }

                // Grouping by Major Category (DB Value)
                const cat = item.majorCategory || '기타';
                if (!groups[cat]) groups[cat] = [];
                groups[cat].push(item);
            });

            // Update Dashboard Counts
            const elFresh = document.getElementById('count-fresh');
            const elSoon = document.getElementById('count-soon');
            const elUrgent = document.getElementById('count-urgent');
            if (elFresh) elFresh.textContent = countFresh;
            if (elSoon) elSoon.textContent = countSoon;
            if (elUrgent) elUrgent.textContent = countUrgent;

            // 2. Render Category Groups
            Object.keys(groups).sort().forEach(cat => {
                // Sort items within group by expiry date (urgent first)
                groups[cat].sort((a, b) => new Date(a.expiryDate) - new Date(b.expiryDate));

                const html = renderAccordion(cat, groups[cat], false);
                listContainer.insertAdjacentHTML('beforeend', html);
            });

        } else {
            countSpan.textContent = '0';
            // Reset Dashboard to 0
            if (document.getElementById('count-fresh')) document.getElementById('count-fresh').textContent = '0';
            if (document.getElementById('count-soon')) document.getElementById('count-soon').textContent = '0';
            if (document.getElementById('count-urgent')) document.getElementById('count-urgent').textContent = '0';
            listContainer.innerHTML = `
                <div class="text-center py-10 text-gray-400 bg-white rounded-2xl border border-dashed border-gray-300">
                    <i class="fas fa-carrot text-4xl mb-3 opacity-50"></i>
                    <p>냉장고가 비어있어요.<br>재료를 등록해보세요!</p>
                </div>
            `;
        }
    } catch (err) {
        console.error("인벤토리 로드 실패:", err);
    }
}

function renderAccordion(title, items, isExpired) {
    const groupId = 'group-' + Math.random().toString(36).substr(2, 9);

    // Style Config - Modern Clean Look
    const containerClasses = isExpired
        ? 'border-red-100 bg-red-50/50'
        : 'border-white bg-white shadow-sm hover:shadow-md transition-shadow duration-300';

    const iconBoxClasses = isExpired
        ? 'bg-red-100 text-red-500'
        : 'bg-green-50 text-emerald-600';

    const titleColor = isExpired ? 'text-red-700' : 'text-slate-800';
    const subTextColor = isExpired ? 'text-red-400' : 'text-slate-400';

    // Get Icon Name
    const iconName = isExpired ? 'priority_high' : getCategoryIcon(title);

    const isExpanded = isExpired;
    const contentClass = isExpanded ? '' : 'hidden';
    const chevronIcon = isExpanded ? 'expand_less' : 'expand_more';

    let itemsHtml = items.map(item => renderItem(item, isExpired)).join('');

    return `
        <div class="mb-5 rounded-[1.5rem] overflow-hidden border ${containerClasses}">
            <button onclick="toggleAccordion('${groupId}')" class="w-full flex items-center justify-between p-5 text-left transition hover:bg-gray-50/30">
                <div class="flex items-center">
                    <!-- Icon Box -->
                    <div class="w-12 h-12 flex-none rounded-2xl ${iconBoxClasses} flex items-center justify-center mr-4">
                        <span class="material-icons-outlined text-xl">${iconName}</span>
                    </div>
                    
                    <!-- Text Info -->
                    <div>
                        <h3 class="font-bold text-fluid-base ${titleColor} mb-0.5 tracking-tight">${title}</h3>
                        <p class="text-fluid-xs ${subTextColor} font-medium">${items.length}개 보관 중</p>
                    </div>
                </div>
                
                <!-- Chevron -->
                <div class="w-8 h-8 flex items-center justify-center rounded-full bg-gray-50 text-gray-400 group-hover:bg-gray-100 transition">
                    <span id="icon-${groupId}" class="material-icons-outlined text-xl">
                        ${chevronIcon}
                    </span>
                </div>
            </button>
            
            <div id="${groupId}" class="${contentClass} px-3 pb-3 space-y-2">
                ${itemsHtml}
            </div>
        </div>
    `;
}

function renderItem(item, isExpired) {
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const expiry = new Date(item.expiryDate);
    const diffTime = expiry - today;
    const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24));

    let dDayBadge = '';

    if (diffDays < 0) {
        dDayBadge = `<span class="bg-red-100 text-red-600 text-[10px] px-2 py-1 rounded-lg font-bold">만료됨</span>`;
    } else if (diffDays <= 3) {
        dDayBadge = `<span class="bg-orange-50 text-orange-600 text-[10px] px-2 py-1 rounded-lg font-bold">D-${diffDays}</span>`;
    } else {
        dDayBadge = `<span class="bg-green-50 text-emerald-600 text-[10px] px-2 py-1 rounded-lg font-bold">D-${diffDays}</span>`;
    }

    const iconName = getCategoryIcon(item.majorCategory);

    return `
        <div class="group flex items-center justify-between p-3.5 rounded-2xl bg-gray-50/50 hover:bg-white border border-transparent hover:border-gray-100 hover:shadow-sm transition-all duration-200 cursor-pointer" ondblclick="searchRecipesByIngredient('${item.pluCode}')">
            <div class="flex items-center space-x-3.5">
                 <div class="w-10 h-10 rounded-xl bg-white flex items-center justify-center text-gray-400 shadow-sm border border-gray-50 group-hover:scale-105 transition">
                    <span class="material-icons-outlined text-lg">${iconName}</span>
                </div>
                <div class="flex flex-col">
                    <div class="flex items-center gap-2 mb-0.5">
                        <h4 class="font-bold text-slate-700 text-sm whitespace-nowrap overflow-hidden text-ellipsis max-w-[120px]">${item.productName}</h4>
                        ${item.minorCategory ? `<span class="bg-gray-100 text-gray-400 text-[9px] px-1.5 py-0.5 rounded-full font-bold">${item.minorCategory}</span>` : ''}
                    </div>
                    <div class="flex items-center space-x-2">
                         ${dDayBadge}
                        <span class="text-[10px] text-gray-400 font-medium tracking-tight">${item.expiryDate} 까지</span>
                    </div>
                </div>
            </div>
            <button onclick="event.stopPropagation(); deleteInventory(${item.inventoryId})" class="w-8 h-8 rounded-full flex items-center justify-center text-gray-300 hover:text-red-500 hover:bg-red-50 transition">
                <span class="material-icons-outlined text-lg">delete</span>
            </button>
        </div>
    `;
}

function toggleAccordion(id) {
    const content = document.getElementById(id);
    const icon = document.getElementById('icon-' + id);
    if (content.classList.contains('hidden')) {
        content.classList.remove('hidden');
        icon.textContent = 'expand_less';
    } else {
        content.classList.add('hidden');
        icon.textContent = 'expand_more';
    }
}

function getCategoryIcon(category) {
    if (!category) return 'kitchen';
    const cat = category.trim();

    if (cat.includes('육') || cat.includes('고기') || cat.includes('햄')) return 'restaurant';
    if (cat.includes('계란') || cat.includes('알')) return 'egg';
    if (cat.includes('수산') || cat.includes('생선') || cat.includes('해물')) return 'set_meal';
    if (cat.includes('채소') || cat.includes('야채')) return 'eco';
    if (cat.includes('과일')) return 'nutrition';
    if (cat.includes('우유') || cat.includes('유제품') || cat.includes('치즈')) return 'water_drop';
    if (cat.includes('음료') || cat.includes('물') || cat.includes('주스')) return 'local_drink';
    if (cat.includes('즉석') || cat.includes('편의')) return 'fastfood';
    if (cat.includes('가공')) return 'dinner_dining';
    if (cat.includes('과자') || cat.includes('스낵') || cat.includes('빵') || cat.includes('떡')) return 'cookie';
    if (cat.includes('양념') || cat.includes('소스') || cat.includes('장')) return 'liquor';
    if (cat.includes('냉동')) return 'ac_unit';

    return 'kitchen';
}

async function deleteInventory(id) {
    const token = sessionStorage.getItem('userToken');
    if (!token) {
        alert('로그인이 필요합니다.');
        return;
    }
    if (!confirm('정말 이 재료를 삭제하시겠습니까?')) return;

    try {
        const res = await fetch(`/api/delete-inventory/${id}`, {
            method: 'DELETE',
            headers: { 'Authorization': `Bearer ${token}` }
        });
        if (res.ok) {
            loadInventory();
        } else {
            alert('삭제 실패');
        }
    } catch (err) {
        alert('삭제 중 오류 발생');
    }
}
