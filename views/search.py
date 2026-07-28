"""검색 패널 뷰 - SearchPanel + FilterSidebar + ProductGrid 포팅"""
import json
import streamlit as st
from core.models import (
    ProductSearchRequest, ProductItem, SalesSummary,
    ExplainDTO, ExtractedEntities,
)
from core.es_client import search_elasticsearch, analyze_elasticsearch
from core.query_builder import ElasticSearchQueryBuilder, check_guard_clause
from core.keyword_extractor import KeywordExtractor
from core.explain_parser import parse_explain
from utils.chart import create_score_distribution_chart


TARGET_INDEX = "hf_prd_search"


def _get_extractor() -> KeywordExtractor:
    if "extractor" not in st.session_state:
        st.session_state["extractor"] = KeywordExtractor()
    return st.session_state["extractor"]


def _get_product_img_url(img: str | None) -> str | None:
    if not img:
        return None
    result = img.replace("cdn/product", "rimg/320/cdn/product")
    if not result.startswith("http"):
        result = "https://cdn2.halfclub.com" + ("" if result.startswith("/") else "/") + result
    if result.lower().endswith(".jpg"):
        result += "?format=webp"
    return result


def _parse_hit(hit: dict) -> ProductItem:
    source = hit.get("_source", {})
    score = hit.get("_score", 0.0) or 0.0
    explain = parse_explain(hit.get("_explanation"))

    prd_no = source.get("prdNo", "")
    if isinstance(prd_no, (int, float)):
        prd_no = str(int(prd_no))

    item = ProductItem(
        prd_no=prd_no,
        prd_nm=source.get("prdNm", ""),
        brand_nm=source.get("brandNm"),
        dc_prc_pc=source.get("dcPrcPc"),
        dc_prc_app=source.get("dcPrcApp"),
        tot_rate_pc=source.get("totRatePc"),
        review_star=source.get("reviewStar"),
        review_qty=source.get("reviewQty"),
        prd_img=source.get("prdImg"),
        score=score,
        explain_details=explain,
        icn_nms=source.get("icnNms"),
        dp_ctgr=source.get("dpCtgr"),
    )

    ss = source.get("sales_summary") or source.get("salesSummary")
    if ss and isinstance(ss, dict):
        item.sales_summary = SalesSummary(
            last_1_day_sales=ss.get("last_1_day_sales") or ss.get("last1DaySales"),
            last_1_day_qty=ss.get("last_1_day_qty") or ss.get("last1DayQty"),
            last_3_days_sales=ss.get("last_3_days_sales") or ss.get("last3DaysSales"),
            last_3_days_qty=ss.get("last_3_days_qty") or ss.get("last3DaysQty"),
            last_7_days_sales=ss.get("last_7_days_sales") or ss.get("last7DaysSales"),
            last_7_days_qty=ss.get("last_7_days_qty") or ss.get("last7DaysQty"),
            last_14_days_sales=ss.get("last_14_days_sales") or ss.get("last14DaysSales"),
            last_14_days_qty=ss.get("last_14_days_qty") or ss.get("last14DaysQty"),
            last_30_days_sales=ss.get("last_30_days_sales") or ss.get("last30DaysSales"),
            last_30_days_qty=ss.get("last_30_days_qty") or ss.get("last30DaysQty"),
            last_90_days_sales=ss.get("last_90_days_sales") or ss.get("last90DaysSales"),
            last_90_days_qty=ss.get("last_90_days_qty") or ss.get("last90DaysQty"),
            popular_score=ss.get("popular_score") or ss.get("popularScore"),
        )
    return item


def _do_search(req: ProductSearchRequest, entities: ExtractedEntities):
    limit_str = req.limit or "0,20"
    parts = limit_str.split(",")
    from_val = int(parts[0]) if parts else 0
    size_val = int(parts[1]) if len(parts) > 1 else 20

    sort_seq = req.sort_seq or 0
    is_function_score = sort_seq == 12
    device = req.device or "pc"

    all_items = []
    total_count = 0

    if from_val == 0:
        # 1페이지: 고정 상품 + 일반 상품 이중 검색
        pinned_query = (
            ElasticSearchQueryBuilder()
            .with_extracted_entities(entities)
            .with_req_filters(req)
            .with_pagination(req.limit)
            .with_sort(sort_seq, device)
            .with_function_score(is_function_score)
            .with_aggregations(False).with_hits(True)
            .with_from(0).with_size(2)
            .with_brand_strict_filter(True)
            .with_keyword(req)
            ._with_string_term_filter("bizTypCd", "02")
            .build()
        )

        general_query = (
            ElasticSearchQueryBuilder()
            .with_extracted_entities(entities)
            .with_req_filters(req)
            .with_pagination(req.limit)
            .with_sort(sort_seq, device)
            .with_function_score(is_function_score)
            .with_aggregations(False).with_hits(True)
            .with_brand_strict_filter(False)
            .with_keyword(req)
            .build()
        )

        if is_function_score:
            pinned_b = ElasticSearchQueryBuilder().with_extracted_entities(entities).with_req_filters(req).with_pagination(req.limit).with_sort(sort_seq, device).with_function_score(True).with_aggregations(False).with_hits(True).with_from(0).with_size(2).with_brand_strict_filter(True).with_keyword(req)
            pinned_b._with_string_term_filter("bizTypCd", "02")
            pinned_b = pinned_b.with_popularity_score().with_season_score().with_internal_purchase_weight(req).with_k2_weight(req).with_offline_seller_penalty(req).with_custom_functions(req.custom_functions).build()
            pinned_query = pinned_b

            general_b = ElasticSearchQueryBuilder().with_extracted_entities(entities).with_req_filters(req).with_pagination(req.limit).with_sort(sort_seq, device).with_function_score(True).with_aggregations(False).with_hits(True).with_brand_strict_filter(False).with_keyword(req)
            general_query = general_b.with_popularity_score().with_season_score().with_internal_purchase_weight(req).with_k2_weight(req).with_offline_seller_penalty(req).with_custom_functions(req.custom_functions).build()

        pinned_res = search_elasticsearch(TARGET_INDEX, pinned_query)
        general_res = search_elasticsearch(TARGET_INDEX, general_query)

        pinned_hits = [_parse_hit(h) for h in pinned_res.get("hits", {}).get("hits", [])]
        general_hits = [_parse_hit(h) for h in general_res.get("hits", {}).get("hits", [])]
        total_count = general_res.get("hits", {}).get("total", {}).get("value", 0)

        seen = set()
        for item in pinned_hits + general_hits:
            if item.prd_no not in seen:
                seen.add(item.prd_no)
                all_items.append(item)
        all_items = all_items[:size_val]
    else:
        builder = (
            ElasticSearchQueryBuilder()
            .with_extracted_entities(entities)
            .with_req_filters(req)
            .with_pagination(req.limit)
            .with_sort(sort_seq, device)
            .with_function_score(is_function_score)
            .with_aggregations(False).with_hits(True)
            .with_brand_strict_filter(False)
            .with_keyword(req)
        )
        if is_function_score:
            builder = builder.with_popularity_score().with_season_score().with_internal_purchase_weight(req).with_k2_weight(req).with_offline_seller_penalty(req).with_custom_functions(req.custom_functions)
        query = builder.build()

        res = search_elasticsearch(TARGET_INDEX, query)
        all_items = [_parse_hit(h) for h in res.get("hits", {}).get("hits", [])]
        total_count = res.get("hits", {}).get("total", {}).get("value", 0)

    return all_items, total_count


def _do_aggs(req: ProductSearchRequest, entities: ExtractedEntities):
    sort_seq = req.sort_seq or 0
    device = req.device or "pc"

    builder = (
        ElasticSearchQueryBuilder()
        .with_extracted_entities(entities)
        .with_req_filters(req)
        .with_pagination(req.limit)
        .with_sort(sort_seq, device)
        .with_function_score(sort_seq == 12)
        .with_aggregations(True).with_hits(False)
        .with_brand_strict_filter(False)
        .with_keyword(req)
    )
    if sort_seq == 12:
        builder = builder.with_popularity_score().with_season_score()
    query = builder.build()
    res = search_elasticsearch(TARGET_INDEX, query)
    return res.get("aggregations")


def _render_filters(aggs: dict):
    """필터 사이드바 렌더링"""
    filters = {}

    # 결과 내 재검색
    filters["re_keyword"] = st.text_input("결과 내 재검색", key="re_keyword")

    # 카테고리
    if aggs and "categories" in aggs:
        cat_buckets = aggs["categories"].get("buckets", [])
        if cat_buckets:
            with st.expander("카테고리", expanded=False):
                cat_options = []
                for b in cat_buckets[:50]:
                    key = b.get("key", "")
                    # dpCtgr 포맷: code1@id1@name1^code2@id2@name2
                    parts = key.split("^")
                    name = parts[-1].split("@")[-1] if parts else key
                    cat_options.append(f"{name} ({b.get('doc_count', 0)})")
                selected = st.multiselect("카테고리 선택", cat_options, key="cat_select")
                if selected:
                    selected_indices = [cat_options.index(s) for s in selected]
                    filters["dp_ctgr"] = [cat_buckets[i]["key"] for i in selected_indices]

    # 브랜드
    if aggs and "brand" in aggs:
        brand_buckets = aggs["brand"].get("buckets", [])
        if brand_buckets:
            with st.expander("브랜드", expanded=False):
                brand_options = [f"{b['key']} ({b['doc_count']})" for b in brand_buckets[:50]]
                selected = st.multiselect("브랜드 선택", brand_options, key="brand_select")
                if selected:
                    indices = [brand_options.index(s) for s in selected]
                    filters["brand_nm"] = [brand_buckets[i]["key"] for i in indices]

    # 성별
    with st.expander("성별", expanded=False):
        gender_opts = st.multiselect("성별", ["남성(01)", "여성(02)", "남여공용(03)"], key="gender_select")
        if gender_opts:
            filters["gnd_cd"] = [g.split("(")[1].rstrip(")") for g in gender_opts]

    # 시즌
    season_map = {"01": "봄", "02": "여름", "03": "가을", "04": "겨울", "05": "사계절"}
    with st.expander("시즌", expanded=False):
        season_opts = st.multiselect("시즌", list(season_map.values()), key="season_select")
        if season_opts:
            rev = {v: k for k, v in season_map.items()}
            filters["sgn_cd"] = [rev[s] for s in season_opts]

    # 가격 범위
    with st.expander("가격", expanded=False):
        col1, col2 = st.columns(2)
        with col1:
            min_p = st.number_input("최소", min_value=0, value=0, step=10000, key="price_min")
        with col2:
            max_p = st.number_input("최대", min_value=0, value=0, step=10000, key="price_max")
        if min_p > 0:
            filters["str_prc"] = min_p
        if max_p > 0:
            filters["end_prc"] = max_p

    # 할인율
    with st.expander("할인율", expanded=False):
        col1, col2 = st.columns(2)
        with col1:
            d_min = st.number_input("최소%", min_value=0, max_value=100, value=0, key="disc_min")
        with col2:
            d_max = st.number_input("최대%", min_value=0, max_value=100, value=0, key="disc_max")
        if d_min > 0:
            filters["dsc_rt"] = d_min
        if d_max > 0:
            filters["dsc_rtl"] = d_max

    # 혜택
    with st.expander("혜택", expanded=False):
        if st.checkbox("쿠폰", key="cpn_yn"):
            filters["cpn_yn"] = "Y"
        if st.checkbox("무료배송", key="dlv_free"):
            filters["dlv_free_yn"] = "Y"
        if st.checkbox("사은품", key="gift_yn"):
            filters["gift_yn"] = "Y"
        if st.checkbox("무이자", key="inter_free"):
            filters["inter_free_yn"] = "Y"

    return filters


def render():
    st.markdown("## 상품 검색")
    extractor = _get_extractor()

    # 키워드 입력
    col_kw, col_device, col_sort, col_page_size = st.columns([4, 1, 1, 1])
    with col_kw:
        keyword = st.text_input("키워드", key="search_keyword", placeholder="검색어를 입력하세요")
    with col_device:
        device = st.selectbox("기기", ["pc", "app"], key="device_select")
    with col_sort:
        sort_map = {"관련도": 0, "신상품": 2, "가격낮은순": 3, "가격높은순": 4, "할인율": 5, "리뷰": 6, "인기점수": 12}
        sort_label = st.selectbox("정렬", list(sort_map.keys()), key="sort_select")
    with col_page_size:
        page_size = st.selectbox("페이지크기", [20, 40, 60, 100, 200], key="page_size_select", index=0)

    # 가중치 컨트롤
    with st.expander("가중치 설정", expanded=False):
        col_w1, col_w2, col_w3, col_w4, col_w5 = st.columns(5)
        with col_w1:
            op_brand = st.selectbox("Brand 연산", ["and", "or"], key="op_brand")
            w_brand = st.number_input("Brand 가중치", value=1.0, step=0.1, key="w_brand")
        with col_w2:
            op_prd = st.selectbox("Prd 연산", ["and", "or"], key="op_prd")
            w_prd = st.number_input("Prd 가중치", value=0.3, step=0.1, key="w_prd")
        with col_w3:
            op_dp1 = st.selectbox("DP1 연산", ["or", "and"], key="op_dp1")
            w_dp1 = st.number_input("DP1 가중치", value=0.06, step=0.01, key="w_dp1")
        with col_w4:
            op_dp2 = st.selectbox("DP2 연산", ["or", "and"], key="op_dp2")
            w_dp2 = st.number_input("DP2 가중치", value=0.1, step=0.01, key="w_dp2")
        with col_w5:
            op_dp3 = st.selectbox("DP3 연산", ["or", "and"], key="op_dp3")
            w_dp3 = st.number_input("DP3 가중치", value=0.15, step=0.01, key="w_dp3")

        col_opt1, col_opt2, col_opt3 = st.columns(3)
        with col_opt1:
            internal_yn = st.checkbox("사입 가중치", value=True, key="internal_yn")
        with col_opt2:
            offline_yn = st.checkbox("오프라인 셀러 감산", value=True, key="offline_yn")
        with col_opt3:
            brand_extract = st.checkbox("브랜드 분석", value=True, key="brand_extract")

    # 커스텀 JSON
    custom_json = ""
    with st.expander("Custom Function Score JSON", expanded=False):
        custom_json = st.text_area("JSON 배열", key="custom_json", height=150, placeholder='[{"filter": {...}, "weight": 1.0}]')

    # 형태소 분석
    with st.expander("형태소 분석", expanded=False):
        analysis_text = st.text_input("분석할 텍스트", key="analysis_text")
        if st.button("분석 실행", key="analyze_btn") and analysis_text:
            try:
                tokens = analyze_elasticsearch(TARGET_INDEX, "nori", analysis_text)
                if tokens:
                    st.dataframe(
                        [{"토큰": t["token"], "타입": t["type"], "위치": t["position"],
                          "시작": t["start_offset"], "종료": t["end_offset"]} for t in tokens],
                        width='stretch', hide_index=True,
                    )
                else:
                    st.info("토큰이 없습니다.")
            except Exception as e:
                st.error(f"분석 오류: {e}")

    # 메인 레이아웃: 필터 + 결과
    col_filter, col_result = st.columns([1, 3])

    with col_filter:
        st.markdown("### 필터")
        aggs_data = st.session_state.get("search_aggs")
        filters = _render_filters(aggs_data)

    with col_result:
        # 검색 버튼
        if st.button("검색", type="primary", width='stretch', key="search_btn"):
            if not keyword:
                st.warning("키워드를 입력하세요.")
            else:
                with st.spinner("검색 중..."):
                    entities = extractor.extract(keyword)

                    req = ProductSearchRequest(
                        device=device,
                        keyword=keyword,
                        re_keyword=filters.get("re_keyword"),
                        sort_seq=sort_map[sort_label],
                        limit=f"0,{page_size}",
                        weight_brand=w_brand,
                        weight_prd=w_prd,
                        weight_dp1=w_dp1,
                        weight_dp2=w_dp2,
                        weight_dp3=w_dp3,
                        op_brand=op_brand,
                        op_prd=op_prd,
                        op_dp1=op_dp1,
                        op_dp2=op_dp2,
                        op_dp3=op_dp3,
                        custom_functions=custom_json if custom_json else None,
                        internal_weight_yn="Y" if internal_yn else "N",
                        offline_seller_deduction_yn="Y" if offline_yn else "N",
                        brand_extract_yn="Y" if brand_extract else "N",
                        # 필터 적용
                        dp_ctgr=filters.get("dp_ctgr"),
                        brand_nm=filters.get("brand_nm"),
                        gnd_cd=filters.get("gnd_cd"),
                        sgn_cd=filters.get("sgn_cd"),
                        str_prc=filters.get("str_prc"),
                        end_prc=filters.get("end_prc"),
                        dsc_rt=filters.get("dsc_rt"),
                        dsc_rtl=filters.get("dsc_rtl"),
                        cpn_yn=filters.get("cpn_yn"),
                        dlv_free_yn=filters.get("dlv_free_yn"),
                        gift_yn=filters.get("gift_yn"),
                        inter_free_yn=filters.get("inter_free_yn"),
                    )

                    if not check_guard_clause(req):
                        st.error("가드 절 실패: 키워드 또는 특정 필터가 필요합니다.")
                    else:
                        try:
                            items, total = _do_search(req, entities)
                            aggs_data = _do_aggs(req, entities)
                            st.session_state["search_aggs"] = aggs_data
                            st.session_state["search_results"] = items
                            st.session_state["search_total"] = total
                            st.session_state["search_req"] = req
                            st.session_state["search_entities"] = entities
                        except Exception as e:
                            st.error(f"검색 오류: {e}")

        # 결과 표시
        results = st.session_state.get("search_results", [])
        total = st.session_state.get("search_total", 0)

        if results:
            st.markdown(f"**총 {total:,}건**")

            # 스코어 차트
            score_chart = create_score_distribution_chart(results)
            if score_chart:
                st.plotly_chart(score_chart, width='stretch')

            # 상품 그리드
            for i, item in enumerate(results):
                with st.container():
                    col_img, col_info = st.columns([1, 3])

                    with col_img:
                        img_url = _get_product_img_url(item.prd_img)
                        if img_url:
                            st.image(img_url, width='stretch')

                    with col_info:
                        # 브랜드 + 상품명
                        brand_str = f"[{item.brand_nm}] " if item.brand_nm else ""
                        st.markdown(f"**{brand_str}{item.prd_nm}**")

                        # 가격 + 할인율
                        price_str = f"{item.dc_prc_pc:,}원" if item.dc_prc_pc else ""
                        disc_str = f" ({item.tot_rate_pc}% 할인)" if item.tot_rate_pc else ""
                        st.markdown(f"{price_str}{disc_str}")

                        # 리뷰 + 아이콘
                        review_str = f"⭐ {item.review_star}" if item.review_star else ""
                        icons_str = " | ".join(item.icn_nms) if item.icn_nms else ""
                        if review_str or icons_str:
                            st.markdown(f"{review_str} {icons_str}")

                        # 스코어
                        st.markdown(f"Score: **{item.score:.2f}** | 상품번호: {item.prd_no}")

                        # 카테고리
                        if item.dp_ctgr:
                            st.markdown(f"카테고리: {' > '.join(str(c) for c in item.dp_ctgr[:3])}")

                        # Explain 상세
                        if item.explain_details:
                            exp = item.explain_details
                            with st.expander(f"스코어 상세 (Score: {item.score:.2f})", expanded=False):
                                st.markdown(f"- **Base Match**: {exp.base_match_score:.2f} — {exp.base_match_desc}")
                                if exp.boost_score > 0:
                                    st.markdown(f"- **Boost**: {exp.boost_score:.2f} — {exp.boost_desc}")
                                if exp.function_score > 0:
                                    st.markdown(f"- **Function**: {exp.function_score:.2f} — {exp.function_score_desc}")
                                for fd in exp.function_details:
                                    st.markdown(f"  - {fd.description}: {fd.value:.4f}")

                        # 판매 통계
                        if item.sales_summary:
                            ss = item.sales_summary
                            with st.expander("판매 통계", expanded=False):
                                cols = st.columns(4)
                                sales_data = [
                                    ("1일", ss.last_1_day_sales, ss.last_1_day_qty),
                                    ("3일", ss.last_3_days_sales, ss.last_3_days_qty),
                                    ("7일", ss.last_7_days_sales, ss.last_7_days_qty),
                                    ("30일", ss.last_30_days_sales, ss.last_30_days_qty),
                                ]
                                for j, (label, sales, qty) in enumerate(sales_data):
                                    with cols[j]:
                                        st.metric(label, f"{sales or 0:,.0f}", f"{qty or 0:.0f}개")

                    st.divider()
