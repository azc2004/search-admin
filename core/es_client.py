"""Elasticsearch REST 클라이언트 - search.rs 포팅"""
import os
import requests
from dotenv import load_dotenv

load_dotenv()


def _get_es_url():
    url = os.getenv("ES_URL")
    if not url:
        raise ValueError("ES_URL이 설정되지 않았습니다.")
    return url


def _get_es_api_key():
    key = os.getenv("ES_API_KEY")
    if not key:
        raise ValueError("ES_API_KEY가 설정되지 않았습니다.")
    return key


def _headers():
    return {
        "Authorization": f"ApiKey {_get_es_api_key()}",
        "Content-Type": "application/json",
    }


def search_elasticsearch(index: str, query_body: dict) -> dict:
    url = f"{_get_es_url()}/{index}/_search"
    resp = requests.post(url, headers=_headers(), json=query_body, timeout=30)
    resp.raise_for_status()
    return resp.json()


def count_elasticsearch(index: str, query_body: dict) -> int:
    url = f"{_get_es_url()}/{index}/_count"
    resp = requests.post(url, headers=_headers(), json=query_body, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    return data.get("count", 0)


def get_es_health() -> list[dict]:
    url = f"{_get_es_url()}/_cat/health?format=json"
    resp = requests.get(url, headers=_headers(), timeout=10)
    resp.raise_for_status()
    return resp.json()


def analyze_elasticsearch(index: str, analyzer: str, text: str) -> list[dict]:
    url = f"{_get_es_url()}/{index}/_analyze"
    body = {"analyzer": analyzer, "text": text}
    resp = requests.post(url, headers=_headers(), json=body, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    return data.get("tokens", [])
