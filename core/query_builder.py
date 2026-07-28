"""ES 쿼리 빌더 - query_builder.rs 포팅"""
import datetime
from core.models import ProductSearchRequest, ExtractedEntities


def check_guard_clause(req: ProductSearchRequest) -> bool:
    if req.keyword and req.keyword.strip():
        return True
    for field in [
        req.brand_cd, req.brand_no, req.prd_no,
        req.prd_group_cd, req.prd_group_no,
        req.sel_acnt_cd, req.sel_acnt_no, req.dlv_tmplt_seq,
    ]:
        if field:
            return True
    return False


def _capitalize(s: str) -> str:
    return s[0].upper() + s[1:] if s else ""


class ElasticSearchQueryBuilder:
    def __init__(self):
        self.must_clauses = []
        self.filter_clauses = [{"term": {"deleteYn": "N"}}]
        self.functions = []
        self.sort_obj = None
        self.from_val = 0
        self.size_val = 20
        self.is_function_score = False
        self.keyword_fields = [
            "prdNm", "brandNm", "dpCtgrNm1", "dpCtgrNm2", "dpCtgrNm3", "prdKeyword",
        ]
        self.include_aggs = True
        self.include_hits = True
        self.extracted_brands = []
        self.extracted_categories = []
        self.brand_strict_filter = True

    def with_extracted_entities(self, entities: ExtractedEntities):
        self.extracted_brands = list(entities.brands)
        self.extracted_categories = list(entities.categories)

        acc_categories = ["가방", "여성가방", "남성가방", "지갑", "벨트", "모자"]
        has_acc = any(c in acc_categories for c in self.extracted_categories)

        if has_acc:
            to_add = []
            if any(b == "헤지스" for b in self.extracted_brands):
                to_add.append("헤지스 ACC")
            if any(b == "닥스" for b in self.extracted_brands):
                to_add.append("닥스 ACC")
            for brand in to_add:
                if brand not in self.extracted_brands:
                    self.extracted_brands.append(brand)
        return self

    def with_aggregations(self, enabled: bool):
        self.include_aggs = enabled
        return self

    def with_hits(self, enabled: bool):
        self.include_hits = enabled
        return self

    def with_from(self, from_val: int):
        self.from_val = from_val
        return self

    def with_size(self, size: int):
        self.size_val = size
        return self

    def with_brand_strict_filter(self, enabled: bool):
        self.brand_strict_filter = enabled
        return self

    def with_keyword(self, req: ProductSearchRequest):
        # 1) 결과 내 재검색
        if req.re_keyword and req.re_keyword.strip():
            self.must_clauses.append({
                "multi_match": {
                    "query": req.re_keyword,
                    "fields": list(self.keyword_fields),
                    "type": "cross_fields",
                    "operator": "and",
                }
            })

        # 2) 일반 키워드
        if req.keyword:
            kw = req.keyword.strip()
            if kw:
                # 특정 키워드 포함 시 dpCtgrNm1 제외
                targets = ["가방", "소품", "시계", "주얼리"]
                if any(t in kw for t in targets):
                    self.keyword_fields = [f for f in self.keyword_fields if f != "dpCtgrNm1"]

                self.must_clauses.append({
                    "bool": {
                        "should": [
                            {
                                "multi_match": {
                                    "query": req.keyword,
                                    "fields": list(self.keyword_fields),
                                    "type": "cross_fields",
                                    "operator": "and",
                                }
                            },
                            {"term": {"prdNo": req.keyword}},
                            {"term": {"prdCd": req.keyword}},
                            {"term": {"prdNm.keyword": req.keyword}},
                            {"term": {"brandNm.keyword": req.keyword}},
                            {"term": {"iconNms": req.keyword}},
                        ]
                    }
                })

                extract_enabled = (req.brand_extract_yn or "Y") == "Y"

                # 브랜드 추출 성공 시 must 필터
                if self.brand_strict_filter and extract_enabled and self.extracted_brands:
                    if len(self.extracted_brands) > 1:
                        self.must_clauses.append({"terms": {"brandNm.keyword": self.extracted_brands}})
                    else:
                        self.must_clauses.append({"term": {"brandNm.keyword": self.extracted_brands[0]}})

                op_brand = req.op_brand or "and"
                op_prd = req.op_prd or "and"
                op_dp1 = req.op_dp1 or "or"
                op_dp2 = req.op_dp2 or "or"
                op_dp3 = req.op_dp3 or "or"

                match_funcs = [
                    ("brandNm", op_brand, req.weight_brand or 1.0),
                    ("prdNm", op_prd, req.weight_prd or 0.3),
                    ("dpCtgrNm1", op_dp1, req.weight_dp1 or 0.06),
                    ("dpCtgrNm2", op_dp2, req.weight_dp2 or 0.1),
                    ("dpCtgrNm3", op_dp3, req.weight_dp3 or 0.15),
                ]

                for field, operator, weight in match_funcs:
                    if extract_enabled and field == "brandNm" and self.extracted_brands:
                        if len(self.extracted_brands) > 1:
                            filt = {"terms": {"brandNm.keyword": self.extracted_brands}}
                        else:
                            filt = {"term": {"brandNm.keyword": self.extracted_brands[0]}}
                    elif extract_enabled and field.startswith("dpCtgrNm") and self.extracted_categories:
                        filt = {
                            "bool": {
                                "should": [
                                    {"match": {field: {"query": c, "operator": operator, "analyzer": "nori_search_analyzer"}}}
                                    for c in self.extracted_categories
                                ]
                            }
                        }
                    elif extract_enabled and field == "prdNm" and self.extracted_brands:
                        filtered_kw = req.keyword
                        for brand in self.extracted_brands:
                            filtered_kw = filtered_kw.replace(brand, "")
                        filtered_kw = filtered_kw.strip()
                        if not filtered_kw:
                            continue
                        filt = {"match": {field: {"query": filtered_kw, "operator": operator, "analyzer": "nori_search_analyzer"}}}
                    else:
                        filt = {"match": {field: {"query": req.keyword, "operator": operator, "analyzer": "nori_search_analyzer"}}}

                    self.functions.append({"filter": filt, "weight": weight})
        return self

    def _with_string_term_filter(self, field_name: str, value):
        if value and value.strip():
            self.filter_clauses.append({"term": {field_name: value}})
        return self

    def _with_term_filter(self, field_name: str, value):
        if not value:
            return self
        if len(value) > 1:
            self.filter_clauses.append({"terms": {field_name: value}})
        elif len(value) == 1:
            self.filter_clauses.append({"term": {field_name: value[0]}})
        return self

    def _with_nested_term_filter(self, path: str, field_name: str, value):
        if not value:
            return self
        if len(value) > 1:
            q = {"terms": {field_name: value}}
        else:
            q = {"term": {field_name: value[0]}}
        self.filter_clauses.append({"nested": {"path": path, "query": q}})
        return self

    def _with_range_filter(self, field_name: str, gte=None, lte=None):
        if gte is not None or lte is not None:
            r = {}
            if gte is not None:
                r["gte"] = gte
            if lte is not None:
                r["lte"] = lte
            self.filter_clauses.append({"range": {field_name: r}})
        return self

    def _with_range_filter_float(self, field_name: str, gte=None):
        if gte is not None:
            self.filter_clauses.append({"range": {field_name: {"gte": gte}}})
        return self

    def with_req_filters(self, req: ProductSearchRequest):
        device = _capitalize(req.device or "pc")
        self._with_range_filter(f"dcPrc{device}", req.str_prc, req.end_prc)
        self._with_range_filter(f"totRate{device}", req.dsc_rt, req.dsc_rtl)
        self._with_range_filter_float("reviewStar", req.review_star)

        cpn_field = f"cpnYn{device}"
        self._with_string_term_filter(cpn_field, req.cpn_yn)
        self._with_string_term_filter("giftYn", req.gift_yn)
        self._with_string_term_filter("interFreeYn", req.inter_free_yn)
        self._with_string_term_filter("dlvFreeYn", req.dlv_free_yn)
        self._with_string_term_filter("prdType", req.prd_type)
        self._with_term_filter("dpCtgrNo1", req.dp_ctgr_no1)
        self._with_term_filter("dpCtgrNo2", req.dp_ctgr_no2)
        self._with_term_filter("dpCtgrNo3", req.dp_ctgr_no3)
        self._with_term_filter("dpCtgr", req.dp_ctgr)
        self._with_term_filter("brandNo", req.brand_no)
        self._with_term_filter("brandCd", req.brand_cd)
        self._with_term_filter("brandNm.keyword", req.brand_nm)
        self._with_term_filter("gndCd", req.gnd_cd)
        self._with_term_filter("sgnCd", req.sgn_cd)
        self._with_term_filter("selAcntNo", req.sel_acnt_no)
        self._with_term_filter("selAcntCd", req.sel_acnt_cd)
        self._with_term_filter("prdNo", req.prd_no)
        self._with_term_filter("dlvTmpltSeq", req.dlv_tmplt_seq)
        self._with_term_filter("prdGroupNo", req.prd_group_no)
        self._with_term_filter("prdGroupCd", req.prd_group_cd)
        self._with_term_filter("icnNms", req.icn_nms)
        self._with_nested_term_filter("stockFilter", "stockFilter.AT114", req.color)
        self._with_nested_term_filter("stockFilter", "stockFilter.AT101", req.size)
        self._with_nested_term_filter("stockFilter", "stockFilter.AT113", req.material)
        return self

    def _add_function(self, filt, weight: float):
        self.functions.append({"filter": filt, "weight": weight})
        return self

    def with_popularity_score(self):
        self.functions.append({
            "field_value_factor": {
                "field": "sales_summary.popular_score",
                "missing": 0,
                "factor": 1.0,
            }
        })
        return self

    def with_season_score(self):
        month = datetime.datetime.now().month
        season_map = {
            1: (["04"], [], ["01", "02", "03"]),
            2: (["04"], ["01", "03"], ["02"]),
            3: (["01"], ["03"], ["02", "04"]),
            4: (["01"], ["03"], ["02", "04"]),
            5: (["01"], ["02", "03"], ["04"]),
            6: (["02"], [], ["01", "03", "04"]),
            7: (["02"], [], ["01", "03", "04"]),
            8: (["02"], ["01", "03"], ["04"]),
            9: (["03"], ["01"], ["02", "04"]),
            10: (["03"], ["01"], ["02", "04"]),
            11: (["03"], ["01", "04"], ["02"]),
            12: (["04"], [], ["01", "02", "03"]),
        }
        main, adj, off = season_map.get(month, ([], [], []))
        if main:
            self._add_function({"terms": {"sgnCd": main}}, 0.15)
        if adj:
            self._add_function({"terms": {"sgnCd": adj}}, 0.05)
        if off:
            self._add_function({"bool": {"must_not": {"terms": {"sgnCd": off}}}}, 0.05)
        return self

    def with_function_score(self, enabled: bool):
        self.is_function_score = enabled
        return self

    def with_pagination(self, limit_str):
        l_str = limit_str or "0,20"
        parts = l_str.split(",")
        self.from_val = int(parts[0]) if len(parts) > 0 else 0
        self.size_val = int(parts[1]) if len(parts) > 1 else 20
        return self

    def with_custom_functions(self, custom_json):
        import json
        if custom_json and custom_json.strip():
            try:
                parsed = json.loads(custom_json)
                if isinstance(parsed, list):
                    self.functions.extend(parsed)
            except json.JSONDecodeError:
                pass
        return self

    def with_internal_purchase_weight(self, req: ProductSearchRequest):
        if (req.internal_weight_yn or "Y") != "Y":
            return self
        keyword = req.keyword
        if not keyword or not keyword.strip():
            return self

        target_groups = []
        if "헤지스" in keyword:
            target_groups += ["LP01566918", "LP01566819", "LP01567085", "LP01567084", "LP01567083"]
        if "닥스" in keyword:
            target_groups += ["LP01566957", "LP01566956", "LP01566955", "LP01566954"]
        if "질스튜어트" in keyword:
            target_groups += ["LP01567051", "LP01567050", "LP01567022", "LP01567021", "LP01567020"]
        if "아떼바네사브루노" in keyword:
            target_groups += ["LP01566964", "LP01566963", "LP01566962"]
        if "일꼬르소" in keyword:
            target_groups += ["LP01567019"]
        if "알레그리" in keyword:
            target_groups += ["LP01566966", "LP01566965"]
        if "더블플래그" in keyword:
            target_groups += ["LP01566959", "LP01566958"]
        if "마에스트로" in keyword:
            target_groups += ["LP01566961", "LP01566960"]

        if not target_groups:
            return self

        cat1 = ["32508", "32518", "33238"]
        cat2 = ["109001", "32120", "32130", "32110", "32140", "35160", "35161"]

        self._add_function({
            "bool": {
                "must": [
                    {"terms": {"prdGroupCd": target_groups}},
                    {"bool": {"should": [
                        {"terms": {"dpCtgrNo1": cat1}},
                        {"terms": {"dpCtgrNo2": cat2}},
                    ]}}
                ]
            }
        }, 0.2)

        brand_keywords = ["헤지스", "닥스", "질스튜어트", "아떼바네사브루노", "일꼬르소", "알레그리", "더블플래그", "마에스트로"]
        has_brand = any(b in keyword for b in brand_keywords)

        if has_brand:
            additional_groups = [
                "LP01546574", "LP01567017", "LP01566962", "LP01546562", "LP01566953",
                "LP01546560", "LP01546561", "LP01566951", "LP01566952", "LP01546582",
                "LP01567085", "LP01546586", "LP01546587", "LP01567083", "LP01567084",
                "LP01546576", "LP01546577", "LP01567020", "LP01546578", "LP01546579",
                "LP01567021", "LP01567022", "LP01546567", "LP01546568", "LP01566960",
                "LP01566961", "LP01567086", "LP01546559", "LP01566954", "LP01566955",
                "LP01546564", "LP01566956", "LP01566957", "LP01546565", "LP01566958",
                "LP01566959", "LP01567578", "LP01546570", "LP01546571", "LP01566963",
                "LP01566964", "LP01546572", "LP01546573", "LP01566965", "LP01566966",
                "LP01546575", "LP01567019", "LP01546580", "LP01546581", "LP01567050",
                "LP01567051", "LP01546585", "LP01546583", "LP01546584", "LP01566819",
                "LP01566918",
            ]
            self._add_function({"terms": {"prdGroupCd": additional_groups}}, 0.3)

        genders = [("남성", "01"), ("여성", "02")]
        for gender_name, gender_code in genders:
            if gender_name in keyword:
                for brand_name in brand_keywords:
                    if brand_name in keyword:
                        self._add_function({
                            "bool": {"must": [
                                {"term": {"gndCd": gender_code}},
                                {"term": {"brandNm.keyword": brand_name}},
                            ]}
                        }, 0.5)
        return self

    def with_k2_weight(self, req: ProductSearchRequest):
        keyword = req.keyword
        if not keyword or not keyword.strip():
            return self
        if "k2" in keyword.lower():
            k2_groups = [
                "PG205126", "PG253974", "PG137199", "PG004010", "PG161008", "PG245298", "PG137200",
                "PG243759", "PG183305", "PG246080", "1(BU", "PG184026", "PG078422", "PG178630",
                "PG130256", "1)ZN", "12CU", "1U(3", "1)QE", "1ACF", "PG243614", "1FLH", "1M(T",
                "1KJI", "1XNF", "1XM(", "PG001457", "PG003024", "PG187178", "PG014974", "1SM2",
                "PG187281", "1YCJ", "PG069997", "PG073952", "PG105439", "PG105440", "PG079005",
                "PG136508", "PG143434", "PG143537", "PG143934", "PG144717", "PG144718", "PG146389",
                "PG146390", "PG018332", "PG124149", "PG080755", "PG080756", "PG099464", "PG148635",
                "PG150571", "PG160237", "PG168083", "PG124151", "PG192277", "PG195051", "PG195771",
                "PG198923", "PG199026", "PG204023", "PG018331", "PG243028", "PG243180", "PG244308",
                "PG152884", "PG245249", "PG004850",
            ]
            self._add_function({"terms": {"prdGroupCd": k2_groups}}, 0.3)
        return self

    def with_offline_seller_penalty(self, req: ProductSearchRequest):
        if (req.offline_seller_deduction_yn or "Y") != "Y":
            return self
        offline_sellers = [
            "A8513", "SA003164", "A8753", "A9129", "A6368", "A9795", "SA001636", "B0168",
            "SA004158", "SA003020", "SA004781", "A6707", "A5281", "A3402", "A9554", "SA000809",
            "A8707", "B0007", "A9555", "SA001678", "A8653", "SA000356", "SA004330", "SA004199",
            "A8712", "SA003113", "A1957", "SA000557", "A5050", "A6810",
        ]
        self._add_function({"bool": {"must_not": {"terms": {"selAcntCd": offline_sellers}}}}, 0.3)
        return self

    def with_sort(self, sort_seq: int, device: str):
        dc = _capitalize(device)
        if sort_seq == 0:
            self.sort_obj = ["_score"]
        elif sort_seq == 2:
            self.sort_obj = [{"prdNo": "desc"}]
        elif sort_seq == 3:
            self.sort_obj = [{f"dcPrc{dc}": "asc"}]
        elif sort_seq == 4:
            self.sort_obj = [{f"dcPrc{dc}": "desc"}]
        elif sort_seq == 5:
            self.sort_obj = [{f"totRate{dc}": "desc"}]
        elif sort_seq == 6:
            self.sort_obj = [{"reviewQty": "desc"}]
        elif sort_seq == 12:
            self.sort_obj = ["_score", {"prdNo": "desc"}]
        else:
            self.sort_obj = ["_score"]
        return self

    def build(self) -> dict:
        bool_query = {}
        if self.must_clauses:
            bool_query["must"] = self.must_clauses
        if self.filter_clauses:
            bool_query["filter"] = self.filter_clauses

        query_obj = {"match_all": {}} if not bool_query else {"bool": bool_query}

        if self.functions:
            if self.is_function_score:
                final_query = {
                    "function_score": {
                        "query": {"constant_score": {"filter": query_obj}},
                        "functions": self.functions,
                        "score_mode": "sum",
                        "boost_mode": "replace",
                    }
                }
            else:
                final_query = {
                    "function_score": {
                        "query": query_obj,
                        "functions": self.functions,
                        "score_mode": "sum",
                        "boost_mode": "sum",
                    }
                }
        else:
            final_query = query_obj

        body = {
            "query": final_query,
            "explain": True,
            "track_total_hits": True,
            "track_scores": True,
            "from": self.from_val,
            "size": self.size_val if self.include_hits else 0,
        }

        if self.include_aggs:
            body["aggs"] = {
                "categories": {"terms": {"field": "dpCtgr", "size": 300}},
                "gender": {"terms": {"field": "gndCd", "size": 10}},
                "color": {"nested": {"path": "stockFilter"}, "aggs": {"color_terms": {"terms": {"field": "stockFilter.AT114", "size": 100}}}},
                "brand": {"terms": {"field": "brandNm.keyword", "size": 200}},
                "size": {"nested": {"path": "stockFilter"}, "aggs": {"size_terms": {"terms": {"field": "stockFilter.AT101", "size": 100}}}},
                "season": {"terms": {"field": "sgnCd", "size": 10}},
                "material": {"nested": {"path": "stockFilter"}, "aggs": {"material_terms": {"terms": {"field": "stockFilter.AT113", "size": 100}}}},
                "icons": {"terms": {"field": "icnNms", "size": 50}},
                "price_min": {"min": {"field": "dcPrcPc"}},
                "price_max": {"max": {"field": "dcPrcPc"}},
                "discount_min": {"min": {"field": "totRatePc"}},
                "discount_max": {"max": {"field": "totRatePc"}},
            }

        if self.sort_obj:
            body["sort"] = self.sort_obj

        return body
