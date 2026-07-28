"""홈 대시보드 뷰 - HomeView.svelte 포팅 (다크 UI 매칭)"""
import streamlit as st
from core.es_client import search_elasticsearch, count_elasticsearch, get_es_health

TARGET_INDEX = "hf_prd_search"


@st.cache_data(ttl=300)
def get_product_count() -> int:
    query = {"query": {"bool": {"filter": [{"term": {"deleteYn": "N"}}, {"term": {"prdType": "P"}}]}}}
    try:
        return count_elasticsearch(TARGET_INDEX, query)
    except Exception:
        return 0


@st.cache_data(ttl=300)
def get_search_stats():
    query = {
        "size": 0,
        "query": {"bool": {"filter": [
            {"range": {"@timestamp": {"gte": "now-2d/d", "time_zone": "+09:00"}}},
            {"term": {"is_brand_search": False}},
            {"term": {"is_re_search": False}},
            {"term": {"is_keyword": True}},
        ]}},
        "aggs": {
            "today_so_far": {"filter": {"range": {"@timestamp": {"gte": "now/d", "lt": "now", "time_zone": "+09:00"}}}},
            "today_fail": {"filter": {"bool": {"must": [
                {"range": {"@timestamp": {"gte": "now/d", "lt": "now", "time_zone": "+09:00"}}},
                {"range": {"result_item_count": {"lte": 0}}},
            ]}}},
            "yesterday_same_time": {"filter": {"range": {"@timestamp": {"gte": "now-1d/d", "lt": "now-1d", "time_zone": "+09:00"}}}},
        },
    }
    try:
        res = search_elasticsearch("hf_search_keywords", query)
        aggs = res.get("aggregations", {})
        today = aggs.get("today_so_far", {}).get("doc_count", 0)
        fail = aggs.get("today_fail", {}).get("doc_count", 0)
        yesterday = aggs.get("yesterday_same_time", {}).get("doc_count", 0)
        change = ((today - yesterday) / yesterday * 100) if yesterday > 0 else 0
        fail_rate = (fail / today * 100) if today > 0 else 0
        return today, yesterday, change, fail_rate
    except Exception:
        return 0, 0, 0, 0


@st.cache_data(ttl=300)
def get_es_health_status():
    try:
        health_list = get_es_health()
        if health_list:
            return health_list[0].get("status", "unknown"), health_list[0].get("active_shards_percent", "0%")
        return "unknown", "0%"
    except Exception:
        return "error", "N/A"


@st.cache_data(ttl=300)
def get_rising_keywords():
    query = {
        "size": 0,
        "query": {"bool": {"filter": [{"range": {"@timestamp": {"gte": "now-25h"}}}]}},
        "aggs": {
            "rising_keywords": {
                "terms": {"field": "keyword.keyword", "size": 50},
                "aggs": {
                    "current_period": {"filter": {"range": {"@timestamp": {"gte": "now-1h", "lt": "now"}}}},
                    "yesterday_period": {"filter": {"range": {"@timestamp": {"gte": "now-25h", "lt": "now-24h"}}}},
                    "min_count_filter": {
                        "bucket_selector": {
                            "buckets_path": {"currCount": "current_period._count"},
                            "script": "params.currCount >= 10",
                        }
                    },
                    "rising_score": {
                        "bucket_script": {
                            "buckets_path": {"curr": "current_period._count", "prev": "yesterday_period._count"},
                            "script": "(params.curr - params.prev) / (params.prev + 10.0)",
                        }
                    },
                    "sort_by_rising": {
                        "bucket_sort": {"sort": [{"rising_score": {"order": "desc"}}], "size": 20}
                    },
                },
            }
        },
    }
    try:
        res = search_elasticsearch("hf_search_keywords", query)
        buckets = res.get("aggregations", {}).get("rising_keywords", {}).get("buckets", [])
        return [
            {"keyword": b.get("key", ""), "count": b.get("current_period", {}).get("doc_count", 0),
             "rising_score": round(b.get("rising_score", {}).get("value", 0), 2)}
            for b in buckets
        ]
    except Exception:
        return []


def _stat_card(label: str, value: str, change: str, color: str, trend: str):
    """원본 UI와 동일한 스타일의 메트릭 카드 HTML"""
    trend_icon = {"up": "↑", "down": "↓", "neutral": ""}
    trend_color = {"up": "#4ade80", "down": "#f87171", "neutral": "#a1a1aa"}
    badge_color = trend_color.get(trend, "#a1a1aa")
    icon = trend_icon.get(trend, "")
    badge_html = f'<span style="background:{badge_color}22;color:{badge_color};padding:2px 8px;border-radius:20px;font-size:11px;font-weight:700">{icon} {change}</span>' if change != "-" else f'<span style="background:#ffffff0a;color:#71717a;padding:2px 8px;border-radius:20px;font-size:11px;font-weight:700">-</span>'

    return f"""
    <div style="
        position:relative; padding:28px;
        background:#18181b; border:1px solid #27272a;
        border-radius:24px; overflow:hidden;
        transition:all 0.3s;
    ">
        <div style="position:absolute;top:0;right:0;width:80px;height:80px;background:{color};border-radius:50%;filter:blur(40px);opacity:0.12"></div>
        <div style="position:relative">
            <div style="font-size:11px;font-weight:800;color:#71717a;text-transform:uppercase;letter-spacing:3px;margin-bottom:16px">{label}</div>
            <div style="display:flex;align-items:flex-end;justify-content:space-between">
                <div style="font-size:28px;font-weight:900;font-family:monospace;color:#fafafa">{value}</div>
                {badge_html}
            </div>
        </div>
    </div>
    """


def _keyword_row(i: int, keyword: str, count: int, score: float):
    """급상승 키워드 행 HTML"""
    crown = '<span style="position:absolute;top:-8px;left:-8px;font-size:16px">👑</span>' if i == 0 else ""
    score_badge = ""
    if score > 0:
        pct = int(score * 100)
        score_badge = f'<span style="background:#4ade8020;color:#4ade80;padding:3px 8px;border-radius:12px;font-size:10px;font-weight:700">↑ {pct}%</span>'
    else:
        score_badge = f'<span style="background:#ffffff08;color:#71717a;padding:3px 8px;border-radius:12px;font-size:10px;font-weight:700">-</span>'

    return f"""
    <div style="
        display:flex;align-items:center;justify-content:space-between;
        padding:16px 20px;background:#ffffff0a;border:1px solid #ffffff10;
        border-radius:16px;margin-bottom:8px;
        transition:all 0.2s;
    ">
        <div style="display:flex;align-items:center;gap:20px">
            <div style="position:relative">
                <span style="font-size:24px;font-weight:900;font-family:monospace;color:#ffffff30">0{i+1}</span>
                {crown}
            </div>
            <span style="font-weight:900;font-size:16px;color:#fff;letter-spacing:-0.5px">{keyword}</span>
        </div>
        <div style="display:flex;align-items:center;gap:16px">
            <div style="text-align:right">
                <div style="font-family:monospace;font-size:16px;font-weight:900;color:#fff">{count:,}</div>
                <div style="font-size:9px;color:#93c5fd;text-transform:uppercase;font-weight:700;letter-spacing:1px;opacity:0.6">Volume</div>
            </div>
            {score_badge}
        </div>
    </div>
    """


def render():
    # 타이틀 (원본 UI와 동일한 스타일)
    st.html("""
    <h2 style="
        font-size:28px;font-weight:900;letter-spacing:-1px;
        background:linear-gradient(to right,#fafafa,#71717a);
        -webkit-background-clip:text;-webkit-text-fill-color:transparent;
        margin-bottom:8px;
    ">안녕하세요! 관리자님</h2>
    <p style="color:#71717a;font-size:14px;line-height:1.8;max-width:600px;margin-bottom:32px">
        검색 엔진의 현재 상태와 주요 지표를 요약한 대시보드입니다.<br>
        각 탭을 이동하여 검색 품질을 관리하고 로그를 분석해보세요.
    </p>
    """)

    # Stats Grid
    product_count = get_product_count()
    today_count, yesterday_count, change_rate, fail_rate = get_search_stats()
    es_status, es_shards = get_es_health_status()

    if es_status == "green":
        es_label, es_color, es_trend = "정상", "#4ade80", "up"
    elif es_status == "red":
        es_label, es_color, es_trend = "위험", "#f87171", "down"
    else:
        es_label, es_color, es_trend = "경고", "#fbbf24", "neutral"

    trend = "up" if change_rate >= 0 else "down"
    change_str = f"{change_rate:+.1f}%"

    card_html = f"""
    <div class="stat-grid">
        {_stat_card("총 상품 수", f"{product_count:,}", "-", "#3b82f6", "neutral")}
        {_stat_card("오늘 검색량", f"{today_count:,}", change_str, "#8b5cf6", trend)}
        {_stat_card("검색 실패율", f"{fail_rate:.1f}%", "-", "#10b981", "neutral")}
        {_stat_card("ES 상태", es_label, f"Active {es_shards}", es_color, es_trend)}
    </div>
    """
    st.html(card_html)

    # 하단 영역: 급상승 키워드 + 빠른 도구
    rising = get_rising_keywords()

    keyword_rows = ""
    if rising:
        for i, kw in enumerate(rising[:5]):
            keyword_rows += _keyword_row(i, kw["keyword"], kw["count"], kw["rising_score"])
    else:
        keyword_rows = '<div style="text-align:center;padding:40px;color:#60a5fa80;font-style:italic">데이터를 불러오는 중...</div>'

    # 전체보기 다이얼로그용 키워드
    all_keyword_rows = ""
    if rising:
        for i, kw in enumerate(rising[:20]):
            all_keyword_rows += _keyword_row(i, kw["keyword"], kw["count"], kw["rising_score"])

    col_left, col_right = st.columns([2, 1])

    with col_left:
        st.html(f"""
        <div style="
            padding:32px;
            background:linear-gradient(135deg,#4f46e5,#2563eb,#3b82f6);
            border-radius:40px;color:#fff;position:relative;overflow:hidden;
        ">
            <div style="position:absolute;top:-20%;right:-10%;width:60%;height:80%;background:#818cf8;border-radius:50%;filter:blur(120px);opacity:0.3"></div>
            <div style="position:absolute;bottom:-20%;left:-10%;width:50%;height:70%;background:#38bdf8;border-radius:50%;filter:blur(100px);opacity:0.3"></div>
            <div style="position:relative">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:28px">
                    <div>
                        <h4 style="font-size:22px;font-weight:900;letter-spacing:-0.5px;display:flex;align-items:center;gap:8px;margin:0">
                            실시간 인기 검색용어
                            <span style="display:inline-block;width:8px;height:8px;background:#f87171;border-radius:50%;animation:pulse 2s infinite"></span>
                        </h4>
                        <p style="color:#bfdbfe;font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:2px;margin-top:4px">Real-time Trending Keywords</p>
                    </div>
                </div>
                <div>{keyword_rows}</div>
            </div>
        </div>
        """)

        # TOP 20 전체보기
        if rising:
            with st.expander("인기 검색어 TOP 20 전체보기"):
                st.html(f"""
                <div style="
                    padding:24px;
                    background:linear-gradient(135deg,#4338ca,#1e40af,#312e81);
                    border-radius:24px;color:#fff;
                ">
                    <div style="display:flex;align-items:center;gap:12px;margin-bottom:20px">
                        <div style="width:36px;height:36px;background:#ffffff15;border-radius:12px;display:flex;align-items:center;justify-content:center;backdrop-filter:blur(8px)">🔥</div>
                        <div>
                            <div style="font-size:20px;font-weight:900">인기 검색어 TOP 20</div>
                            <div style="color:#93c5fd70;font-size:12px;font-weight:500">최근 1시간 동안의 데이터를 분석한 실시간 급상승 키워드</div>
                        </div>
                    </div>
                    {all_keyword_rows}
                </div>
                """)

    with col_right:
        st.html("""
        <div style="padding:32px;background:#18181b;border:1px solid #27272a;border-radius:40px;min-height:400px;display:flex;flex-direction:column;justify-content:space-between">
            <div>
                <h4 style="font-size:18px;font-weight:700;letter-spacing:-0.5px;color:#fafafa;margin-bottom:20px">빠른 도구</h4>
                <div style="display:flex;flex-direction:column;gap:10px">
                    <div style="padding:16px 20px;background:#27272a;border-radius:16px;display:flex;align-items:center;gap:12px;color:#a1a1aa;font-weight:600;cursor:pointer">
                        <span>⚙️</span> <span>인덱스 동기화</span>
                    </div>
                    <div style="padding:16px 20px;background:#27272a;border-radius:16px;display:flex;align-items:center;gap:12px;color:#a1a1aa;font-weight:600;cursor:pointer">
                        <span>📝</span> <span>랭킹 가중치 설정</span>
                    </div>
                    <div style="padding:16px 20px;background:#27272a;border-radius:16px;display:flex;align-items:center;gap:12px;color:#a1a1aa;font-weight:600;cursor:pointer">
                        <span>📊</span> <span>상세 리포트 생성</span>
                    </div>
                    <div style="padding:16px 20px;background:#27272a;border-radius:16px;display:flex;align-items:center;gap:12px;color:#a1a1aa;font-weight:600;cursor:pointer">
                        <span>🔔</span> <span>시스템 알림 설정</span>
                    </div>
                </div>
            </div>
            <div style="margin-top:40px;padding:20px;background:#09090b;border-radius:20px;border:1px solid #1f1f23">
                <p style="font-size:11px;color:#71717a;line-height:1.8;margin:0">
                    * 모든 지표는 5분마다 자동 갱신됩니다.<br>
                    * 상단 탭을 통해 검색/대시보드로 이동할 수 있습니다.
                </p>
            </div>
        </div>
        """)
