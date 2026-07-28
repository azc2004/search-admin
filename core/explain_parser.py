"""ES Explain 파서 - explain_parser.rs 포팅"""
from core.models import ExplainDTO, FunctionScoreDetail


def parse_explain(explain_value) -> ExplainDTO | None:
    if explain_value is None:
        return None

    dto = ExplainDTO()
    _walk_explain(explain_value, dto)

    # function_details 합산으로 최종 function_score 대체
    dto.function_score = sum(d.value for d in dto.function_details)

    # 기본 설명 채우기
    if not dto.base_match_desc and dto.base_match_score > 0:
        dto.base_match_desc = "단어 매칭"
    if not dto.boost_desc and dto.boost_score > 0:
        dto.boost_desc = "가중치(Boost) 반영"
    if not dto.function_score_desc and dto.function_score > 0:
        dto.function_score_desc = "판매량/최신성 등 보정"

    return dto


def _walk_explain(node: dict, dto: ExplainDTO):
    desc = (node.get("description") or "")
    val = node.get("value", 0.0)
    if isinstance(val, (int, float)):
        pass
    else:
        val = 0.0

    lower_desc = desc.lower()

    # Base Match
    if "weight(" in lower_desc and " in " in lower_desc:
        dto.base_match_score += val
        simplified = _simplify_weight_desc(desc)
        if simplified not in dto.base_match_desc:
            if not dto.base_match_desc:
                dto.base_match_desc = simplified
            else:
                dto.base_match_desc += f", {simplified}"
    elif "constantscore" in lower_desc:
        dto.base_match_score += val
    # Boost
    elif "boost" in lower_desc:
        dto.boost_score += val
    # Function Score
    elif "function score" in lower_desc or "script score" in lower_desc:
        if "function score" in lower_desc:
            details = node.get("details") or []
            for child in details:
                child_val = child.get("value", 0.0)
                if not isinstance(child_val, (int, float)):
                    child_val = 0.0
                child_desc = (child.get("description") or "").lower()

                if "no function provided" in child_desc:
                    continue

                # field value function은 자기자신 값 사용, 하위 탐색 중단
                if "field value function" in child_desc:
                    if child_val > 0:
                        dto.function_details.append(FunctionScoreDetail(
                            value=child_val,
                            description=child.get("description", ""),
                        ))
                    continue

                # 값이 0보다 크고 constantScore가 아닌 경우 하위 탐색
                if child_val > 0 and "constantscore" not in child_desc:
                    child_details = child.get("details") or []
                    if child_details:
                        first_sub = child_details[0]
                        sub_desc = (first_sub.get("description") or "")
                        if "no function provided" not in sub_desc.lower():
                            dto.function_details.append(FunctionScoreDetail(
                                value=child_val,
                                description=_simplify_weight_desc(sub_desc),
                            ))

    # field value function 하위 탐색 중단
    if "field value function" in lower_desc:
        return

    # 재귀 탐색
    for detail in (node.get("details") or []):
        _walk_explain(detail, dto)


def _simplify_weight_desc(desc: str) -> str:
    """weight(prdNm:text in 123) -> prdNm 추출"""
    start = desc.find("weight(")
    if start >= 0:
        after = desc[start + 7:]
        end = after.find(" in ")
        if end >= 0:
            field_term = after[:end]
            colon = field_term.find(":")
            if colon >= 0:
                return field_term[:colon]
            return field_term
    return desc
