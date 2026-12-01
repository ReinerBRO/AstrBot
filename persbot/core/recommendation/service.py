import json
import os
import re
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from persbot.core.utils.persbot_path import get_persbot_data_path

INTENT_KEYWORDS = {
    "finance": (
        "fund manager",
        "portfolio",
        "finance",
        "financial",
        "investment",
        "stock",
        "基金经理",
        "基金",
        "投资",
        "金融",
        "股票",
        "持仓",
        "净值",
        "行情",
    ),
    "monitor": (
        "monitor",
        "track",
        "alert",
        "follow",
        "跟踪",
        "监控",
        "提醒",
        "预警",
        "持续",
    ),
    "research": (
        "research",
        "researcher",
        "paper",
        "literature",
        "experiment",
        "study",
        "科研",
        "论文",
        "文献",
        "实验",
        "检索",
        "研究",
        "资料",
    ),
    "compare": ("compare", "choice", "option", "比较", "对比", "方案", "选择"),
    "automation": ("schedule", "cron", "recurring", "自动", "定时", "周期"),
    "risk": ("risk", "warning", "anomaly", "风险", "异常", "告警"),
}

INTENT_PATTERNS = {
    tag: re.compile(
        "|".join(
            rf"(?<![a-z0-9]){re.escape(word)}(?![a-z0-9])"
            if word.isascii()
            else re.escape(word)
            for word in sorted(keywords, key=len, reverse=True)
        ),
        re.IGNORECASE,
    )
    for tag, keywords in INTENT_KEYWORDS.items()
}

QUERY_STOP_TERMS = {
    "推荐",
    "查询",
    "查找",
    "搜索",
    "寻找",
    "帮我",
    "我想",
    "需要",
    "使用",
    "插件",
    "功能",
    "能力",
    "一下",
    "最新",
    "the",
    "and",
    "for",
    "with",
    "find",
    "search",
    "plugin",
}


class RecommendationService:
    """Rank capabilities with inspectable intent and feedback signals."""

    def __init__(self, event_path: Path | None = None) -> None:
        self.event_path = (
            event_path or Path(get_persbot_data_path()) / "recommendation_events.json"
        )

    def recommend(
        self,
        username: str,
        session_id: str,
        query: str,
        candidates: list[dict[str, Any]],
        context: str = "",
    ) -> dict[str, Any]:
        query_intent_tags = self.extract_intent_tags(query)
        context_intent_tags = self.extract_intent_tags(context)
        intent_tags = list(dict.fromkeys(query_intent_tags + context_intent_tags))
        query_terms = self._query_terms(query)
        profile = self.profile_for(username)
        intent_profile = self.intent_profile_for(username, session_id)
        ranked = [
            self.score_candidate(
                candidate,
                intent_tags,
                profile,
                intent_profile,
                query_intent_tags,
                query_terms,
            )
            for candidate in candidates
        ]
        ranked.sort(
            key=lambda candidate: (
                -int(candidate["query_match"]),
                -candidate["_rank_score"],
                candidate["id"],
            )
        )
        for candidate in ranked:
            candidate.pop("_rank_score")
        recommendation_id = str(uuid.uuid4())
        result = {
            "recommendation_id": recommendation_id,
            "intent_tags": intent_tags,
            "query_intent_tags": query_intent_tags,
            "context_intent_tags": context_intent_tags,
            "conversation_profile_tags": [
                tag for tag, _ in intent_profile.most_common(3)
            ],
            "candidates": ranked[:3],
            "auto_suggest": self.should_auto_suggest(query, intent_tags),
        }
        self.append_event(
            {
                "type": "shown",
                "recommendation_id": recommendation_id,
                "username": username,
                "session_id": session_id,
                "query": query,
                "context": context[-1600:],
                "intent_tags": intent_tags,
                "candidates": result["candidates"],
            }
        )
        return result

    def record_feedback(
        self,
        username: str,
        session_id: str,
        recommendation_id: str,
        candidate_id: str,
        action: str,
    ) -> dict[str, Any]:
        if action not in {"used", "install", "dismissed"}:
            raise ValueError("Unsupported recommendation action")
        event = {
            "type": "feedback",
            "username": username,
            "session_id": session_id,
            "recommendation_id": recommendation_id,
            "candidate_id": candidate_id,
            "action": action,
        }
        self.append_event(event)
        return event

    def events_for(self, username: str, limit: int = 100) -> list[dict[str, Any]]:
        events = [
            event for event in self._load_events() if event.get("username") == username
        ]
        return list(reversed(events[-max(1, min(limit, 100)) :]))

    def extract_intent_tags(self, query: str) -> list[str]:
        return [
            tag for tag, pattern in INTENT_PATTERNS.items() if pattern.search(query)
        ]

    @staticmethod
    def _query_terms(query: str) -> list[tuple[str, re.Pattern[str] | None]]:
        terms: dict[str, re.Pattern[str] | None] = {}
        for token in re.findall(r"[\u4e00-\u9fff]+|[a-z0-9]+", query.lower()):
            if token.isascii():
                if len(token) >= 3 and token not in QUERY_STOP_TERMS:
                    terms[token] = re.compile(
                        rf"(?<![a-z0-9]){re.escape(token)}(?![a-z0-9])"
                    )
            else:
                for index in range(len(token) - 1):
                    term = token[index : index + 2]
                    if term not in QUERY_STOP_TERMS:
                        terms[term] = None
            if len(terms) >= 32:
                break
        return list(terms.items())[:32]

    def should_auto_suggest(self, query: str, intent_tags: list[str]) -> bool:
        return len(query.strip()) >= 12 and len(intent_tags) >= 2

    def profile_for(self, username: str) -> Counter[str]:
        profile: Counter[str] = Counter()
        for event in self._load_events():
            if event.get("username") != username or event.get("type") != "feedback":
                continue
            candidate_id = str(event.get("candidate_id", ""))
            if event.get("action") == "used":
                profile[candidate_id] += 18
            elif event.get("action") == "install":
                profile[candidate_id] += 12
            elif event.get("action") == "dismissed":
                profile[candidate_id] -= 35
        return profile

    def intent_profile_for(self, username: str, session_id: str) -> Counter[str]:
        profile: Counter[str] = Counter()
        for event in self._load_events():
            if (
                event.get("username") != username
                or event.get("session_id") != session_id
                or event.get("type") != "shown"
            ):
                continue
            profile.update(str(tag) for tag in event.get("intent_tags", []))
        return profile

    def score_candidate(
        self,
        candidate: dict[str, Any],
        intent_tags: list[str],
        profile: Counter[str],
        intent_profile: Counter[str],
        query_intent_tags: list[str] | None = None,
        query_terms: list[tuple[str, re.Pattern[str] | None]] | None = None,
    ) -> dict[str, Any]:
        normalized = dict(candidate)
        candidate_id = str(normalized["id"])
        text = " ".join(
            str(normalized.get(field, ""))
            for field in ("name", "description", "tags", "commands", "kind", "source")
        ).lower()
        keyword_hits = {
            tag: len(INTENT_PATTERNS[tag].findall(text)) for tag in intent_tags
        }
        matched_tags = [tag for tag, hit_count in keyword_hits.items() if hit_count]
        profile_keyword_hits = {
            tag: len(INTENT_PATTERNS[tag].findall(text))
            for tag, _ in intent_profile.most_common(3)
        }
        profile_matched_tags = [
            tag for tag, hit_count in profile_keyword_hits.items() if hit_count
        ]
        query_tag_set = set(query_intent_tags or [])
        intent_score = sum(
            30 if query_intent_tags is None or tag in query_tag_set else 12
            for tag in matched_tags
        ) + min(
            16,
            sum(
                max(0, hit_count - 1) * 8
                for tag, hit_count in keyword_hits.items()
                if query_intent_tags is None or tag in query_tag_set
            ),
        )
        availability_score = 12 if normalized.get("available") else 0
        history_score = profile[candidate_id]
        profile_score = min(
            18,
            sum(min(intent_profile[tag] * 3, 9) for tag in profile_matched_tags),
        )
        matched_terms = [
            term
            for term, pattern in (query_terms or [])
            if pattern is not None and pattern.search(text)
        ]
        matched_terms.extend(
            term
            for term, pattern in (query_terms or [])
            if pattern is None and term in text
        )
        lexical_score = min(24, len(matched_terms) * 6)
        rank_score = (
            28
            + intent_score
            + lexical_score
            + availability_score
            + history_score
            + profile_score
        )
        total = max(0, min(100, rank_score))
        normalized.update(
            {
                "score": total,
                "_rank_score": rank_score,
                "query_match": bool(
                    query_tag_set.intersection(matched_tags)
                    or len(matched_terms) >= 2
                    or any(len(term) >= 3 for term in matched_terms)
                ),
                "fit": min(100, 35 + intent_score),
                "cost": 20 if normalized.get("available") else 65,
                "confidence": min(96, 45 + len(matched_tags) * 18),
                "explanation": {
                    "intent": (
                        [f"与当前对话主题匹配：{tag}" for tag in matched_tags]
                        + (
                            [f"匹配需求中的词：{'、'.join(matched_terms[:4])}"]
                            if matched_terms
                            else []
                        )
                    )
                    or ["未发现明显的关键词匹配，作为补充推荐。"],
                    "profile": [
                        f"与本次对话的偏好匹配：{tag}" for tag in profile_matched_tags
                    ]
                    or ["暂无匹配的对话偏好。"],
                    "feedback": self._history_explanation(history_score),
                },
            }
        )
        return normalized

    def append_event(self, event: dict[str, Any]) -> None:
        events = self._load_events()
        event["timestamp"] = datetime.now(timezone.utc).isoformat()
        events.append(event)
        self.event_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = self.event_path.with_suffix(".tmp")
        temporary_path.write_text(
            json.dumps(events, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        os.replace(temporary_path, self.event_path)

    def _load_events(self) -> list[dict[str, Any]]:
        if not self.event_path.exists():
            return []
        try:
            payload = json.loads(self.event_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        return payload if isinstance(payload, list) else []

    @staticmethod
    def _history_explanation(history_score: int) -> list[str]:
        if history_score > 0:
            return ["根据之前的使用记录提高了排序。"]
        if history_score < 0:
            return ["根据之前的不感兴趣反馈降低了排序。"]
        return ["暂无该能力的反馈记录。"]
