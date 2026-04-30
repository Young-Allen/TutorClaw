"""
Memory retrieval system with semantic and keyword search.
记忆检索与匹配系统。
"""

import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class RetrievalResult:
    """检索结果。"""

    skill_path: Path
    score: float
    reason: str
    metadata: dict[str, Any]


class TextVectorizer:
    """
    简易文本向量化模块。

    使用词频统计进行相似度计算。
    实际生产环境可替换为 BERT/Embedding API。
    """

    def __init__(self):
        self._cache: dict[str, dict[str, float]] = {}

    def vectorize(self, text: str) -> dict[str, float]:
        """
        将文本转换为词频向量。

        Args:
            text: 输入文本

        Returns:
            词频字典
        """
        if text in self._cache:
            return self._cache[text]

        words = re.findall(r"\w+", text.lower())
        word_freq: dict[str, float] = {}
        for word in words:
            if len(word) > 2:
                word_freq[word] = word_freq.get(word, 0) + 1

        total = sum(word_freq.values())
        if total > 0:
            word_freq = {k: v / total for k, v in word_freq.items()}

        self._cache[text] = word_freq
        return word_freq

    def cosine_similarity(self, vec1: dict[str, float], vec2: dict[str, float]) -> float:
        """
        计算余弦相似度。

        Args:
            vec1: 词频向量1
            vec2: 词频向量2

        Returns:
            相似度分数 (0-1)
        """
        common_keys = set(vec1.keys()) & set(vec2.keys())
        if not common_keys:
            return 0.0

        dot_product = sum(vec1[k] * vec2[k] for k in common_keys)
        norm1 = sum(v**2 for v in vec1.values()) ** 0.5
        norm2 = sum(v**2 for v in vec2.values()) ** 0.5

        if norm1 == 0 or norm2 == 0:
            return 0.0

        return dot_product / (norm1 * norm2)


class KeywordIndexer:
    """
    关键词索引模块。

    支持精确匹配和前缀匹配。
    """

    def __init__(self):
        self._index: dict[str, set[str]] = {}

    def add_document(self, doc_id: str, keywords: list[str]):
        """添加文档到索引。"""
        for keyword in keywords:
            keyword_lower = keyword.lower()
            if keyword_lower not in self._index:
                self._index[keyword_lower] = set()
            self._index[keyword_lower].add(doc_id)

    def search(self, keyword: str) -> set[str]:
        """搜索包含关键词的文档ID。"""
        keyword_lower = keyword.lower()
        results = set()
        if keyword_lower in self._index:
            results.update(self._index[keyword_lower])

        for indexed_keyword in self._index:
            if keyword_lower in indexed_keyword or indexed_keyword in keyword_lower:
                results.update(self._index[indexed_keyword])

        return results

    def clear(self):
        """清空索引。"""
        self._index.clear()


class MemoryRetrieval:
    """
    记忆检索系统。

    提供语义相似度 + 关键词混合检索能力。
    """

    def __init__(self, skills_dir: str | None = None):
        self.skills_dir = Path(skills_dir or "skills/self-evolved")
        self.vectorizer = TextVectorizer()
        self.keyword_indexer = KeywordIndexer()
        self._document_cache: dict[str, dict[str, Any]] = {}
        self._build_index()

    def _build_index(self):
        """构建索引。"""
        self.keyword_indexer.clear()
        self._document_cache.clear()

        if not self.skills_dir.exists():
            return

        for scene_type in ["complex_problem", "material_study", "error_correction"]:
            scene_dir = self.skills_dir / scene_type
            if not scene_dir.exists():
                continue

            for skill_path in scene_dir.glob("*.md"):
                self._index_skill(skill_path, scene_type)

    def _index_skill(self, skill_path: Path, scene_type: str):
        """索引单个 skill。"""
        try:
            content = skill_path.read_text(encoding="utf-8")
            metadata_path = skill_path.with_suffix(".json")
            metadata = {}
            if metadata_path.exists():
                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))

            doc_id = str(skill_path)
            self._document_cache[doc_id] = {
                "path": skill_path,
                "scene_type": scene_type,
                "content": content,
                "metadata": metadata,
            }

            keywords = re.findall(r"\w+", content.lower())
            self.keyword_indexer.add_document(doc_id, keywords)

        except Exception as e:
            logger.error(f"Failed to index skill {skill_path}: {e}")

    def retrieve(
        self,
        query: str,
        keywords: list[str] | None = None,
        top_k: int = 5,
        semantic_weight: float = 0.6,
        keyword_weight: float = 0.4,
    ) -> list[RetrievalResult]:
        """
        混合检索记忆。

        Args:
            query: 语义查询文本
            keywords: 关键词列表
            top_k: 返回结果数量
            semantic_weight: 语义相似度权重
            keyword_weight: 关键词匹配权重

        Returns:
            检索结果列表，按相关性排序
        """
        query_vector = self.vectorizer.vectorize(query)
        results: list[RetrievalResult] = []

        for doc_id, doc in self._document_cache.items():
            semantic_score = self.vectorizer.cosine_similarity(query_vector, self.vectorizer.vectorize(doc["content"]))

            keyword_score = 0.0
            if keywords:
                matched = self.keyword_indexer.search(keywords[0] if keywords else query)
                if doc_id in matched:
                    keyword_score = 1.0
            else:
                doc_keywords = re.findall(r"\w+", doc["content"].lower())
                query_words = set(re.findall(r"\w+", query.lower()))
                overlap = query_words & set(doc_keywords)
                keyword_score = len(overlap) / len(query_words) if query_words else 0.0

            final_score = semantic_weight * semantic_score + keyword_weight * keyword_score

            if final_score > 0:
                results.append(
                    RetrievalResult(
                        skill_path=doc["path"],
                        score=final_score,
                        reason=f"语义相似度: {semantic_score:.2f}, 关键词匹配: {keyword_score:.2f}",
                        metadata=doc["metadata"],
                    )
                )

        results.sort(key=lambda x: x.score, reverse=True)
        return results[:top_k]

    def retrieve_by_scene(self, scene_type: str, query: str, top_k: int = 3) -> list[RetrievalResult]:
        """按场景类型检索记忆。"""
        scene_dir = self.skills_dir / scene_type
        if not scene_dir.exists():
            return []

        results: list[RetrievalResult] = []
        query_vector = self.vectorizer.vectorize(query)

        for skill_path in scene_dir.glob("*.md"):
            doc_id = str(skill_path)
            if doc_id in self._document_cache:
                doc = self._document_cache[doc_id]
                score = self.vectorizer.cosine_similarity(query_vector, self.vectorizer.vectorize(doc["content"]))
                if score > 0:
                    results.append(
                        RetrievalResult(
                            skill_path=doc["path"],
                            score=score,
                            reason=f"相似度: {score:.2f}",
                            metadata=doc["metadata"],
                        )
                    )

        results.sort(key=lambda x: x.score, reverse=True)
        return results[:top_k]

    def inject_context(self, query: str, threshold: float = 0.8) -> str | None:
        """
        自动注入上下文。

        Args:
            query: 查询文本
            threshold: 注入阈值

        Returns:
            相关记忆内容，如果没有匹配则返回 None
        """
        results = self.retrieve(query, top_k=1)
        if results and results[0].score >= threshold:
            content = results[0].skill_path.read_text(encoding="utf-8")
            return f"[相关记忆]\n{content[:500]}..."
        return None
