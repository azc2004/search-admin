"""분석 대시보드 뷰 - DashboardView.svelte 포팅"""
import datetime
from datetime import timedelta

import streamlit as st
from core.es_client import search_elasticsearch
from core.models import (
    TrafficBucket, KeywordRankItem, DeviceStatItem, BrowserStatItem,
)
from utils.chart import (
    create_traffic_line_chart, create_sunburst_chart,
    create_keyword_bar_chart, create_donut_chart,
)

# KST 고정 오프셋 (pytz.FixedOffset(540) 대체 — 표준 라이브러리만 사용)
KST = datetime.timezone(datetime.timedelta(hours=9))


def _parse_traffic(req_start: str, req_end: str, search_keyword: str | None = None):
    start = datetime.datetime.strptime(req_start, "%Y-%m-%d")
    end = datetime.datetime.strptime(req_end, "%Y-%m-%d")
    start_dt = start.replace(hour=0, minute=0, second=0)
    end_dt = end.replace(hour=23, minute=59, second=59)

    duration = (end_dt - start_dt).total_seconds() / 3600
    interval = "hour" if duration <= 72 else "day"

    es_fmt = "yyyy-MM-dd HH:mm" if interval == "hour" else "yyyy-MM-dd"
    chrono_fmt = "%Y-%m-%d %H:%M" if interval == "hour" else "%Y-%m-%d"

    start_aware = start_dt.replace(tzinfo=KST)
    end_aware = end_dt.replace(tzinfo=KST)

    min_bound = start_dt.strftime(chrono_fmt)
    max_bound = end_dt.strftime(chrono_fmt)

    filters = [
        {"range": {"@timestamp": {"gte": start_aware.isoformat(), "lte": end_aware.isoformat(), "time_zone": "+09:00"}}},
        {"term": {"is_re_search": False}},
        {"term": {"is_keyword": True}},
    ]
    must = []
    if search_keyword and search_keyword.strip():
        must.append({"match": {"search_keyword": search_keyword}})

    bool_q = {"filter": filters}
    if must:
        bool_q["must"] = must

    query = {
        "size": 0,
        "query": {"bool": bool_q},
        "aggs": {
            "traffic_over_time": {
                "date_histogram": {
                    "field": "@timestamp",
                    "calendar_interval": interval,
                    "time_zone": "+09:00",
                    "format": es_fmt,
                    "min_doc_count": 0,
                    "extended_bounds": {"min": min_bound, "max": max_bound},
                }
            }
        },
        "track_total_hits": True,
    }

    res = search_elasticsearch("hf_search_keywords", query)
    buckets = []
    for b in res.get("aggregations", {}).get("traffic_over_time", {}).get("buckets", []):
        buckets.append(TrafficBucket(
            key_as_string=b.get("key_as_string", ""),
            doc_count=b.get("doc_count", 0),
        ))
    return buckets, interval


def _parse_top_keywords(req_start: str, req_end: str, search_keyword: str | None = None):
    start = datetime.datetime.strptime(req_start, "%Y-%m-%d")
    end = datetime.datetime.strptime(req_end, "%Y-%m-%d")
    start_dt = start.replace(hour=0, minute=0, second=0)
    end_dt = end.replace(hour=23, minute=59, second=59)

    start_aware = start_dt.replace(tzinfo=KST)
    end_aware = end_dt.replace(tzinfo=KST)

    filters = [
        {"range": {"@timestamp": {"gte": start_aware.isoformat(), "lte": end_aware.isoformat(), "time_zone": "+09:00"}}},
        {"term": {"is_re_search": False}},
        {"term": {"is_keyword": True}},
    ]
    must = []
    if search_keyword and search_keyword.strip():
        must.append({"match": {"search_keyword": search_keyword}})

    bool_q = {"filter": filters}
    if must:
        bool_q["must"] = must

    query = {
        "size": 0,
        "query": {"bool": bool_q},
        "aggs": {
            "top_50_keywords": {"terms": {"field": "keyword.keyword", "size": 50}},
            "failed_searches": {
                "filter": {"term": {"result_item_count": 0}},
                "aggs": {"top_50_failed_keywords": {"terms": {"field": "keyword.keyword", "size": 50}}},
            },
        },
    }

    res = search_elasticsearch("hf_search_keywords", query)
    aggs = res.get("aggregations", {})

    top_kw = []
    for b in aggs.get("top_50_keywords", {}).get("buckets", []):
        top_kw.append(KeywordRankItem(word=b["key"], count=b["doc_count"]))

    failed_kw = []
    for b in aggs.get("failed_searches", {}).get("top_50_failed_keywords", {}).get("buckets", []):
        failed_kw.append(KeywordRankItem(word=b["key"], count=b["doc_count"]))

    return top_kw, failed_kw


def _parse_device_stats(req_start: str, req_end: str, search_keyword: str | None = None):
    start = datetime.datetime.strptime(req_start, "%Y-%m-%d")
    end = datetime.datetime.strptime(req_end, "%Y-%m-%d")
    start_dt = start.replace(hour=0, minute=0, second=0)
    end_dt = end.replace(hour=23, minute=59, second=59)

    start_aware = start_dt.replace(tzinfo=KST)
    end_aware = end_dt.replace(tzinfo=KST)

    filters = [
        {"range": {"@timestamp": {"gte": start_aware.isoformat(), "lte": end_aware.isoformat(), "time_zone": "+09:00"}}},
        {"term": {"is_re_search": False}},
        {"term": {"is_keyword": True}},
    ]
    must = []
    if search_keyword and search_keyword.strip():
        must.append({"match": {"search_keyword": search_keyword}})
    bool_q = {"filter": filters}
    if must:
        bool_q["must"] = must

    query = {
        "size": 0,
        "query": {"bool": bool_q},
        "aggs": {
            "device_hierarchy": {
                "terms": {"field": "device_type", "size": 3, "order": {"unique_sessions": "desc"}},
                "aggs": {
                    "unique_sessions": {"cardinality": {"field": "session_info"}},
                    "browser_breakdown": {
                        "terms": {"field": "agent.name", "size": 5, "order": {"unique_sessions": "desc"}},
                        "aggs": {"unique_sessions": {"cardinality": {"field": "session_info"}}},
                    },
                },
            }
        },
    }

    res = search_elasticsearch("hf_search_keywords", query)
    devices = []
    device_labels = {"001": "PC", "002": "Mobile", "003": "App"}
    for b in res.get("aggregations", {}).get("device_hierarchy", {}).get("buckets", []):
        code = b.get("key", "unknown")
        browsers = [
            BrowserStatItem(label=bb["key"], value=bb.get("unique_sessions", {}).get("value", 0))
            for bb in b.get("browser_breakdown", {}).get("buckets", [])
        ]
        devices.append(DeviceStatItem(
            label=device_labels.get(code, code),
            value=b.get("unique_sessions", {}).get("value", 0),
            children=browsers,
        ))
    return devices


def _parse_member_stats(req_start: str, req_end: str, search_keyword: str | None = None):
    start = datetime.datetime.strptime(req_start, "%Y-%m-%d")
    end = datetime.datetime.strptime(req_end, "%Y-%m-%d")
    start_dt = start.replace(hour=0, minute=0, second=0)
    end_dt = end.replace(hour=23, minute=59, second=59)

    start_aware = start_dt.replace(tzinfo=KST)
    end_aware = end_dt.replace(tzinfo=KST)

    filters = [
        {"range": {"@timestamp": {"gte": start_aware.isoformat(), "lte": end_aware.isoformat(), "time_zone": "+09:00"}}},
        {"term": {"is_re_search": False}},
        {"term": {"is_keyword": True}},
    ]
    must = []
    if search_keyword and search_keyword.strip():
        must.append({"match": {"search_keyword": search_keyword}})
    bool_q = {"filter": filters}
    if must:
        bool_q["must"] = must

    query = {
        "size": 0,
        "query": {"bool": bool_q},
        "aggs": {
            "membership_hierarchy": {
                "filters": {
                    "other_bucket_key": "Guest",
                    "filters": {"Member": {"exists": {"field": "member_no"}}},
                },
                "aggs": {
                    "unique_sessions": {"cardinality": {"field": "session_info"}},
                    "device_breakdown": {
                        "terms": {"field": "device_type", "size": 3, "order": {"unique_sessions": "desc"}},
                        "aggs": {"unique_sessions": {"cardinality": {"field": "session_info"}}},
                    },
                },
            }
        },
    }

    res = search_elasticsearch("hf_search_keywords", query)
    members = []
    device_labels = {"001": "PC", "002": "Mobile", "003": "App"}
    buckets_obj = res.get("aggregations", {}).get("membership_hierarchy", {}).get("buckets", {})
    if isinstance(buckets_obj, dict):
        for key, bucket in buckets_obj.items():
            device_bd = []
            for db in bucket.get("device_breakdown", {}).get("buckets", []):
                d_code = db.get("key", "unknown")
                device_bd.append(BrowserStatItem(
                    label=device_labels.get(d_code, d_code),
                    value=db.get("unique_sessions", {}).get("value", 0),
                ))
            members.append(DeviceStatItem(
                label=key,
                value=bucket.get("unique_sessions", {}).get("value", 0),
                children=device_bd,
            ))
    return members


def _parse_gender_age_stats(req_start: str, req_end: str, search_keyword: str | None = None):
    start = datetime.datetime.strptime(req_start, "%Y-%m-%d")
    end = datetime.datetime.strptime(req_end, "%Y-%m-%d")
    start_dt = start.replace(hour=0, minute=0, second=0)
    end_dt = end.replace(hour=23, minute=59, second=59)

    start_aware = start_dt.replace(tzinfo=KST)
    end_aware = end_dt.replace(tzinfo=KST)

    filters = [
        {"range": {"@timestamp": {"gte": start_aware.isoformat(), "lte": end_aware.isoformat(), "time_zone": "+09:00"}}},
        {"exists": {"field": "member_no"}},
        {"term": {"is_re_search": False}},
        {"term": {"is_keyword": True}},
    ]
    must = []
    if search_keyword and search_keyword.strip():
        must.append({"match": {"search_keyword": search_keyword}})
    bool_q = {"filter": filters}
    if must:
        bool_q["must"] = must

    query = {
        "size": 0,
        "query": {"bool": bool_q},
        "aggs": {
            "gender_hierarchy": {
                "terms": {"field": "member_gender", "size": 5, "order": {"unique_sessions": "desc"}},
                "aggs": {
                    "unique_sessions": {"cardinality": {"field": "session_info"}},
                    "age_breakdown": {
                        "histogram": {"field": "member_age", "interval": 10, "min_doc_count": 1, "order": {"_key": "asc"}},
                        "aggs": {"unique_sessions": {"cardinality": {"field": "session_info"}}},
                    },
                },
            }
        },
    }

    res = search_elasticsearch("hf_search_keywords", query)
    genders = []
    gender_map = {"M": "Male", "1": "Male", "남": "Male", "남성": "Male", "F": "Female", "2": "Female", "여": "Female", "여성": "Female", "W": "Female"}
    for b in res.get("aggregations", {}).get("gender_hierarchy", {}).get("buckets", []):
        g_key = b.get("key", "Unknown")
        if isinstance(g_key, (int, float)):
            g_key = str(int(g_key))
        g_label = gender_map.get(g_key, g_key)

        ages = []
        for ab in b.get("age_breakdown", {}).get("buckets", []):
            age_key = ab.get("key", 0)
            if age_key < 10:
                age_label = "10대 미만"
            elif age_key >= 60:
                age_label = "60대 이상"
            else:
                age_label = f"{int(age_key)}대"
            ages.append(BrowserStatItem(
                label=age_label,
                value=ab.get("unique_sessions", {}).get("value", 0),
            ))
        genders.append(DeviceStatItem(
            label=g_label,
            value=b.get("unique_sessions", {}).get("value", 0),
            children=ages,
        ))
    return genders


def render():
    st.markdown("## 검색 트래픽 & 유저 인사이트")

    # 날짜 범위
    today = datetime.date.today()
    default_start = today - timedelta(days=7)

    col_date1, col_date2, col_kw = st.columns([1, 1, 2])
    with col_date1:
        start_date = st.date_input("시작일", value=default_start, key="analytics_start")
    with col_date2:
        end_date = st.date_input("종료일", value=today, key="analytics_end")
    with col_kw:
        kw_filter = st.text_input("키워드 필터", key="analytics_keyword", placeholder="선택적 키워드 필터")

    start_str = start_date.strftime("%Y-%m-%d") if start_date else default_start.strftime("%Y-%m-%d")
    end_str = end_date.strftime("%Y-%m-%d") if end_date else today.strftime("%Y-%m-%d")
    kw_val = kw_filter if kw_filter and kw_filter.strip() else None

    if st.button("데이터 조회", type="primary", key="analytics_load"):
        with st.spinner("데이터를 불러오는 중..."):
            try:
                traffic_buckets, interval = _parse_traffic(start_str, end_str, kw_val)
                st.session_state["analytics_traffic"] = (traffic_buckets, interval)
            except Exception as e:
                st.error(f"트래픽 조회 오류: {e}")
            try:
                top_kw, failed_kw = _parse_top_keywords(start_str, end_str, kw_val)
                st.session_state["analytics_top_kw"] = top_kw
                st.session_state["analytics_failed_kw"] = failed_kw
            except Exception as e:
                st.error(f"키워드 조회 오류: {e}")
            try:
                devices = _parse_device_stats(start_str, end_str, kw_val)
                st.session_state["analytics_devices"] = devices
            except Exception as e:
                st.error(f"기기 조회 오류: {e}")
            try:
                members = _parse_member_stats(start_str, end_str, kw_val)
                st.session_state["analytics_members"] = members
            except Exception as e:
                st.error(f"회원 조회 오류: {e}")
            try:
                genders = _parse_gender_age_stats(start_str, end_str, kw_val)
                st.session_state["analytics_genders"] = genders
            except Exception as e:
                st.error(f"인구통계 조회 오류: {e}")

    # 트래픽 차트
    traffic_data = st.session_state.get("analytics_traffic")
    if traffic_data:
        buckets, interval = traffic_data
        fig = create_traffic_line_chart(buckets, interval)
        st.plotly_chart(fig, width='stretch')

    # 키워드 랭킹
    top_kw = st.session_state.get("analytics_top_kw")
    failed_kw = st.session_state.get("analytics_failed_kw")
    if top_kw or failed_kw:
        col_top, col_fail = st.columns(2)
        with col_top:
            if top_kw:
                st.markdown("### TOP 키워드")
                fig = create_keyword_bar_chart(top_kw[:20], "TOP 검색어", "#6366f1")
                if fig:
                    st.plotly_chart(fig, width='stretch')
        with col_fail:
            if failed_kw:
                st.markdown("### 검색 실패 키워드")
                fig = create_keyword_bar_chart(failed_kw[:20], "실패 검색어", "#ef4444")
                if fig:
                    st.plotly_chart(fig, width='stretch')

    # 인구통계 그리드
    devices = st.session_state.get("analytics_devices")
    members = st.session_state.get("analytics_members")
    genders = st.session_state.get("analytics_genders")

    has_demo = devices or members or genders
    if has_demo:
        st.markdown("### 유저 인사이트")
        col1, col2, col3 = st.columns(3)

        with col1:
            if devices:
                st.markdown("#### 기기/브라우저")
                fig = create_sunburst_chart(devices, "기기별 분포")
                st.plotly_chart(fig, width='stretch')

        with col2:
            if members:
                st.markdown("#### 회원/비회원")
                fig = create_sunburst_chart(members, "회원 분포")
                st.plotly_chart(fig, width='stretch')

        with col3:
            if genders:
                st.markdown("#### 성별/연령대")
                fig = create_sunburst_chart(genders, "성별/연령 분포")
                st.plotly_chart(fig, width='stretch')
