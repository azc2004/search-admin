"""Search Admin Streamlit - 메인 진입점 (다크 UI 매칭)"""
import streamlit as st

st.set_page_config(
    page_title="Search Admin",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# 다크 테마 강제 적용 및 커스텀 스타일
st.markdown("""
<style>
    /* 반응형: 컨테이너 좌우 패딩을 화면 폭에 맞춰 축소, 가로 스크롤 방지 */
    .stApp { overflow-x: hidden; }
    .block-container {
        padding-left: clamp(16px, 4vw, 70px) !important;
        padding-right: clamp(16px, 4vw, 70px) !important;
        padding-top: 8.75rem !important;
    }
    .stat-grid {
        display: grid; grid-template-columns: repeat(4, 1fr); gap: 20px; margin-bottom: 40px;
    }
    @media (max-width: 900px) {
        .stat-grid { grid-template-columns: repeat(2, 1fr); }
    }
    @media (max-width: 480px) {
        .stat-grid { grid-template-columns: 1fr; }
    }
    /* Streamlit 기본 요소 다크 오버라이드 */
    .stApp { background-color: #09090b !important; }
    .stMarkdown { color: #fafafa; }
    .stTabs [data-baseline-elem] {
        background: transparent !important;
        color: #71717a !important;
        font-weight: 700 !important;
        font-size: 14px !important;
    }
    .stTabs [aria-selected="true"] [data-baseline-elem] {
        color: #fafafa !important;
    }
    .stTabs [role="tab"] {
        padding: 8px 20px !important;
        border-radius: 24px !important;
    }
    .stTabs [aria-selected="true"] {
        background: #18181b !important;
        border-radius: 24px !important;
    }
    /* 버튼 스타일 */
    .stButton > button {
        background: #6366f1 !important;
        color: white !important;
        border: none !important;
        border-radius: 12px !important;
        font-weight: 700 !important;
        transition: all 0.2s !important;
    }
    .stButton > button:hover {
        background: #4f46e5 !important;
        box-shadow: 0 0 20px #6366f140 !important;
    }
    /* Input 스타일 */
    .stTextInput > div > div > input {
        background: #18181b !important;
        border: 1px solid #27272a !important;
        border-radius: 12px !important;
        color: #fafafa !important;
    }
    .stTextInput > div > div > input:focus {
        border-color: #6366f1 !important;
        box-shadow: 0 0 0 2px #6366f130 !important;
    }
    /* Select box */
    .stSelectbox > div > div {
        background: #18181b !important;
        border: 1px solid #27272a !important;
        border-radius: 12px !important;
    }
    /* Expander */
    .streamlit-expanderHeader {
        background: #18181b !important;
        border: 1px solid #27272a !important;
        border-radius: 16px !important;
        color: #fafafa !important;
    }
    /* Number input */
    .stNumberInput > div > div > input {
        background: #18181b !important;
        border: 1px solid #27272a !important;
        border-radius: 12px !important;
        color: #fafafa !important;
    }
    /* Checkbox */
    .stCheckbox > label {
        color: #fafafa !important;
    }
    /* Multi-select */
    .stMultiSelect > div {
        background: #18181b !important;
        border: 1px solid #27272a !important;
        border-radius: 12px !important;
    }
    /* Divider */
    .stDivider {
        border-color: #27272a !important;
    }
    /* Date input */
    .stDateInput > div > div > input {
        background: #18181b !important;
        border: 1px solid #27272a !important;
        border-radius: 12px !important;
        color: #fafafa !important;
    }
    /* Spinner */
    .stSpinner > div {
        border-color: #6366f1 transparent transparent transparent !important;
    }
</style>
""", unsafe_allow_html=True)

# 커스텀 헤더 (원본 UI와 동일한 네비게이션 바)
# position:fixed로 뷰포트 전체 폭을 차지시켜, 컨테이너 패딩 값에 의존하는
# 네거티브 마진 방식(모바일에서 좌우 스크롤 유발)을 피한다.
# top은 Streamlit 기본 툴바(stHeader, 높이 3.75rem) 바로 아래로 배치해 겹치지 않게 한다.
st.markdown("""
<div style="
    position:fixed;top:3.75rem;left:0;right:0;z-index:100;
    background:#09090bbb;backdrop-filter:blur(20px);
    border-bottom:1px solid #27272a60;
    padding:16px clamp(16px, 4vw, 70px);
">
    <div style="display:flex;align-items:center;gap:32px;max-width:1200px;margin:0 auto">
        <div style="display:flex;align-items:center;gap:10px">
            <div style="width:32px;height:32px;background:#fafafa;border-radius:8px;display:flex;align-items:center;justify-content:center">
                <span style="color:#09090b;font-weight:900;font-size:14px">S</span>
            </div>
            <span style="font-weight:900;font-size:18px;letter-spacing:-2px;font-style:italic;text-transform:uppercase;color:#fafafa">
                Search <span style="color:#71717a;font-weight:500">Admin</span>
            </span>
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

tab_home, tab_search, tab_analytics = st.tabs(["🏠 Home", "🔍 Search", "📊 Dashboard"])

with tab_home:
    from views.home import render as render_home
    render_home()

with tab_search:
    from views.search import render as render_search
    render_search()

with tab_analytics:
    from views.analytics import render as render_analytics
    render_analytics()

# Footer
st.markdown("""
<div style="
    max-width:1200px;margin:60px auto 0;padding:32px 0;
    border-top:1px solid #1f1f23;
    display:flex;justify-content:space-between;align-items:center;
    opacity:0.3;font-size:11px;font-weight:700;color:#71717a;text-transform:uppercase;letter-spacing:2px
">
    <span style="font-weight:900;font-style:italic">Search Admin</span>
    <span style="font-weight:500">© 2026 Beta Version</span>
</div>
""", unsafe_allow_html=True)
