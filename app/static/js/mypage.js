// Mypage Logic
document.addEventListener('DOMContentLoaded', () => {
    const token = sessionStorage.getItem('userToken');
    if (!token) {
        alert('로그인이 필요합니다.');
        window.location.href = '/';
        return;
    }
    loadMypageData();
    setupEventListeners();
});

const BASE_URL = window.location.origin;

async function loadMypageData() {
    try {
        const token = sessionStorage.getItem('userToken');
        const response = await fetch('/api/mypage/data', {
            headers: { 'Authorization': `Bearer ${token}` }
        });
        const data = await response.json();

        if (response.ok) {
            document.getElementById('user-nickname').textContent = data.full_name || '닉네임 없음';
            document.getElementById('user-username').textContent = data.username || 'ID 없음';
            document.getElementById('review-count').textContent = data.review_count !== undefined ? data.review_count : '0';

            const favCount = data.favorites_count !== undefined ? data.favorites_count : '0';
            document.querySelector('#favorites-count p').textContent = favCount;
        } else {
            alert('정보 로드 실패');
        }
    } catch (error) {
        console.error('마이페이지 로드 오류:', error);
    }
}

function setupEventListeners() {
    // Favorites Modal
    const favoritesModal = document.getElementById('favorites-modal');
    const favoritesCountBtn = document.getElementById('favorites-count');
    const closeFavBtn = document.getElementById('close-favorites-modal-btn');

    if (favoritesCountBtn) {
        favoritesCountBtn.addEventListener('click', () => {
            favoritesModal.classList.remove('hidden');
            loadFavoritesList();
        });
    }

    if (closeFavBtn) {
        closeFavBtn.addEventListener('click', () => favoritesModal.classList.add('hidden'));
    }

    // Settings
    document.getElementById('edit-nickname-btn')?.addEventListener('click', () => alert('준비 중입니다.'));
    document.getElementById('change-password-btn')?.addEventListener('click', () => alert('준비 중입니다.'));

    document.getElementById('delete-account-btn')?.addEventListener('click', () => {
        if (confirm('정말 탈퇴하시겠습니까?')) alert('준비 중입니다.');
    });
}

async function loadFavoritesList() {
    const listContainer = document.getElementById('favorites-list');
    listContainer.innerHTML = '<p class="text-center text-gray-500 py-4">불러오는 중...</p>';

    try {
        const token = sessionStorage.getItem('userToken');
        const response = await fetch('/api/mypage/favorites', {
            headers: { 'Authorization': `Bearer ${token}` }
        });
        const result = await response.json();

        if (response.ok) {
            renderFavoritesList(result.favorites);
        } else {
            listContainer.innerHTML = '<p class="text-center text-red-500">로드 실패</p>';
        }
    } catch (err) {
        listContainer.innerHTML = '<p class="text-center text-red-500">오류 발생</p>';
    }
}

function renderFavoritesList(favorites) {
    const listContainer = document.getElementById('favorites-list');
    listContainer.innerHTML = '';

    if (!favorites || favorites.length === 0) {
        listContainer.innerHTML = '<p class="text-center text-gray-500 py-4">즐겨찾기한 레시피가 없습니다.</p>';
        return;
    }

    favorites.forEach(item => {
        const div = document.createElement('div');
        div.className = 'flex items-center space-x-4 p-3 bg-gray-50 rounded-lg shadow-sm hover:bg-gray-100 cursor-pointer transition';
        div.onclick = () => {
            if (item.link) window.open(item.link, '_blank');
            else alert('링크 없음');
        };

        const imgUrl = item.image || 'https://placehold.co/100x100/eeeeee/333?text=No+Image';

        div.innerHTML = `
            <img src="${imgUrl}" class="w-16 h-16 object-cover rounded-md flex-shrink-0 border border-gray-200" onerror="this.src='https://placehold.co/100x100/eeeeee/333?text=No+Image'">
            <div class="flex-grow min-w-0">
                <p class="text-sm font-bold text-dark-text truncate">${item.title}</p>
                <p class="text-xs text-gray-500 mt-1">외부 레시피</p>
            </div>
            <i class="fas fa-external-link-alt text-primary-green text-sm flex-shrink-0"></i>
        `;
        listContainer.appendChild(div);
    });
}
