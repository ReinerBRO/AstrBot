from persbot.core.recommendation.service import RecommendationService


def test_concrete_query_matches_candidate_without_intent_category(tmp_path):
    service = RecommendationService(tmp_path / "events.json")
    result = service.recommend(
        "user",
        "s",
        "查询黄金价格",
        [
            {
                "id": "plugin:fund",
                "name": "基金助手",
                "description": "基金净值",
                "available": True,
            },
            {
                "id": "plugin:gold",
                "name": "黄金助手",
                "description": "黄金价格查询",
                "available": True,
            },
        ],
    )
    assert result["candidates"][0]["id"] == "plugin:gold"


def test_concrete_query_outweighs_unrelated_context_topic(tmp_path):
    service = RecommendationService(tmp_path / "events.json")
    result = service.recommend(
        "user",
        "s",
        "查询黄金价格",
        [
            {
                "id": "plugin:fund",
                "name": "基金助手",
                "description": "基金投资金融股票持仓净值行情",
                "available": True,
            },
            {
                "id": "plugin:gold",
                "name": "黄金助手",
                "description": "黄金价格",
                "available": True,
            },
        ],
        context="之前讨论基金投资",
    )
    assert result["candidates"][0]["id"] == "plugin:gold"
    assert result["candidates"][0]["query_match"] is True
    assert result["candidates"][1]["query_match"] is False


def test_unrelated_candidate_is_not_a_direct_query_match(tmp_path):
    service = RecommendationService(tmp_path / "events.json")
    result = service.recommend(
        "user",
        "s",
        "查询黄金价格",
        [
            {
                "id": "plugin:weather",
                "name": "天气预报",
                "description": "天气查询",
                "available": True,
            },
        ],
    )
    assert result["candidates"][0]["query_match"] is False


def test_english_keyword_does_not_match_inside_unrelated_word(tmp_path):
    service = RecommendationService(tmp_path / "events.json")
    assert "monitor" not in service.extract_intent_tags("train a model")
    assert "finance" not in service.extract_intent_tags("visit Stockholm")
    assert "research" not in service.extract_intent_tags("paperwork")
    assert "finance" in service.extract_intent_tags("stock prices")


def test_registered_commands_contribute_to_matching(tmp_path):
    service = RecommendationService(tmp_path / "events.json")
    result = service.recommend(
        "user",
        "s",
        "查询黄金价格",
        [
            {"id": "plugin:other", "name": "助手", "available": True},
            {
                "id": "plugin:gold",
                "name": "工具箱",
                "commands": [{"command": "/黄金", "description": "黄金价格"}],
                "available": True,
            },
        ],
    )
    assert result["candidates"][0]["id"] == "plugin:gold"


def test_current_query_has_priority_over_old_context(tmp_path):
    service = RecommendationService(tmp_path / "events.json")
    result = service.recommend(
        "user",
        "s",
        "查找最新论文",
        [
            {
                "id": "a:fund",
                "name": "基金助手",
                "description": "基金投资净值行情",
                "available": True,
            },
            {
                "id": "z:paper",
                "name": "论文检索",
                "description": "查找最新论文",
                "available": True,
            },
        ],
        context="之前讨论基金投资金融股票持仓净值行情",
    )
    assert result["candidates"][0]["id"] == "z:paper"


def test_monitoring_intent_ranks_monitoring_skill_first(tmp_path):
    service = RecommendationService(tmp_path / "recommendations.json")
    result = service.recommend(
        "reviewer",
        "session-1",
        "长期跟踪基金风险，异常时提醒我",
        [
            {
                "id": "skill:continuous-monitor",
                "name": "Continuous Monitor",
                "kind": "skill",
                "description": "Monitor risk changes and create reminders",
                "available": True,
                "source": "skill",
            },
            {
                "id": "skill:research-brief",
                "name": "Research Brief",
                "kind": "skill",
                "description": "Create a research and reading plan",
                "available": True,
                "source": "skill",
            },
        ],
    )

    assert result["candidates"][0]["id"] == "skill:continuous-monitor"
    assert result["candidates"][0]["explanation"]["intent"]


def test_dismissal_penalizes_candidate_for_later_recommendations(tmp_path):
    service = RecommendationService(tmp_path / "recommendations.json")
    candidates = [
        {
            "id": "plugin:alert",
            "name": "Alert",
            "kind": "plugin",
            "description": "Risk alert monitor",
            "available": True,
            "source": "installed",
        },
        {
            "id": "skill:continuous-monitor",
            "name": "Continuous Monitor",
            "kind": "skill",
            "description": "Risk monitoring",
            "available": True,
            "source": "skill",
        },
    ]

    first = service.recommend("reviewer", "session-1", "监控风险", candidates)
    service.record_feedback(
        "reviewer",
        "session-1",
        first["recommendation_id"],
        "plugin:alert",
        "dismissed",
    )
    second = service.recommend("reviewer", "session-1", "监控风险", candidates)

    assert second["candidates"][0]["id"] == "skill:continuous-monitor"


def test_conversation_context_changes_research_ranking(tmp_path):
    service = RecommendationService(tmp_path / "recommendations.json")
    candidates = [
        {
            "id": "skill:continuous-monitor",
            "name": "Continuous Monitor",
            "kind": "skill",
            "description": "Monitor recurring operational risk",
            "available": True,
            "source": "skill",
        },
        {
            "id": "skill:research-brief",
            "name": "Research Brief",
            "kind": "skill",
            "description": "Research papers, literature, and experiments",
            "available": True,
            "source": "skill",
        },
    ]

    without_context = service.recommend("reviewer", "plain", "推荐能力", candidates)
    with_context = service.recommend(
        "reviewer",
        "researcher",
        "推荐能力",
        candidates,
        context="我是科研 researcher，主要阅读论文并设计实验。",
    )

    assert without_context["candidates"][0]["id"] == "skill:continuous-monitor"
    assert with_context["candidates"][0]["id"] == "skill:research-brief"
    assert with_context["context_intent_tags"] == ["research"]

    learned = service.recommend("reviewer", "researcher", "推荐能力", candidates)
    assert learned["candidates"][0]["id"] == "skill:research-brief"
    assert learned["conversation_profile_tags"] == ["research"]
    assert learned["candidates"][0]["explanation"]["profile"]

    new_conversation = service.recommend("reviewer", "later", "推荐能力", candidates)
    assert new_conversation["conversation_profile_tags"] == []


def test_finance_context_overrides_old_research_profile(tmp_path):
    service = RecommendationService(tmp_path / "recommendations.json")
    candidates = [
        {
            "id": "skill:research-brief",
            "name": "Research Brief",
            "kind": "skill",
            "description": "Research papers and literature",
            "available": True,
            "source": "skill",
        },
        {
            "id": "market:fund-analyzer",
            "name": "基金分析",
            "kind": "plugin",
            "description": "基金实时行情、持仓分析、风险提示与投资报告",
            "available": False,
            "source": "marketplace",
        },
    ]

    service.recommend(
        "reviewer",
        "old",
        "推荐能力",
        candidates,
        context="我是科研 researcher，主要阅读论文。",
    )
    result = service.recommend(
        "reviewer",
        "current",
        "推荐能力",
        candidates,
        context="我是基金经理，负责基金投资与持仓管理。",
    )

    assert result["context_intent_tags"] == ["finance"]
    assert result["candidates"][0]["id"] == "market:fund-analyzer"
