Import requests
from flask import Flask, render_template_string, request, session, redirect, url_for
import os
import sys
import json
import urllib.parse
from datetime import timedelta  # أضفنا هذه المكتبة لتحديد مدة الجلسة

# تحديد مجلد القوالب
if getattr(sys, 'frozen', False):
    template_folder = os.path.dirname(sys.executable)
else:
    template_folder = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__)
app.secret_key = "vezzallo_secret_key"

# جعل جلسة الدخول دائمة (تستمر لمدة 30 يوماً مثلاً حتى لو أغلقت التطبيق)
app.permanent_session_lifetime = timedelta(days=30)

TMDB_API_KEY = "ede95fd096f5b7dba45ae435e7462554"

# بيانات Facebook OAuth
FB_CLIENT_ID = "YOUR_FACEBOOK_APP_ID"
FB_CLIENT_SECRET = "YOUR_FACEBOOK_APP_SECRET"
REDIRECT_URI = "https://vezzallo.onrender.com/social_callback/facebook" # سيتم تحديثه برابط المنصة لاحقاً

# ملف حفظ بيانات المستخدمين (قاعدة بيانات محلية)
USERS_DB_FILE = os.path.join(template_folder, "users_db.json")

def load_users_db():
    if os.path.exists(USERS_DB_FILE):
        try:
            with open(USERS_DB_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_users_db(db):
    try:
        with open(USERS_DB_FILE, "w", encoding="utf-8") as f:
            json.dump(db, f, ensure_ascii=False, indent=4)
    except:
        pass

USERS_DB = load_users_db()

def fetch_tmdb_list(endpoint, media_type="movie", limit=60, extra_params=""):
    media_list = []
    seen_ids = set()
    for page in [1, 2, 3]:
        url = f"https://api.themoviedb.org/3/{endpoint}?api_key={TMDB_API_KEY}&language=ar&page={page}{extra_params}"
        response = requests.get(url)
        if response.status_code == 200:
            for item in response.json().get('results', []):
                item_id = item.get('id')
                if item_id and item_id not in seen_ids:
                    seen_ids.add(item_id)
                    poster_path = item.get('poster_path')
                    backdrop_path = item.get('backdrop_path')
                    poster_url = f"https://image.tmdb.org/t/p/w500{poster_path}" if poster_path else "https://via.placeholder.com/180x250?text=No+Image"
                    backdrop_url = f"https://image.tmdb.org/t/p/original{backdrop_path}" if backdrop_path else poster_url
                    media_list.append({
                        "id": item_id,
                        "title": item.get('title') or item.get('name'),
                        "poster": poster_url,
                        "backdrop": backdrop_url,
                        "overview": item.get('overview', 'لا توجد قصة متاحة.'),
                        "media_type": media_type
                    })
    return media_list[:limit]

def get_media_details(media_id, media_type="movie"):
    url = f"https://api.themoviedb.org/3/{media_type}/{media_id}?api_key={TMDB_API_KEY}&language=ar"
    response = requests.get(url)
    videos_url = f"https://api.themoviedb.org/3/{media_type}/{media_id}/videos?api_key={TMDB_API_KEY}&language=en-US"
    videos_response = requests.get(videos_url)
    credits_url = f"https://api.themoviedb.org/3/{media_type}/{media_id}/credits?api_key={TMDB_API_KEY}&language=ar"
    credits_response = requests.get(credits_url)
    similar_url = f"https://api.themoviedb.org/3/{media_type}/{media_id}/similar?api_key={TMDB_API_KEY}&language=ar"
    similar_response = requests.get(similar_url)

    if response.status_code == 200:
        item = response.json()
        poster_path = item.get('poster_path')
        poster_url = f"https://image.tmdb.org/t/p/w500{poster_path}" if poster_path else ""
        trailer_key = ""
        if videos_response.status_code == 200:
            for vid in videos_response.json().get('results', []):
                if vid.get('type') == 'Trailer' and vid.get('site') == 'YouTube':
                    trailer_key = vid.get('key')
                    break
        cast_list = []
        if credits_response.status_code == 200:
            for actor in credits_response.json().get('cast', [])[:5]:
                cast_list.append(actor.get('name'))
        similar_media = []
        if similar_response.status_code == 200:
            for sim in similar_response.json().get('results', []):
                sim_poster = sim.get('poster_path')
                sim_poster_url = f"https://image.tmdb.org/t/p/w500{sim_poster}" if sim_poster else ""
                similar_media.append({
                    "id": sim.get('id'),
                    "title": sim.get('title') or sim.get('name'),
                    "poster": sim_poster_url,
                    "media_type": media_type
                })
        seasons_data = []
        if media_type in ['tv', 'anime']:
            for s in item.get('seasons', []):
                if s.get('season_number', 0) > 0:
                    seasons_data.append({
                        "season_number": s.get('season_number'),
                        "name": s.get('name'),
                        "episode_count": s.get('episode_count', 20)
                    })
        return {
            "id": item.get('id'),
            "title": item.get('title') or item.get('name'),
            "poster": poster_url,
            "overview": item.get('overview', 'لا توجد قصة متاحة.'),
            "release_date": item.get('release_date') or item.get('first_air_date', 'غير معروف'),
            "vote_average": item.get('vote_average', 0),
            "trailer": trailer_key,
            "media_type": media_type,
            "cast": ", ".join(cast_list) if cast_list else "غير متوفر",
            "similar": similar_media,
            "seasons": seasons_data
        }
    return None

BOTTOM_NAV = """
<style>
    .bottom-nav { position: fixed; bottom: 0; left: 0; width: 100%; background: #111; display: flex; justify-content: space-around; padding: 12px 0; border-top: 1px solid #222; z-index: 2000; }
    .nav-item { color: #888; text-decoration: none; font-size: 13px; display: flex; flex-direction: column; align-items: center; gap: 4px; transition: 0.2s; }
    .nav-item.active, .nav-item:hover { color: #e50914; }
    .nav-item span.icon { font-size: 18px; }
    body { padding-bottom: 75px; }
</style>
<div class="bottom-nav">
    <a href="/profile" class="nav-item {% if active_tab == 'profile' %}active{% endif %}">
        <span class="icon">👤</span>
        <span>الإعدادات</span>
    </a>
    <a href="/vip" class="nav-item {% if active_tab == 'vip' %}active{% endif %}">
        <span class="icon">👑</span>
        <span>مركز VIP</span>
    </a>
    <a href="/favorites" class="nav-item {% if active_tab == 'fav' %}active{% endif %}">
        <span class="icon">📋</span>
        <span>القائمة</span>
    </a>
    <a href="/home" class="nav-item {% if active_tab == 'home' %}active{% endif %}">
        <span class="icon">🏠</span>
        <span>الصفحة الرئيسية</span>
    </a>
</div>
"""

TOP_TABS = """
<style>
    .top-header { background: #0f0f0f; padding: 15px 20px; position: sticky; top: 0; z-index: 1000; border-bottom: 1px solid #1f1f1f; }
    .search-row { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; }
    .search-box { flex-grow: 1; background: #1c1c1c; border-radius: 20px; padding: 8px 15px; display: flex; align-items: center; gap: 8px; border: 1px solid #282828; }
    .search-box input { background: transparent; border: none; color: white; font-size: 13px; width: 100%; outline: none; }
    .clock-icon { font-size: 18px; color: #aaa; cursor: pointer; text-decoration: none; }
    .categories-scroll { display: flex; gap: 15px; overflow-x: auto; scrollbar-width: none; padding-bottom: 5px; white-space: nowrap; }
    .categories-scroll::-webkit-scrollbar { display: none; }
    .cat-item { color: #888; text-decoration: none; font-size: 13px; font-weight: bold; transition: 0.2s; padding-bottom: 4px; flex-shrink: 0; }
    .cat-item.active { color: #e50914; border-bottom: 2px solid #e50914; }
</style>
<div class="top-header">
    <div class="search-row">
        <a href="/history" class="clock-icon">🕒</a>
        <div class="search-box">
            <span style="color:#666;">🔍</span>
            <form action="/home" method="GET" style="width:100%; margin:0;" onsubmit="showLoading()">
                <input type="text" name="q" placeholder="بحث شامل في المنصة..." value="{{ search_query }}">
            </form>
        </div>
    </div>
    <div class="categories-scroll">
        <a href="/home" class="cat-item {% if active_page == 'home' %}active{% endif %}">الصفحة الرئيسية</a>
        <a href="/movies-all" class="cat-item {% if active_page == 'movies' %}active{% endif %}">جميع الأفلام</a>
        <a href="/series-all" class="cat-item {% if active_page == 'series' %}active{% endif %}">جميع المسلسلات</a>
        <a href="/drama-short" class="cat-item {% if active_page == 'short' %}active{% endif %}">دراما قصيرة</a>
        <a href="/drama-korean" class="cat-item {% if active_page == 'korean' %}active{% endif %}">دراما كورية</a>
        <a href="/drama-turkish" class="cat-item {% if active_page == 'turkish' %}active{% endif %}">الدراما التركية</a>
        <a href="/anime-cartoons" class="cat-item {% if active_page == 'anime' %}active{% endif %}">أنمي و كرتون</a>
    </div>
</div>
"""

HTML_SPLASH = """
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <title>Vezzallo</title>
    <style>
        body { background-color: #000000; margin: 0; height: 100vh; display: flex; flex-direction: column; justify-content: center; align-items: center; font-family: Tahoma, sans-serif; color: white; }
        .logo-container { text-align: center; animation: fadeIn 1.2s ease-in-out; }
        .logo-box { font-size: 75px; font-weight: bold; letter-spacing: 2px; }
        .logo-v { color: #A81D33; }
        .logo-e { color: #FFFFFF; }
        .brand-name { margin-top: 15px; font-size: 26px; font-weight: bold; letter-spacing: 5px; color: #FFFFFF; }
        @keyframes fadeIn { 0% { opacity: 0; transform: scale(0.9); } 100% { opacity: 1; transform: scale(1); } }
    </style>
    <script>
        setTimeout(function() { window.location.href = "/home"; }, 3000);
    </script>
</head>
<body>
    <div class="logo-container">
        <div class="logo-box"><span class="logo-v">V</span><span class="logo-e">E</span></div>
        <div class="brand-name">VEZZALLO</div>
    </div>
</body>
</html>
"""

HTML_HOME = """
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<title>{{ page_title }} - Vezzallo</title>
<style>
    body { background-color: #0f0f0f; color: white; font-family: Tahoma, sans-serif; margin: 0; padding: 0; }
    .hero-container { position: relative; width: 92%; margin: 15px auto; height: 220px; border-radius: 16px; overflow: hidden; background: #1c1c1c; box-shadow: 0 8px 20px rgba(0,0,0,0.6); }
    .hero-slide { position: absolute; top: 0; left: 0; width: 100%; height: 100%; opacity: 0; transition: opacity 0.8s ease-in-out; display: flex; align-items: flex-end; background-size: cover; background-position: center; cursor: pointer; }
    .hero-slide.active { opacity: 1; }
    .hero-gradient { width: 100%; background: linear-gradient(to top, rgba(0,0,0,0.9), transparent); padding: 15px; text-align: center; }
    .hero-title { font-size: 15px; font-weight: bold; color: white; margin: 0; }
    .carousel-dots { display: flex; justify-content: center; gap: 6px; margin-top: 8px; }
    .dot { width: 7px; height: 7px; background: #555; border-radius: 50%; transition: 0.3s; }
    .dot.active { background: white; width: 16px; border-radius: 4px; }
    .section-block { margin: 20px 0; padding: 0 15px; }
    .section-header-row { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
    .section-title-custom { font-size: 15px; font-weight: bold; color: white; display: flex; align-items: center; gap: 6px; }
    .section-title-custom::before { content: ""; display: inline-block; width: 4px; height: 14px; background: #e50914; border-radius: 2px; }
    .horizontal-grid { display: flex; gap: 12px; overflow-x: auto; scrollbar-width: thin; scrollbar-color: #e50914 #1c1c1c; padding-bottom: 8px; }
    .horizontal-grid::-webkit-scrollbar { height: 6px; }
    .horizontal-grid::-webkit-scrollbar-track { background: #1c1c1c; border-radius: 3px; }
    .horizontal-grid::-webkit-scrollbar-thumb { background: #e50914; border-radius: 3px; }
    .media-card-mini { min-width: 110px; max-width: 110px; text-decoration: none; color: white; flex-shrink: 0; display: flex; flex-direction: column; gap: 6px; transition: transform 0.2s; }
    .media-card-mini:hover { transform: scale(1.05); }
    .media-card-mini img { width: 100%; height: 155px; object-fit: cover; border-radius: 8px; border: 1px solid #222; }
    .media-card-mini span { font-size: 11px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; text-align: center; color: #ddd; }
    #loading { position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(15, 15, 15, 0.95); display: flex; flex-direction: column; justify-content: center; align-items: center; z-index: 9999; color: #e50914; font-size: 16px; font-weight: bold; }
    .spinner { border: 3px solid #222; border-top: 3px solid #e50914; border-radius: 50%; width: 35px; height: 35px; animation: spin 0.8s linear infinite; margin-bottom: 10px; }
    @keyframes spin { 0% { transform: rotate(0deg); } 100% { transform: rotate(360deg); } }
</style>
<script>
    function showLoading() { document.getElementById('loading').style.display = 'flex'; }
    let currentSlide = 0;
    function initCarousel() {
        const slides = document.querySelectorAll('.hero-slide');
        const dots = document.querySelectorAll('.dot');
        if(slides.length === 0) return;
        setInterval(() => {
            slides[currentSlide].classList.remove('active');
            dots[currentSlide].classList.remove('active');
            currentSlide = (currentSlide + 1) % slides.length;
            slides[currentSlide].classList.add('active');
            dots[currentSlide].classList.add('active');
        }, 3500);
    }
    window.onload = initCarousel;
</script>
</head>
<body>
    <div id="loading" style="display:none;"><div class="spinner"></div>جاري التحميل...</div>
    {{ top_tabs | safe }}
    {% if hero_items %}
    <div class="hero-container">
        {% for item in hero_items %}
        <div class="hero-slide {% if loop.first %}active{% endif %}" style="background-image: url('{{ item.backdrop }}');" onclick="showLoading(); location.href='/details/{{ item.media_type }}/{{ item.id }}'">
            <div class="hero-gradient"><p class="hero-title">{{ item.title }}</p></div>
        </div>
        {% endfor %}
    </div>
    <div class="carousel-dots">
        {% for item in hero_items %}<div class="dot {% if loop.first %}active{% endif %}"></div>{% endfor %}
    </div>
    {% endif %}
    <div class="section-block">
        <div class="section-header-row"><div class="section-title-custom">{{ row1_title }}</div></div>
        <div class="horizontal-grid">
            {% for item in row1_items %}
            <a href="/details/{{ item.media_type }}/{{ item.id }}" class="media-card-mini" onclick="showLoading()">
                <img src="{{ item.poster }}" alt="{{ item.title }}"><span>{{ item.title }}</span>
            </a>
            {% endfor %}
        </div>
    </div>
    <div class="section-block">
        <div class="section-header-row"><div class="section-title-custom">{{ row2_title }}</div></div>
        <div class="horizontal-grid">
            {% for item in row2_items %}
            <a href="/details/{{ item.media_type }}/{{ item.id }}" class="media-card-mini" onclick="showLoading()">
                <img src="{{ item.poster }}" alt="{{ item.title }}"><span>{{ item.title }}</span>
            </a>
            {% endfor %}
        </div>
    </div>
    <div class="section-block">
        <div class="section-header-row"><div class="section-title-custom">{{ row3_title }}</div></div>
        <div class="horizontal-grid">
            {% for item in row3_items %}
            <a href="/details/{{ item.media_type }}/{{ item.id }}" class="media-card-mini" onclick="showLoading()">
                <img src="{{ item.poster }}" alt="{{ item.title }}"><span>{{ item.title }}</span>
            </a>
            {% endfor %}
        </div>
    </div>
    {{ bottom_nav | safe }}
</body>
</html>
"""

HTML_DETAILS = """
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<title>{{ media.title }} - Vezzallo</title>
<style>
    body { background-color: #0f0f0f; color: #e0e0e0; font-family: Tahoma, sans-serif; margin: 0; padding: 15px; }
    .container { max-width: 900px; margin: auto; background: #161616; padding: 20px; border-radius: 12px; border: 1px solid #222; }
    .main-content { display: flex; flex-direction: column; gap: 15px; align-items: center; text-align: center; }
    .poster-img { width: 160px; height: 230px; object-fit: cover; border-radius: 8px; }
    .info { width: 100%; display: flex; flex-direction: column; align-items: center; }
    .info h1 { color: #fff; margin: 5px 0; font-size: 20px; font-weight: bold; }
    .meta-info { display: flex; gap: 15px; margin: 8px 0; font-size: 12px; color: #aaa; }
    .overview { line-height: 1.6; font-size: 13px; color: #ccc; margin-bottom: 12px; text-align: right; width: 100%; }
    .cast { font-size: 11px; color: #888; margin-bottom: 15px; text-align: right; width: 100%; }
    .buttons-box { display: flex; gap: 8px; justify-content: center; width: 100%; flex-wrap: wrap; }
    .back-btn, .fav-btn, .dl-btn { padding: 8px 12px; text-decoration: none; border-radius: 6px; font-weight: bold; font-size: 12px; display: inline-flex; align-items: center; gap: 5px; }
    .back-btn { background: #262626; color: white; }
    .fav-btn { background: #1c1c1c; color: #ffd700; border: 1px solid #ffd700; }
    .dl-btn { background: #1c1c1c; color: #00d2ff; border: 1px solid #00d2ff; }
    .watch-section { background: #1c1c1c; padding: 15px; border-radius: 8px; margin-top: 15px; border: 1px solid #282828; text-align: center; }
    .watch-section h3 { color: #e50914; margin-top: 0; margin-bottom: 12px; font-size: 14px; }
    .watch-inputs { display: flex; gap: 10px; justify-content: center; align-items: center; margin-bottom: 12px; }
    .watch-inputs select { padding: 6px 10px; background: #262626; color: white; border: none; border-radius: 6px; font-size: 12px; outline: none; }
    .watch-full-btn { display: block; background: #e50914; color: white; text-align: center; padding: 12px; border-radius: 6px; text-decoration: none; font-size: 14px; font-weight: bold; }
    .trailer-section { margin-top: 15px; background: #1c1c1c; padding: 12px; border-radius: 8px; border: 1px solid #282828; }
    .video-container { position: relative; width: 100%; padding-bottom: 56.25%; height: 0; border-radius: 6px; overflow: hidden; background: #000; }
    .video-container iframe { position: absolute; top: 0; left: 0; width: 100%; height: 100%; border: none; }
</style>
<script>
    var seasonsData = {
        {% for s in media.seasons %}
        "{{ s.season_number }}": "{{ s.episode_count }}",
        {% endfor %}
    };
    function updateEpisodes() {
        var sSelect = document.getElementById("seasonSelect");
        var eSelect = document.getElementById("episodeSelect");
        if(!sSelect || !eSelect) return;
        var epCount = seasonsData[sSelect.value] || 20;
        eSelect.innerHTML = "";
        for (var i = 1; i <= epCount; i++) {
            var opt = document.createElement("option");
            opt.value = i; opt.text = "الحلقة " + i;
            eSelect.appendChild(opt);
        }
        updateWatchLink();
    }
    function updateWatchLink() {
        var btn = document.getElementById("watchBtn");
        if(!btn) return;
        var mType = "{{ media.media_type }}";
        var mId = "{{ media.id }}";
        if (mType === "tv" || mType === "anime") {
            var s = document.getElementById("seasonSelect").value;
            var e = document.getElementById("episodeSelect").value;
            btn.href = "/watch/" + mType + "/" + mId + "?s=" + s + "&e=" + e;
        } else {
            btn.href = "/watch/" + mType + "/" + mId;
        }
    }
    window.onload = function() { if (document.getElementById("seasonSelect")) updateEpisodes(); };
</script>
</head>
<body>
    <div class="container">
        <div class="main-content">
            <img class="poster-img" src="{{ media.poster }}" alt="{{ media.title }}">
            <div class="info">
                <h1>{{ media.title }}</h1>
                <div class="meta-info">
                    <span>📅 الإصدار: {{ media.release_date }}</span>
                    <span>⭐ التقييم: {{ media.vote_average }} / 10</span>
                </div>
                <p class="overview"><strong>القصة:</strong> {{ media.overview }}</p>
                <p class="cast">🎬 <strong>أبطال العمل:</strong> {{ media.cast }}</p>
                <div class="buttons-box">
                    <a href="/home" class="back-btn">الرئيسية</a>
                    <a href="/add_fav/{{ media.media_type }}/{{ media.id }}" class="fav-btn">⭐ المفضلة</a>
                    <a href="/add_download/{{ media.media_type }}/{{ media.id }}" class="dl-btn">⬇️ تنزيل</a>
                </div>
            </div>
        </div>
        <div class="watch-section">
            <h3>🎬 مشاهدة العمل:</h3>
            {% if media.media_type == 'tv' or media.media_type == 'anime' %}
            <div class="watch-inputs">
                <div>
                    <label style="font-size:11px; color:#aaa;">الموسم:</label>
                    <select id="seasonSelect" onchange="updateEpisodes()">
                        {% for s in media.seasons %}
                        <option value="{{ s.season_number }}">{{ s.name }}</option>
                        {% endfor %}
                    </select>
                </div>
                <div>
                    <label style="font-size:11px; color:#aaa;">الحلقة:</label>
                    <select id="episodeSelect" onchange="updateWatchLink()"></select>
                </div>
            </div>
            <a id="watchBtn" href="#" class="watch-full-btn">مشاهدة الحلقة الآن</a>
            {% else %}
            <a id="watchBtn" href="/watch/{{ media.media_type }}/{{ media.id }}" class="watch-full-btn">مشاهدة الفيلم الآن</a>
            {% endif %}
        </div>
        {% if media.trailer %}
        <div class="trailer-section">
            <h3 style="color:#fff; font-size:14px; margin-top:0; margin-bottom:10px; text-align:right;">📺 الإعلان الترويجي:</h3>
            <div class="video-container">
                <iframe src="https://www.youtube.com/embed/{{ media.trailer }}" allowfullscreen></iframe>
            </div>
        </div>
        {% endif %}
    </div>
</body>
</html>
"""

HTML_WATCH = """
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<title>مشاهدة - Vezzallo</title>
<style>
    body { background: #000; margin: 0; padding: 0; height: 100vh; display: flex; flex-direction: column; overflow: hidden; font-family: Tahoma, sans-serif; }
    .top-bar { background: #111; padding: 10px 15px; display: flex; align-items: center; border-bottom: 1px solid #222; }
    .back-btn { background: #e50914; color: white; padding: 6px 12px; border-radius: 6px; text-decoration: none; font-size: 12px; font-weight: bold; }
    iframe { flex-grow: 1; width: 100%; border: none; }
</style>
<script>
    window.addEventListener('DOMContentLoaded', (event) => {
        document.querySelectorAll('a').forEach(el => {
            el.setAttribute('target', '_self');
        });
    });
</script>
</head>
<body>
    <div class="top-bar">
        <a href="javascript:history.back()" class="back-btn">&#8592; الرجوع</a>
    </div>
    <iframe src="{{ watch_url }}" allowfullscreen="true" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"></iframe>
</body>
</html>
"""

HTML_FAV = """
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<title>{{ title_page }} - Vezzallo</title>
<style>
    body { background-color: #0f0f0f; color: white; font-family: Tahoma, sans-serif; text-align: center; margin: 0; padding: 15px; }
    h1 { color: #e50914; font-size: 18px; margin-top: 10px; }
    .movies-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-top: 15px; padding: 0 5px 80px 5px; }
    .movie-card { background: #181818; border-radius: 8px; overflow: hidden; padding-bottom: 6px; text-decoration: none; color: white; border: 1px solid #222; }
    .movie-card img { width: 100%; height: 150px; object-fit: cover; }
    .movie-title { font-size: 11px; padding: 4px; margin: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
</style>
</head>
<body>
    <h1>{{ title_page }}</h1>
    {{ top_tabs | safe }}
    <div class="movies-grid">
        {% if items %}
            {% for item in items %}
            <a href="/details/{{ item.media_type }}/{{ item.id }}" class="movie-card">
                <img src="{{ item.poster }}" alt="{{ item.title }}">
                <h3 class="movie-title">{{ item.title }}</h3>
            </a>
            {% endfor %}
        {% else %}
            <p style="color: #aaa; margin-top: 40px; font-size: 14px; grid-column: 1 / -1;">لا توجد عناصر حالياً.</p>
        {% endif %}
    </div>
    {{ bottom_nav | safe }}
</body>
</html>
"""

HTML_PROFILE = """
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<title>حسابي - Vezzallo</title>
<style>
    body { background-color: #0f0f0f; color: white; font-family: Tahoma, sans-serif; margin: 0; padding: 15px; text-align: center; }
    .profile-header { margin-top: 10px; margin-bottom: 15px; display: flex; flex-direction: column; align-items: center; gap: 6px; }
    .avatar-circle { width: 60px; height: 60px; background: #262626; border-radius: 50%; display: flex; justify-content: center; align-items: center; font-size: 26px; border: 2px solid #e50914; }
    .section-box { max-width: 600px; margin: 10px auto; background: #161616; border-radius: 10px; padding: 12px; border: 1px solid #222; text-align: right; }
    .section-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; font-size: 13px; color: #bbb; }
    .section-header a { color: #e50914; text-decoration: none; font-size: 11px; }
    .history-row { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 5px; }
    .history-card { min-width: 90px; max-width: 90px; background: #1f1f1f; border-radius: 6px; overflow: hidden; text-decoration: none; color: white; font-size: 10px; border: 1px solid #2a2a2a; text-align: center; padding-bottom: 4px; flex-shrink: 0; }
    .history-card img { width: 100%; height: 120px; object-fit: cover; }
    .history-title { padding: 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin: 0; }
    .grid-menu { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; }
    .menu-item { background: #1f1f1f; padding: 10px; border-radius: 8px; display: flex; align-items: center; gap: 8px; text-decoration: none; color: white; border: 1px solid #2a2a2a; transition: 0.2s; }
    .menu-item:hover { border-color: #e50914; }
    .menu-item span.icon { font-size: 18px; }
    .menu-item div { display: flex; flex-direction: column; text-align: right; }
    .menu-item strong { font-size: 12px; }
    .menu-item small { color: #888; font-size: 9px; }
    .logout-btn { display: inline-block; margin-top: 12px; background: #e50914; color: white; padding: 6px 16px; border-radius: 6px; text-decoration: none; font-size: 12px; font-weight: bold; }
</style>
</head>
<body>
    <div class="profile-header">
        <div class="avatar-circle">👤</div>
        <p style="font-size: 15px; font-weight: bold; margin: 0;">{{ username }}</p>
        <a href="/logout" class="logout-btn">تسجيل الخروج</a>
    </div>
    <div class="section-box">
        <div class="section-header">
            <span>سجل المشاهدة</span>
            <a href="/history">المزيد &lt;</a>
        </div>
        <div class="history-row">
            {% if history_items %}
                {% for item in history_items %}
                <a href="/details/{{ item.media_type }}/{{ item.id }}" class="history-card">
                    <img src="{{ item.poster }}" alt="{{ item.title }}">
                    <p class="history-title">{{ item.title }}</p>
                </a>
                {% endfor %}
            {% else %}
                <p style="color: #777; font-size: 11px; text-align: center; width: 100%; margin: 8px 0;">لا يوجد سجل مشاهدة.</p>
            {% endif %}
        </div>
    </div>
    <div class="section-box">
        <div class="section-header" style="margin-bottom: 8px;"><span>العام العالمي</span></div>
        <div class="grid-menu">
            <a href="/favorites" class="menu-item">
                <span class="icon">⭐</span>
                <div><strong>المجموعة الخاصة</strong><small>الأعمال المفضلة</small></div>
            </a>
            <a href="/downloads" class="menu-item">
                <span class="icon">⬇️</span>
                <div><strong>التنزيلات الخاصة بي</strong><small>الأفلام المحفوظة</small></div>
            </a>
            <a href="/settings" class="menu-item">
                <span class="icon">⚙️</span>
                <div><strong>الإعدادات</strong><small>تخصيص التطبيق</small></div>
            </a>
            <a href="/notes" class="menu-item">
                <span class="icon">📝</span>
                <div><strong>الملاحظات</strong><small>ملاحظاتك الشخصية</small></div>
            </a>
            <a href="/share" class="menu-item" style="grid-column: span 2;">
                <span class="icon">🔗</span>
                <div><strong>المشاركة</strong><small>شارك التطبيق مع أصدقائك</small></div>
            </a>
        </div>
    </div>
    {{ bottom_nav | safe }}
</body>
</html>
"""

HTML_SETTINGS = """
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<title>الإعدادات - Vezzallo</title>
<style>
    body { background-color: #0f0f0f; color: white; font-family: Tahoma, sans-serif; margin: 0; padding: 15px; }
    h1 { color: #e50914; font-size: 18px; text-align: center; margin-bottom: 20px; }
    .settings-box { max-width: 600px; margin: auto; background: #161616; border-radius: 10px; padding: 15px; border: 1px solid #222; }
    .setting-item { display: flex; justify-content: space-between; align-items: center; padding: 12px 0; border-bottom: 1px solid #222; font-size: 13px; }
    .setting-item:last-child { border-bottom: none; }
    .setting-title { display: flex; flex-direction: column; gap: 3px; text-align: right; }
    .setting-title strong { color: #fff; font-size: 13px; }
    .setting-title small { color: #888; font-size: 10px; }
    .action-btn { background: #262626; color: white; padding: 6px 12px; border-radius: 6px; text-decoration: none; font-size: 11px; border: 1px solid #333; }
    .action-btn.danger { background: rgba(229, 9, 20, 0.2); color: #ff5555; border-color: #e50914; }
    .back-link { display: block; text-align: center; margin-top: 20px; color: #aaa; text-decoration: none; font-size: 12px; }
</style>
</head>
<body>
    <h1>⚙️ إعدادات التطبيق</h1>
    <div class="settings-box">
        <div class="setting-item">
            <div class="setting-title">
                <strong>حساب المستخدم</strong>
                <small>{{ session.get('user_email') }}</small>
            </div>
            <span style="color: #46d369; font-size: 11px; font-weight: bold;">متصل 🟢</span>
        </div>
        <div class="setting-item">
            <div class="setting-title">
                <strong>إصدار التطبيق</strong>
                <small>Vezzallo Web v1.2</small>
            </div>
            <span style="color: #aaa; font-size: 11px;">محدث</span>
        </div>
        <div class="setting-item">
            <div class="setting-title">
                <strong>مسح سجل المشاهدة</strong>
                <small>حذف جميع الأفلام المسجلة في السجل</small>
            </div>
            <a href="/clear_history" class="action-btn danger">مسح السجل</a>
        </div>
        <div class="setting-item">
            <div class="setting-title">
                <strong>لغة التطبيق</strong>
                <small>اللغة العربية (افتراضي)</small>
            </div>
            <span style="color: #aaa; font-size: 11px;">العربية</span>
        </div>
    </div>
    <a href="/profile" class="back-link">&#8592; الرجوع إلى الحساب</a>
</body>
</html>
"""

HTML_AUTH = """
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<title>Vezzallo - عالم الترفيه</title>
<style>
    body {
        margin: 0; padding: 0;
        background: linear-gradient(rgba(0,0,0,0.8), rgba(0,0,0,0.9)), url('https://image.tmdb.org/t/p/original/wwemzKWzjKYJFfCeiB57q3r4Bcm.jpg');
        background-size: cover; background-position: center;
        height: 100vh; display: flex; justify-content: center; align-items: center;
        font-family: Tahoma, sans-serif; color: white;
    }
    .auth-card {
        background: rgba(18, 18, 18, 0.92);
        backdrop-filter: blur(14px);
        -webkit-backdrop-filter: blur(14px);
        border: 1px solid rgba(255, 255, 255, 0.08);
        padding: 25px 20px;
        border-radius: 18px;
        width: 88%;
        max-width: 340px;
        text-align: center;
        box-shadow: 0 15px 35px rgba(0,0,0,0.95);
    }
    .logo-area { font-size: 24px; font-weight: bold; color: #e50914; margin-bottom: 15px; letter-spacing: 1px; display: flex; align-items: center; justify-content: center; gap: 8px; }
    .error-box { background: rgba(229, 9, 20, 0.2); border: 1px solid #e50914; color: #ff8b8b; padding: 8px; border-radius: 6px; font-size: 11px; margin-bottom: 12px; }
    .input-group { margin-bottom: 10px; text-align: right; }
    .input-group input { width: 100%; padding: 11px 14px; background: rgba(28, 28, 28, 0.95); border: 1px solid #333; border-radius: 10px; color: white; font-size: 13px; outline: none; box-sizing: border-box; }
    .submit-btn { width: 100%; padding: 12px; background: linear-gradient(135deg, #e50914, #b20710); color: white; border: none; border-radius: 10px; font-size: 13px; font-weight: bold; cursor: pointer; margin-top: 6px; box-shadow: 0 4px 15px rgba(229, 9, 20, 0.4); }
    
    .divider { margin: 15px 0; display: flex; align-items: center; text-align: center; color: #666; font-size: 11px; }
    .divider::before, .divider::after { content: ''; flex: 1; border-bottom: 1px solid #333; }
    .divider::before { margin-left: 10px; }
    .divider::after { margin-right: 10px; }

    .social-btn { display: flex; align-items: center; justify-content: center; gap: 10px; width: 100%; padding: 10px; color: white; border: none; border-radius: 10px; font-size: 12px; font-weight: bold; cursor: pointer; margin-bottom: 8px; text-decoration: none; transition: 0.2s; }
    .social-btn.fb { background: #1877f2; }
    .social-btn.fb:hover { background: #145dbf; }
    .social-btn.apple { background: #000; border: 1px solid #444; }
    .social-btn.apple:hover { background: #222; }

    .switch-link { margin-top: 15px; display: block; font-size: 11px; color: #aaa; text-decoration: none; }
</style>
</head>
<body>
    <div class="auth-card">
        <div class="logo-area">Vezzallo 🎬</div>
        {% if error %}
        <div class="error-box">{{ error }}</div>
        {% endif %}
        
        <form method="POST">
            {% if mode == 'register' %}
            <div class="input-group"><input type="text" name="username" placeholder="اسم المستخدم" required></div>
            {% endif %}
            <div class="input-group"><input type="email" name="email" placeholder="البريد الإلكتروني" required></div>
            <div class="input-group"><input type="password" name="password" placeholder="كلمة المرور" required></div>
            <button type="submit" class="submit-btn">{{ 'إنشاء حساب جديد' if mode == 'register' else 'تسجيل الدخول' }}</button>
        </form>

        <div class="divider">أو المتابعة عبر</div>

        <a href="/social_login/facebook" class="social-btn fb">
            <span>📘</span> Continue with Facebook
        </a>
        <a href="/social_login/apple" class="social-btn apple">
            <span>🍎</span> Continue with Apple
        </a>

        {% if mode == 'register' %}
        <a href="/login" class="switch-link">لديك حساب بالفعل؟ سجل الدخول هنا</a>
        {% else %}
        <a href="/register" class="switch-link">ليس لديك حساب؟ انضم إلينا الآن</a>
        {% endif %}
    </div>
</body>
</html>
"""

HTML_VIP = """
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<title>مركز VIP - Vezzallo</title>
<style>
    body { background-color: #0f0f0f; color: white; font-family: Tahoma, sans-serif; text-align: center; padding: 40px 20px; }
    h1 { color: #ffd700; font-size: 22px; }
    p { color: #aaa; font-size: 14px; margin-top: 10px; }
</style>
</head>
<body>
    <h1>👑 مركز VIP حصري</h1>
    <p>أنت تستخدم النسخة الاحترافية الكاملة مجاناً!</p>
    {{ bottom_nav | safe }}
</body>
</html>
"""

HTML_SHARE = """
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<title>مشاركة التطبيق - Vezzallo</title>
<style>
    body { background-color: #0f0f0f; color: white; font-family: Tahoma, sans-serif; margin: 0; padding: 20px; text-align: center; }
    .share-container { max-width: 500px; margin: 40px auto; background: #161616; padding: 25px; border-radius: 12px; border: 1px solid #222; box-shadow: 0 10px 30px rgba(0,0,0,0.8); }
    h1 { color: #e50914; font-size: 20px; margin-bottom: 10px; }
    p { color: #aaa; font-size: 13px; line-height: 1.6; margin-bottom: 20px; }
    .link-box { background: #1c1c1c; padding: 12px; border-radius: 8px; border: 1px solid #333; color: #fff; font-size: 13px; margin-bottom: 15px; word-break: break-all; }
    .action-btn { background: #e50914; color: white; border: none; padding: 10px 20px; border-radius: 6px; font-weight: bold; font-size: 13px; cursor: pointer; text-decoration: none; display: inline-block; transition: 0.2s; }
    .action-btn:hover { background: #b20710; }
    .back-link { display: block; margin-top: 20px; color: #888; text-decoration: none; font-size: 12px; }
</style>
<script>
    function copyLink() {
        navigator.clipboard.writeText("https://github.com/Vezzallo/App");
        alert("تم نسخ رابط التطبيق بنجاح!");
    }
</script>
</head>
<body>
    <div class="share-container">
        <h1>🔗 شارك تطبيق Vezzallo</h1>
        <p>استمتع بمشاهدة أحدث الأفلام والمسلسلات مع أصدقائك عبر مشاركة هذا التطبيق الرائع!</p>
        <div class="link-box">https://github.com/Vezzallo/App</div>
        <button onclick="copyLink()" class="action-btn">نسخ رابط التطبيق</button>
        <a href="/profile" class="back-link">&#8592; الرجوع إلى الحساب</a>
    </div>
</body>
</html>
"""

HTML_NOTES = """
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<title>الملاحظات - Vezzallo</title>
<style>
    body { background-color: #0f0f0f; color: white; font-family: Tahoma, sans-serif; margin: 0; padding: 20px; text-align: center; }
    .notes-container { max-width: 500px; margin: 20px auto; background: #161616; padding: 20px; border-radius: 12px; border: 1px solid #222; text-align: right; }
    h1 { color: #e50914; font-size: 18px; text-align: center; margin-bottom: 15px; }
    textarea { width: 100%; height: 180px; background: #1c1c1c; border: 1px solid #333; border-radius: 8px; color: white; padding: 10px; font-size: 13px; outline: none; resize: none; box-sizing: border-box; }
    .save-btn { width: 100%; background: #e50914; color: white; border: none; padding: 10px; border-radius: 6px; font-weight: bold; font-size: 13px; cursor: pointer; margin-top: 10px; }
    .back-link { display: block; text-align: center; margin-top: 15px; color: #888; text-decoration: none; font-size: 12px; }
</style>
</head>
<body>
    <div class="notes-container">
        <h1>📝 ملاحظاتك الشخصية</h1>
        <form method="POST">
            <textarea name="note_content" placeholder="اكتب ملاحظاتك، أفكارك، أو قائمة الأفلام التي تريد مشاهدتها لاحقاً...">{{ note_text }}</textarea>
            <button type="submit" class="save-btn">حفظ الملاحظات</button>
        </form>
        <a href="/profile" class="back-link">&#8592; الرجوع إلى الحساب</a>
    </div>
</body>
</html>
"""

@app.route("/")
def splash():
    # تعديل مسار الصفحة الافتتاحية: إذا كان المستخدم مسجل دخول بالفعل، توجه مباشرة للرئيسية (/home)
    if session.get("user_email"):
        return redirect(url_for("index"))
    return render_template_string(HTML_SPLASH)

@app.route("/login", methods=["GET", "POST"])
def login():
    global USERS_DB
    error = None
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")
        USERS_DB = load_users_db()
        if email in USERS_DB and USERS_DB[email]["password"] == password:
            session.permanent = True  # تفعيل جلسة دائمة
            session["user_email"] = email
            session["username"] = USERS_DB[email]["username"]
            session["favorites"] = USERS_DB[email]["favorites"]
            session["downloads"] = USERS_DB[email]["downloads"]
            session["history"] = USERS_DB[email]["history"]
            session["notes"] = USERS_DB[email].get("notes", "")
            return redirect(url_for("index"))
        else:
            error = "البريد الإلكتروني أو كلمة المرور غير صحيحة."
    return render_template_string(HTML_AUTH, mode="login", error=error)

@app.route("/register", methods=["GET", "POST"])
def register():
    global USERS_DB
    error = None
    if request.method == "POST":
        username = request.form.get("username")
        email = request.form.get("email")
        password = request.form.get("password")
        USERS_DB = load_users_db()
        if email in USERS_DB:
            error = "هذا البريد الإلكتروني مسجل مسبقاً."
        else:
            USERS_DB[email] = {
                "username": username,
                "password": password,
                "favorites": [],
                "downloads": [],
                "history": [],
                "notes": ""
            }
            save_users_db(USERS_DB)
            session.permanent = True  # تفعيل جلسة دائمة
            session["user_email"] = email
            session["username"] = username
            session["favorites"] = []
            session["downloads"] = []
            session["history"] = []
            session["notes"] = ""
            return redirect(url_for("index"))
    return render_template_string(HTML_AUTH, mode="register", error=error)

@app.route("/social_login/<platform>")
def social_login(platform):
    if platform == "facebook":
        fb_auth_url = (
            f"https://www.facebook.com/v12.0/dialog/oauth?"
            f"client_id={FB_CLIENT_ID}&redirect_uri={urllib.parse.quote(REDIRECT_URI)}&scope=email,public_profile"
        )
        return redirect(fb_auth_url)
    elif platform == "apple":
        return redirect(url_for("login"))
    return redirect(url_for("login"))

@app.route("/social_callback/<platform>")
def social_callback(platform):
    global USERS_DB
    code = request.args.get("code")
    if not code:
        return redirect(url_for("login"))
    
    if platform == "facebook":
        token_url = f"https://graph.facebook.com/v12.0/oauth/access_token?client_id={FB_CLIENT_ID}&redirect_uri={urllib.parse.quote(REDIRECT_URI)}&client_secret={FB_CLIENT_SECRET}&code={code}"
        token_res = requests.get(token_url)
        if token_res.status_code == 200:
            token_data = token_res.json()
            access_token = token_data.get("access_token")
            
            me_url = f"https://graph.facebook.com/me?fields=id,name,email&access_token={access_token}"
            me_res = requests.get(me_url)
            if me_res.status_code == 200:
                user_info = me_res.json()
                email = user_info.get("email", f"{user_info.get('id')}@facebook.com")
                name = user_info.get("name", "مستخدم فيسبوك")
                
                USERS_DB = load_users_db()
                if email not in USERS_DB:
                    USERS_DB[email] = {
                        "username": name,
                        "password": "oauth_facebook_user",
                        "favorites": [],
                        "downloads": [],
                        "history": [],
                        "notes": ""
                    }
                    save_users_db(USERS_DB)
                
                session.permanent = True  # تفعيل جلسة دائمة
                session["user_email"] = email
                session["username"] = USERS_DB[email]["username"]
                session["favorites"] = USERS_DB[email]["favorites"]
                session["downloads"] = USERS_DB[email]["downloads"]
                session["history"] = USERS_DB[email]["history"]
                session["notes"] = USERS_DB[email].get("notes", "")
                return redirect(url_for("index"))
                
    return redirect(url_for("login"))

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

def save_user_session():
    global USERS_DB
    email = session.get("user_email")
    if email:
        USERS_DB = load_users_db()
        if email not in USERS_DB:
            USERS_DB[email] = {"username": session.get("username", "مستخدم"), "password": "", "favorites": [], "downloads": [], "history": [], "notes": ""}
        USERS_DB[email]["favorites"] = session.get("favorites", [])
        USERS_DB[email]["downloads"] = session.get("downloads", [])
        USERS_DB[email]["history"] = session.get("history", [])
        USERS_DB[email]["notes"] = session.get("notes", "")
        save_users_db(USERS_DB)

@app.route("/home")
def index():
    if "user_email" not in session: return redirect(url_for("login"))
    query = request.args.get('q', '')
    if query:
        url = f"https://api.themoviedb.org/3/search/multi?api_key={TMDB_API_KEY}&query={query}&language=ar"
        res = requests.get(url)
        items_list = []
        if res.status_code == 200:
            for item in res.json().get('results', []):
                m_type = item.get('media_type', 'movie')
                if m_type in ['movie', 'tv']:
                    p_path = item.get('poster_path')
                    items_list.append({
                        "id": item.get('id'),
                        "title": item.get('title') or item.get('name'),
                        "poster": f"https://image.tmdb.org/t/p/w500{p_path}" if p_path else "https://via.placeholder.com/180x250?text=No+Image",
                        "media_type": m_type
                    })
        top_tabs_rendered = TOP_TABS.replace('{{ search_query }}', query)
        return render_template_string(HTML_FAV, items=items_list, bottom_nav=BOTTOM_NAV, top_tabs=top_tabs_rendered, active_tab='home', title_page=f"نتائج البحث: {query}", search_query=query)

    hero_items = fetch_tmdb_list("trending/all/day", "movie", limit=5)
    row1_items = fetch_tmdb_list("movie/now_playing", "movie", limit=60)
    row2_items = fetch_tmdb_list("tv/popular", "tv", limit=60)
    row3_items = fetch_tmdb_list("movie/popular", "movie", limit=60)
    top_tabs_rendered = TOP_TABS.replace('{{ search_query }}', query)
    return render_template_string(HTML_HOME, page_title="الصفحة الرئيسية", active_page="home", hero_items=hero_items, row1_title="أحدث الإصدارات السينمائية", row1_items=row1_items, row2_title="سلسلة مثيرة وحماسية", row2_items=row2_items, row3_title="الأفلام الرائجة عالمياً", row3_items=row3_items, top_tabs=top_tabs_rendered, bottom_nav=BOTTOM_NAV)

@app.route("/movies-all")
def movies_all():
    if "user_email" not in session: return redirect(url_for("login"))
    hero_items = fetch_tmdb_list("movie/popular", "movie", limit=5)
    row1_items = fetch_tmdb_list("movie/top_rated", "movie", limit=60)
    row2_items = fetch_tmdb_list("movie/upcoming", "movie", limit=60)
    row3_items = fetch_tmdb_list("discover/movie", "movie", limit=60, extra_params="&sort_by=revenue.desc")
    top_tabs_rendered = TOP_TABS.replace('{{ search_query }}', '')
    return render_template_string(HTML_HOME, page_title="جميع الأفلام", active_page="movies", hero_items=hero_items, row1_title="أفلام عالية التقييم", row1_items=row1_items, row2_title="أفلام قادمة قريباً", row2_items=row2_items, row3_title="الأفلام الأكثر إيراداً", row3_items=row3_items, top_tabs=top_tabs_rendered, bottom_nav=BOTTOM_NAV)

@app.route("/series-all")
def series_all():
    if "user_email" not in session: return redirect(url_for("login"))
    hero_items = fetch_tmdb_list("tv/popular", "tv", limit=5)
    row1_items = fetch_tmdb_list("tv/top_rated", "tv", limit=60)
    row2_items = fetch_tmdb_list("tv/on_the_air", "tv", limit=60)
    row3_items = fetch_tmdb_list("trending/tv/week", "tv", limit=60)
    top_tabs_rendered = TOP_TABS.replace('{{ search_query }}', '')
    return render_template_string(HTML_HOME, page_title="جميع المسلسلات", active_page="series", hero_items=hero_items, row1_title="مسلسلات أسطورية", row1_items=row1_items, row2_title="تُعرض حالياً", row2_items=row2_items, row3_title="مسلسلات الأسبوع الرائجة", row3_items=row3_items, top_tabs=top_tabs_rendered, bottom_nav=BOTTOM_NAV)

@app.route("/drama-short")
def drama_short():
    if "user_email" not in session: return redirect(url_for("login"))
    hero_items = fetch_tmdb_list("discover/tv", "tv", limit=5, extra_params="&with_genres=18&with_runtime.lte=45")
    row1_items = fetch_tmdb_list("discover/tv", "tv", limit=60, extra_params="&with_genres=18")
    row2_items = fetch_tmdb_list("tv/top_rated", "tv", limit=60)
    row3_items = fetch_tmdb_list("trending/tv/week", "tv", limit=60)
    top_tabs_rendered = TOP_TABS.replace('{{ search_query }}', '')
    return render_template_string(HTML_HOME, page_title="دراما قصيرة", active_page="short", hero_items=hero_items, row1_title="أحدث الدراما القصيرة", row1_items=row1_items, row2_title="مسلسلات قصيرة مميزة", row2_items=row2_items, row3_title="الأكثر مشاهدة", row3_items=row3_items, top_tabs=top_tabs_rendered, bottom_nav=BOTTOM_NAV)

@app.route("/drama-korean")
def drama_korean():
    if "user_email" not in session: return redirect(url_for("login"))
    hero_items = fetch_tmdb_list("discover/tv", "tv", limit=5, extra_params="&with_original_language=ko")
    row1_items = fetch_tmdb_list("discover/tv", "tv", limit=60, extra_params="&with_original_language=ko&sort_by=popularity.desc")
    row2_items = fetch_tmdb_list("discover/tv", "tv", limit=60, extra_params="&with_original_language=ko&with_genres=18")
    row3_items = fetch_tmdb_list("discover/tv", "tv", limit=60, extra_params="&with_original_language=ko&vote_average.gte=8")
    top_tabs_rendered = TOP_TABS.replace('{{ search_query }}', '')
    return render_template_string(HTML_HOME, page_title="دراما كورية", active_page="korean", hero_items=hero_items, row1_title="دراما كورية شهيرة", row1_items=row1_items, row2_title="مسلسلات رومانسية ودرامية كورية", row2_items=row2_items, row3_title="الأعلى تقييماً", row3_items=row3_items, top_tabs=top_tabs_rendered, bottom_nav=BOTTOM_NAV)

@app.route("/drama-turkish")
def drama_turkish():
    if "user_email" not in session: return redirect(url_for("login"))
    hero_items = fetch_tmdb_list("discover/tv", "tv", limit=5, extra_params="&with_original_language=tr")
    row1_items = fetch_tmdb_list("discover/tv", "tv", limit=60, extra_params="&with_original_language=tr&sort_by=popularity.desc")
    row2_items = fetch_tmdb_list("discover/tv", "tv", limit=60, extra_params="&with_original_language=tr&with_genres=18")
    row3_items = fetch_tmdb_list("discover/tv", "tv", limit=60, extra_params="&with_original_language=tr&vote_average.gte=7.5")
    top_tabs_rendered = TOP_TABS.replace('{{ search_query }}', '')
    return render_template_string(HTML_HOME, page_title="الدراما التركية", active_page="turkish", hero_items=hero_items, row1_title="أحدث المسلسلات التركية", row1_items=row1_items, row2_title="دراما تركية مشهورة", row2_items=row2_items, row3_title="أعمال تركية مختارة", row3_items=row3_items, top_tabs=top_tabs_rendered, bottom_nav=BOTTOM_NAV)

@app.route("/anime-cartoons")
def anime_cartoons():
    if "user_email" not in session: return redirect(url_for("login"))
    hero_items = fetch_tmdb_list("discover/tv", "tv", limit=5, extra_params="&with_genres=16")
    row1_items = fetch_tmdb_list("discover/tv", "tv", limit=60, extra_params="&with_genres=16&sort_by=popularity.desc")
    row2_items = fetch_tmdb_list("discover/tv", "tv", limit=60, extra_params="&with_genres=16&vote_average.gte=8.2")
    row3_items = fetch_tmdb_list("trending/tv/week", "tv", limit=60, extra_params="&with_genres=16")
    top_tabs_rendered = TOP_TABS.replace('{{ search_query }}', '')
    return render_template_string(HTML_HOME, page_title="أنمي و كرتون", active_page="anime", hero_items=hero_items, row1_title="أنمي رائج حالياً", row1_items=row1_items, row2_title="أنمي أسطوري عالي التقييم", row2_items=row2_items, row3_title="تصنيفات كرتونية مميزة", row3_items=row3_items, top_tabs=top_tabs_rendered, bottom_nav=BOTTOM_NAV)

@app.route("/details/<media_type>/<int:media_id>")
def media_details(media_type, media_id):
    if "user_email" not in session: return redirect(url_for("login"))
    media = get_media_details(media_id, media_type)
    if not media: return "العنصر غير موجود", 404
    if 'history' not in session: session['history'] = []
    history_entry = {"id": media_id, "media_type": media_type, "title": media['title'], "poster": media['poster']}
    if history_entry in session['history']: session['history'].remove(history_entry)
    session['history'].insert(0, history_entry)
    session['history'] = session['history'][:10]
    session.modified = True
    save_user_session()
    return render_template_string(HTML_DETAILS, media=media)

@app.route("/watch/<media_type>/<int:media_id>")
def watch_media(media_type, media_id):
    if "user_email" not in session: return redirect(url_for("login"))
    if media_type in ['tv', 'anime']:
        season = request.args.get('s', '1')
        episode = request.args.get('e', '1')
        watch_url = f"https://vidsrc.pm/embed/tv?tmdb={media_id}&season={season}&episode={episode}"
    else:
        watch_url = f"https://vidsrc.pm/embed/movie?tmdb={media_id}"
    return render_template_string(HTML_WATCH, watch_url=watch_url, media_type=media_type, media_id=media_id)

@app.route("/add_fav/<media_type>/<int:media_id>")
def add_fav(media_type, media_id):
    if "user_email" not in session: return redirect(url_for("login"))
    if 'favorites' not in session: session['favorites'] = []
    fav_entry = {"id": media_id, "media_type": media_type}
    if fav_entry not in session['favorites']:
        session['favorites'].append(fav_entry)
        session.modified = True
        save_user_session()
    return redirect(url_for('favorites'))

@app.route("/favorites")
def favorites():
    if "user_email" not in session: return redirect(url_for("login"))
    fav_list = session.get('favorites', [])
    items = [get_media_details(f['id'], f['media_type']) for f in fav_list]
    items = [i for i in items if i]
    return render_template_string(HTML_FAV, items=items, bottom_nav=BOTTOM_NAV, active_tab='fav', title_page="قائمتك المفضلة ⭐")

@app.route("/add_download/<media_type>/<int:media_id>")
def add_download(media_type, media_id):
    if "user_email" not in session: return redirect(url_for("login"))
    if 'downloads' not in session: session['downloads'] = []
    dl_entry = {"id": media_id, "media_type": media_type}
    if dl_entry not in session['downloads']:
        session['downloads'].append(dl_entry)
        session.modified, session.permanent = True, True
        save_user_session()
    return redirect(url_for('downloads'))

@app.route("/downloads")
def downloads():
    if "user_email" not in session: return redirect(url_for("login"))
    dl_list = session.get('downloads', [])
    items = [get_media_details(d['id'], d['media_type']) for d in dl_list]
    items = [i for i in items if i]
    return render_template_string(HTML_FAV, items=items, bottom_nav=BOTTOM_NAV, active_tab='profile', title_page="التنزيلات الخاصة بي ⬇️")

@app.route("/profile")
def profile():
    if "user_email" not in session: return redirect(url_for("login"))
    history_items = session.get('history', [])
    username = session.get('username', 'مستخدم Vezzallo')
    return render_template_string(HTML_PROFILE, history_items=history_items, username=username, bottom_nav=BOTTOM_NAV, active_tab='profile')

@app.route("/history")
def history():
    if "user_email" not in session: return redirect(url_for("login"))
    history_items = session.get('history', [])
    return render_template_string(HTML_FAV, items=history_items, bottom_nav=BOTTOM_NAV, active_tab='profile', title_page="سجل المشاهدة 🕒")

@app.route("/vip")
def vip():
    if "user_email" not in session: return redirect(url_for("login"))
    return render_template_string(HTML_VIP, bottom_nav=BOTTOM_NAV, active_tab='vip')

@app.route("/settings")
def settings():
    if "user_email" not in session: return redirect(url_for("login"))
    return render_template_string(HTML_SETTINGS)

@app.route("/clear_history")
def clear_history():
    if "user_email" not in session: return redirect(url_for("login"))
    session['history'] = []
    session.modified = True
    save_user_session()
    return redirect(url_for("settings"))

@app.route("/notes", methods=["GET", "POST"])
def notes():
    if "user_email" not in session: return redirect(url_for("login"))
    if request.method == "POST":
        session["notes"] = request.form.get("note_content", "")
        session.modified = True
        save_user_session()
    note_text = session.get("notes", "")
    return render_template_string(HTML_NOTES, note_text=note_text)

@app.route("/share")
def share():
    if "user_email" not in session: return redirect(url_for("login"))
    return render_template_string(HTML_SHARE)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port)
