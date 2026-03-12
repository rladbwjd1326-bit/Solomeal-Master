document.addEventListener('DOMContentLoaded', () => {
    const token = sessionStorage.getItem('userToken');
    if (!token) {
        alert('로그인이 필요합니다.');
        window.location.href = '/';
        return;
    }
    loadWeatherRecipes();
    loadTrendingRecipes();
});

const BASE_URL = window.location.origin;

async function loadWeatherRecipes() {
    const carousel = document.getElementById('weather-recipes-carousel');
    const weatherInfo = document.getElementById('weather-info');
    const token = sessionStorage.getItem('userToken');

    if (weatherInfo) weatherInfo.textContent = '서울 (로딩중...)';

    try {
        const response = await fetch('/api/weather_recipes', {
            headers: { 'Authorization': `Bearer ${token}` }
        });
        const result = await response.json();

        if (response.ok) {
            // Updated Weather Info
            if (weatherInfo && result.debug) {
                const temp = result.debug.avg_temp || '0';
                const weatherName = result.weather || '맑음';
                weatherInfo.textContent = `서울 (${weatherName}, ${temp}°C)`;
            }

            // Update Weather Title Icon
            const title = document.getElementById('weather-title');
            if (title && result.icon) {
                title.textContent = `오늘의 날씨 맞춤 레시피`;
            }

            let recipes = result.recipes || [];

            // Random Shuffle
            if (recipes.length > 0) {
                for (let i = recipes.length - 1; i > 0; i--) {
                    const j = Math.floor(Math.random() * (i + 1));
                    [recipes[i], recipes[j]] = [recipes[j], recipes[i]];
                }
            }

            // Take up to 10 recipes
            const carouselRecipes = recipes.slice(0, 10);
            renderWeatherCarousel(carouselRecipes, carousel, result.weather);

        } else {
            if (weatherInfo) weatherInfo.textContent = '서울 (날씨 정보 없음)';
        }
    } catch (err) {
        console.error(err);
        if (weatherInfo) weatherInfo.textContent = '서울 (연결 실패)';
    }
}

function renderWeatherCarousel(recipes, container, weatherName) {
    if (!container) return;
    container.innerHTML = '';

    if (!recipes || recipes.length === 0) {
        container.innerHTML = `
            <div class="flex-none w-full bg-white rounded-3xl shadow-lg p-8 text-center text-gray-500">
                오늘의 추천 레시피가 없습니다. 😭
            </div>
        `;
        return;
    }

    recipes.forEach(recipe => {
        const imageUrl = recipe.image || recipe.recipe_image_url || '/static/default_recipe.png';

        // Card Wrapper with snap alignment and fixed width for carousel effect
        const cardWrapper = document.createElement('div');
        cardWrapper.className = 'flex-none w-[75%] max-w-[260px] snap-center bg-white rounded-3xl shadow-lg overflow-hidden relative group cursor-pointer hover:shadow-xl transition border border-gray-100';

        cardWrapper.innerHTML = `
            <!-- Image -->
            <div class="relative h-36 bg-gray-200 overflow-hidden">
                <div class="absolute inset-0 bg-gray-100 flex items-center justify-center">
                    <img src="${imageUrl}"
                        class="w-full h-full object-cover transition duration-500 group-hover:scale-110"
                        alt="${recipe.title || 'Recipe'}" onerror="this.src='/static/default_recipe.png'">
                </div>


            </div>

            <!-- Content -->
            <div class="p-3">
                <div class="flex items-center space-x-2 mb-1.5">
                    <span class="bg-green-100 text-primary-green text-fluid-xs font-bold px-2 py-0.5 rounded-lg">
                        <i class="fas fa-thermometer-half mr-1"></i>${weatherName || '추천'} 레시피
                    </span>
                </div>

                <h3 class="text-fluid-base font-extrabold text-dark-text mb-1 leading-tight line-clamp-2 min-h-[2.5rem]">${recipe.title || '제목 없음'}</h3>
                
                <button class="w-full mt-2 py-2 bg-primary-green text-white font-bold rounded-xl shadow-lg shadow-green-100 hover:bg-primary-green-darker transition flex items-center justify-center text-fluid-sm">
                    레시피 보러 가기 <i class="fas fa-arrow-right ml-2"></i>
                </button>
            </div>
        `;

        // Click event
        cardWrapper.onclick = () => {
            const targetUrl = recipe.link || recipe.recipe_url || '#';
            if (targetUrl && targetUrl !== '#') window.location.href = targetUrl;
        };

        container.appendChild(cardWrapper);
    });
}


async function loadTrendingRecipes() {
    const container = document.getElementById('trending-recipe-container');
    const token = sessionStorage.getItem('userToken');

    if (container) container.innerHTML = '<p class="text-center text-gray-500 py-4 text-fluid-sm">인기 레시피를 불러오는 중입니다...</p>';

    try {
        const response = await fetch('/api/trending_recipes', {
            headers: { 'Authorization': `Bearer ${token}` }
        });
        const recipes = await response.json();

        if (response.ok) {
            renderTrendingRecipes(recipes, container);
        } else {
            if (container) container.innerHTML = `<p class="text-center p-4 text-red-500 text-fluid-sm">오류: ${recipes.message}</p>`;
        }
    } catch (err) {
        if (container) container.innerHTML = '<p class="text-center p-4 text-red-500 text-fluid-sm">서버 오류</p>';
    }
}

function renderTrendingRecipes(recipes, container) {
    if (!container) return;
    container.innerHTML = '';

    if (!recipes || recipes.length === 0) {
        container.innerHTML = `<p class="text-gray-500 w-full text-center p-4 text-fluid-sm">인기 레시피가 없습니다. 💧</p>`;
        return;
    }

    recipes.forEach(recipe => {
        const imageUrl = recipe.image || recipe.img_path || '/static/default_recipe.png';
        const card = document.createElement('div');

        // Match the HTML design: flex row, card style
        card.className = 'bg-white p-4 rounded-2xl shadow-sm border border-gray-100 flex space-x-4 hover:bg-gray-50 transition cursor-pointer';

        // Decide badge color/text based on some logic or random if no data
        // Checking if we have category info? data: "majorCategory" maybe not in trending API response?
        // Using generic "Hot" badge for now
        const badgeColor = 'bg-orange-100 text-soft-orange';
        const badgeText = '인기 급상승';

        // Rating handling
        const ratingVal = recipe.avg_rating ? parseFloat(recipe.avg_rating).toFixed(1) : '0.0';

        card.innerHTML = `
            <div class="w-24 h-24 bg-gray-50 rounded-xl overflow-hidden shrink-0 flex items-center justify-center">
                <img src="${imageUrl}" class="w-full h-full object-cover" onerror="this.src='/static/default_recipe.png'">
            </div>
            <div class="flex-grow py-1 flex flex-col justify-between">
            <div>
                <div class="${badgeColor} text-fluid-xs font-bold px-2 py-0.5 rounded w-max mb-1.5">${badgeText}</div>
                <h5 class="font-extrabold text-dark-text text-fluid-sm line-clamp-2 leading-tight">${recipe.title}</h5>
                <p class="text-fluid-xs text-gray-400 mt-1 line-clamp-1">
                    ${recipe.favorite_count}명이 좋아합니다!
                </p>
            </div>
            <div class="flex items-center text-fluid-xs text-gray-400 mt-2 space-x-3">
                <span><i class="fas fa-star text-soft-orange"></i> ${ratingVal}</span>
            </div>
        </div>
            <button class="text-gray-300 hover:text-red-400 self-start p-1 heart-btn">
                <i class="far fa-heart text-xl"></i>
            </button>
        `;

        card.onclick = (e) => {
            // if click heart button, handle separate logic (todo)
            // navigate to detail
            const targetUrl = recipe.link || recipe.recipe_url || '#';
            if (targetUrl && targetUrl !== '#') window.location.href = targetUrl;
        };

        const heartBtn = card.querySelector('.heart-btn');
        if (heartBtn) {
            heartBtn.onclick = (e) => {
                e.stopPropagation();
                // toggle favorite logic here if needed
                alert('좋아요 기능은 준비중입니다.');
            };
        }

        container.appendChild(card);
    });
}

