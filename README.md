# Search Admin

Elasticsearch 기반 상품 검색 엔진을 위한 관리자 대시보드. Streamlit으로 구현.

## 기능

- **Home** — 총 상품 수, 오늘 검색량, 검색 실패율, ES 클러스터 상태를 요약하고 실시간 급상승 검색어(최근 1시간 vs 전일 동시간대)를 보여줌
- **Search** — 키워드/필터/가중치를 조합해 ES 쿼리를 직접 실행하고 결과를 스코어 상세(explain)와 함께 확인. 형태소 분석기 테스트, custom function score JSON 주입 지원
- **Dashboard** — 기간별 검색 트래픽, TOP/실패 키워드, 기기·회원·성별/연령 인구통계를 조회

## 구조

```
app.py                  진입점 — 다크 테마, 커스텀 헤더/탭, 반응형 레이아웃
core/
  es_client.py           ES REST 클라이언트 (search/count/health/analyze)
  query_builder.py        ES 쿼리 빌더 — 필터, 가중치 function_score, 브랜드/카테고리 추출 반영
  keyword_extractor.py    Aho-Corasick 방식 브랜드/카테고리 키워드 추출
  explain_parser.py       ES _explanation 파싱 (base match/boost/function score)
  models.py               요청/응답 데이터클래스
views/
  home.py / search.py / analytics.py   탭별 화면 로직
utils/
  chart.py                 Plotly 차트 (다크 테마 대응)
dictionary/
  brand.txt / category.txt 키워드 추출용 사전
```

## 실행

```bash
pip install -r requirements.txt
streamlit run app.py
```

`.env`에 다음 값 필요:

```
ES_URL=https://...
ES_API_KEY=...
```

대상 인덱스: `hf_prd_search`(상품), `hf_search_keywords`(검색 로그).

## 스택

Streamlit · Elasticsearch(REST) · Plotly · pandas
