"""데이터 모델 - Rust models.rs 포팅"""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ProductSearchRequest:
    device: Optional[str] = None
    limit: Optional[str] = None
    sort_seq: Optional[int] = None
    keyword: Optional[str] = None
    re_keyword: Optional[str] = None
    typo_yn: Optional[str] = None
    str_prc: Optional[int] = None
    end_prc: Optional[int] = None
    dsc_rt: Optional[int] = None
    dsc_rtl: Optional[int] = None
    review_star: Optional[float] = None
    cpn_yn: Optional[str] = None
    gift_yn: Optional[str] = None
    inter_free_yn: Optional[str] = None
    dlv_free_yn: Optional[str] = None
    prd_type: Optional[str] = None
    dp_ctgr_no1: Optional[list[str]] = None
    dp_ctgr_no2: Optional[list[str]] = None
    dp_ctgr_no3: Optional[list[str]] = None
    dp_ctgr: Optional[list[str]] = None
    brand_no: Optional[list[str]] = None
    brand_cd: Optional[list[str]] = None
    brand_nm: Optional[list[str]] = None
    gnd_cd: Optional[list[str]] = None
    sgn_cd: Optional[list[str]] = None
    sel_acnt_no: Optional[list[str]] = None
    sel_acnt_cd: Optional[list[str]] = None
    prd_no: Optional[list[str]] = None
    dlv_tmplt_seq: Optional[list[str]] = None
    prd_group_no: Optional[list[str]] = None
    prd_group_cd: Optional[list[str]] = None
    color: Optional[list[str]] = None
    size: Optional[list[str]] = None
    material: Optional[list[str]] = None
    icn_nms: Optional[list[str]] = None
    weight_brand: Optional[float] = None
    weight_prd: Optional[float] = None
    weight_dp1: Optional[float] = None
    weight_dp2: Optional[float] = None
    weight_dp3: Optional[float] = None
    op_brand: Optional[str] = None
    op_prd: Optional[str] = None
    op_dp1: Optional[str] = None
    op_dp2: Optional[str] = None
    op_dp3: Optional[str] = None
    custom_functions: Optional[str] = None
    internal_weight_yn: Optional[str] = None
    offline_seller_deduction_yn: Optional[str] = None
    brand_extract_yn: Optional[str] = None


@dataclass
class FunctionScoreDetail:
    value: float = 0.0
    description: str = ""


@dataclass
class ExplainDTO:
    base_match_score: float = 0.0
    base_match_desc: str = ""
    boost_score: float = 0.0
    boost_desc: str = ""
    function_score: float = 0.0
    function_score_desc: str = ""
    function_details: list[FunctionScoreDetail] = field(default_factory=list)


@dataclass
class SalesSummary:
    last_1_day_sales: Optional[float] = None
    last_1_day_qty: Optional[float] = None
    last_3_days_sales: Optional[float] = None
    last_3_days_qty: Optional[float] = None
    last_7_days_sales: Optional[float] = None
    last_7_days_qty: Optional[float] = None
    last_14_days_sales: Optional[float] = None
    last_14_days_qty: Optional[float] = None
    last_30_days_sales: Optional[float] = None
    last_30_days_qty: Optional[float] = None
    last_90_days_sales: Optional[float] = None
    last_90_days_qty: Optional[float] = None
    popular_score: Optional[float] = None


@dataclass
class ProductItem:
    prd_no: str = ""
    prd_nm: str = ""
    brand_nm: Optional[str] = None
    dc_prc_pc: Optional[int] = None
    dc_prc_app: Optional[int] = None
    tot_rate_pc: Optional[int] = None
    review_star: Optional[float] = None
    review_qty: Optional[int] = None
    prd_img: Optional[str] = None
    score: float = 0.0
    explain_details: Optional[ExplainDTO] = None
    sales_summary: Optional[SalesSummary] = None
    icn_nms: Optional[list[str]] = None
    dp_ctgr: Optional[list[str]] = None


@dataclass
class ProductSearchResponse:
    total: int = 0
    page: int = 1
    size: int = 20
    items: list[ProductItem] = field(default_factory=list)
    aggs: Optional[dict] = None


@dataclass
class AnalyzeToken:
    token: str = ""
    token_type: str = ""
    position: int = 0
    start_offset: int = 0
    end_offset: int = 0


@dataclass
class SearchStatsResponse:
    today_count: int = 0
    yesterday_count: int = 0
    change_rate: float = 0.0
    fail_rate: float = 0.0


@dataclass
class EsHealthResponse:
    status: str = ""
    active_shards_percent: str = ""


@dataclass
class RisingKeyword:
    keyword: str = ""
    count: int = 0
    rising_score: float = 0.0


@dataclass
class TrafficHistoryRequest:
    start_date: str = ""
    end_date: str = ""
    search_keyword: Optional[str] = None


@dataclass
class TrafficBucket:
    key_as_string: str = ""
    doc_count: int = 0


@dataclass
class TrafficHistoryResponse:
    buckets: list[TrafficBucket] = field(default_factory=list)
    interval: str = "day"


@dataclass
class KeywordRankItem:
    word: str = ""
    count: int = 0


@dataclass
class TopKeywordsResponse:
    top_keywords: list[KeywordRankItem] = field(default_factory=list)
    failed_keywords: list[KeywordRankItem] = field(default_factory=list)


@dataclass
class BrowserStatItem:
    label: str = ""
    value: float = 0.0


@dataclass
class DeviceStatItem:
    label: str = ""
    value: float = 0.0
    children: list[BrowserStatItem] = field(default_factory=list)


@dataclass
class DeviceStatsResponse:
    devices: list[DeviceStatItem] = field(default_factory=list)


@dataclass
class MemberStatsResponse:
    members: list[DeviceStatItem] = field(default_factory=list)


@dataclass
class GenderAgeStatsResponse:
    genders: list[DeviceStatItem] = field(default_factory=list)


@dataclass
class GenderGradeStatsResponse:
    genders: list[DeviceStatItem] = field(default_factory=list)


@dataclass
class ExtractedEntities:
    brands: list[str] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)
