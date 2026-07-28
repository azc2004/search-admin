"""Aho-Corasick 키워드 추출기 - keyword_extractor.rs 포팅"""
import os

from core.models import ExtractedEntities


class KeywordExtractor:
    def __init__(self):
        dict_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "dictionary")

        # 브랜드 사전 로드
        brand_path = os.path.join(dict_dir, "brand.txt")
        with open(brand_path, "r", encoding="utf-8") as f:
            self.brand_list = [line.strip() for line in f if line.strip()]

        # 카테고리 사전 로드
        cat_path = os.path.join(dict_dir, "category.txt")
        with open(cat_path, "r", encoding="utf-8") as f:
            self.category_list = [line.strip() for line in f if line.strip()]

        # 소문자 패턴 준비
        self.brand_patterns = [b.lower() for b in self.brand_list]
        self.cat_patterns = [c.lower() for c in self.category_list]

    def extract(self, keyword: str) -> ExtractedEntities:
        processed = keyword.replace(" ", "").lower()

        brands = []
        for i, pattern in enumerate(self.brand_patterns):
            if pattern in processed:
                name = self.brand_list[i]
                if name not in brands:
                    brands.append(name)

        categories = []
        for i, pattern in enumerate(self.cat_patterns):
            if pattern in processed:
                name = self.category_list[i]
                if name not in categories:
                    categories.append(name)

        return ExtractedEntities(brands=brands, categories=categories)
