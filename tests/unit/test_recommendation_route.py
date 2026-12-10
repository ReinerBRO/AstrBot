import asyncio
from types import SimpleNamespace

import pytest
import pytest_asyncio
from quart import Quart, g

from persbot.core.db.sqlite import SQLiteDatabase
from persbot.core.platform_message_history_mgr import PlatformMessageHistoryManager
from persbot.core.recommendation import RecommendationService
from persbot.dashboard.routes.recommendation import RecommendationRoute


class CandidateRoute(RecommendationRoute):
    def __init__(self, installed, marketplace):
        self.installed = installed
        self.marketplace = marketplace

    async def _installed_plugin_candidates(self):
        return self.installed

    def _skill_candidates(self):
        return []

    async def _marketplace_candidates(self):
        return self.marketplace


@pytest_asyncio.fixture
async def query_route(tmp_path):
    database = SQLiteDatabase(str(tmp_path / "history.db"))
    history = PlatformMessageHistoryManager(database)
    route = CandidateRoute([], [])
    route.core_lifecycle = SimpleNamespace(platform_message_history_manager=history)
    route.service = RecommendationService(tmp_path / "recommendation_events.json")
    try:
        yield route, history, Quart(__name__)
    finally:
        await database.engine.dispose()


@pytest.mark.asyncio
async def test_explicit_recommendation_survives_history_reload(query_route):
    route, history, app = query_route
    async with app.test_request_context(
        "/api/recommendation/query",
        method="POST",
        json={
            "session_id": "session-1",
            "query": "查询黄金价格",
            "message": "/推荐 查询黄金价格",
            "persist": True,
        },
    ):
        g.username = "reviewer"
        response = await route.query()

    records = await history.get(platform_id="webchat", user_id="session-1")
    assert response["status"] == "ok"
    assert len(records) == 2
    assert records[0].sender_id == "reviewer"
    assert records[0].content == {
        "type": "user",
        "message": [{"type": "plain", "text": "/推荐 查询黄金价格"}],
    }
    assert records[1].sender_id == "bot"
    assert records[1].content["type"] == "recommendation"
    assert records[1].content["message"] == []
    saved_recommendation = records[1].content["recommendation"]
    assert (
        saved_recommendation["recommendation_id"]
        == response["data"]["recommendation_id"]
    )
    assert "history_records" not in saved_recommendation
    assert response["data"]["history_records"]["user"]["id"] == records[0].id
    assert response["data"]["history_records"]["recommendation"]["id"] == records[1].id
    assert response["data"]["history_records"]["recommendation"]["created_at"]
    assert await history.get(platform_id="webchat", user_id="another-session") == []


@pytest.mark.asyncio
@pytest.mark.parametrize("persist", [False, None])
async def test_automatic_recommendation_does_not_add_chat_history(query_route, persist):
    route, history, app = query_route
    payload = {"session_id": "session-1", "query": "查询黄金价格"}
    if persist is not None:
        payload["persist"] = persist
    async with app.test_request_context(
        "/api/recommendation/query", method="POST", json=payload
    ):
        response = await route.query()

    assert response["status"] == "ok"
    assert "history_records" not in response["data"]
    assert await history.get(platform_id="webchat", user_id="session-1") == []


@pytest.mark.asyncio
async def test_persisted_recommendation_requires_original_message(query_route):
    route, history, app = query_route
    async with app.test_request_context(
        "/api/recommendation/query",
        method="POST",
        json={"session_id": "session-1", "query": "查询黄金价格", "persist": True},
    ):
        response = await route.query()

    assert response["status"] == "error"
    assert await history.get(platform_id="webchat", user_id="session-1") == []


def test_installed_plugin_replaces_matching_marketplace_entry():
    commands = [{"command": "/arxiv search", "description": "Search papers"}]
    installed = {
        "id": "plugin:astrbot_plugin_arxiv",
        "name": "ArXiv Paper Pusher",
        "source": "installed",
        "available": True,
        "repo": "https://github.com/NayukiChiba/astrbot_plugin_arxiv.git",
        "commands": commands,
    }
    marketplace = {
        "id": "market:https://github.com/nayukichiba/astrbot_plugin_arxiv",
        "name": "ArXiv Paper Pusher",
        "source": "marketplace",
        "available": False,
        "repo": "https://github.com/nayukichiba/astrbot_plugin_arxiv/",
        "tags": ["papers"],
    }

    candidates = asyncio.run(CandidateRoute([installed], [marketplace])._candidates())

    assert len(candidates) == 1
    assert candidates[0]["source"] == "installed"
    assert candidates[0]["commands"] == commands
    assert candidates[0]["tags"] == ["papers"]


def test_disabled_installed_plugin_is_not_shown_as_marketplace():
    installed = {
        "id": "plugin:paper_rag",
        "name": "PaperRAG",
        "source": "installed",
        "available": False,
        "repo": "",
        "commands": [{"command": "/paper", "description": "Ask a paper"}],
    }
    marketplace = {
        "id": "market:https://github.com/example/paper_rag",
        "name": "Paper RAG",
        "source": "marketplace",
        "available": False,
        "repo": "https://github.com/example/paper_rag",
    }

    candidates = asyncio.run(CandidateRoute([installed], [marketplace])._candidates())

    assert len(candidates) == 1
    assert candidates[0]["source"] == "installed"
    assert candidates[0]["available"] is False
    assert candidates[0]["commands"] == installed["commands"]


def test_plugins_with_different_repositories_remain_separate():
    installed = {
        "id": "plugin:one",
        "name": "PaperRAG",
        "source": "installed",
        "repo": "https://github.com/example/one",
    }
    marketplace = {
        "id": "market:two",
        "name": "Paper RAG",
        "source": "marketplace",
        "repo": "https://github.com/example/two",
    }

    candidates = asyncio.run(CandidateRoute([installed], [marketplace])._candidates())

    assert len(candidates) == 2


def test_repository_match_takes_precedence_over_name_only_match():
    installed = [
        {"id": "plugin:other", "name": "PaperRAG", "source": "installed", "repo": ""},
        {
            "id": "plugin:correct",
            "name": "Paper RAG",
            "source": "installed",
            "repo": "https://github.com/example/paper",
        },
    ]
    market = {
        "id": "market:paper",
        "name": "PaperRAG",
        "source": "marketplace",
        "repo": "https://github.com/example/paper",
        "tags": ["research"],
    }

    candidates = asyncio.run(CandidateRoute(installed, [market])._candidates())

    assert len(candidates) == 2
    assert "tags" not in candidates[0]
    assert candidates[1]["tags"] == ["research"]


def test_ambiguous_name_does_not_merge_marketplace_entry():
    installed = [
        {"id": "plugin:one", "name": "PaperRAG", "source": "installed", "repo": ""},
        {"id": "plugin:two", "name": "Paper RAG", "source": "installed", "repo": ""},
    ]
    market = {
        "id": "market:paper",
        "name": "PaperRAG",
        "source": "marketplace",
        "repo": "https://github.com/example/paper",
    }

    candidates = asyncio.run(CandidateRoute(installed, [market])._candidates())

    assert len(candidates) == 3


def test_duplicate_installed_entries_do_not_hide_marketplace_match():
    installed = [
        {
            "id": "plugin:paper_rag",
            "name": "paper_rag",
            "source": "installed",
            "repo": "",
            "available": False,
        },
        {
            "id": "plugin:paper_rag",
            "name": "paper_rag",
            "source": "installed",
            "repo": "",
            "available": True,
            "commands": [{"command": "/paper", "description": ""}],
        },
    ]
    market = {
        "id": "market:paper",
        "name": "PaperRAG",
        "source": "marketplace",
        "repo": "https://github.com/example/paper",
    }

    candidates = asyncio.run(CandidateRoute(installed, [market])._candidates())

    assert len(candidates) == 1
    assert candidates[0]["source"] == "installed"
    assert candidates[0]["available"] is True
    assert candidates[0]["commands"][0]["command"] == "/paper"


def test_installed_state_returns_runtime_commands_for_repository():
    installed = {
        "id": "plugin:arxiv",
        "name": "ArXiv",
        "repo": "https://github.com/example/arxiv.git",
        "available": True,
        "commands": [{"command": "/arxiv help", "description": "Help"}],
    }
    result = RecommendationRoute._find_installed_plugin(
        [installed], "https://github.com/EXAMPLE/arxiv/", "Marketplace title"
    )
    assert result == installed


def test_installed_state_resolves_metadata_name_and_prefers_active_copy():
    disabled = {
        "id": "plugin:paper_rag",
        "name": "PaperRAG",
        "repo": "",
        "available": False,
    }
    active = dict(disabled, available=True)
    result = RecommendationRoute._find_installed_plugin(
        [disabled, active], "https://github.com/example/paper", "paper_rag"
    )
    assert result is active


def test_installed_state_does_not_match_different_repository_by_title():
    installed = {
        "id": "plugin:paper",
        "name": "PaperRAG",
        "repo": "https://github.com/other/paper",
    }
    assert (
        RecommendationRoute._find_installed_plugin(
            [installed], "https://github.com/example/paper", "PaperRAG"
        )
        is None
    )


def test_commands_from_handlers_uses_registered_command_names():
    handlers = [
        {"type": "指令", "cmd": "黄金", "desc": "黄金价格查询"},
        {"type": "指令", "cmd": "/基金小助手", "desc": "查看帮助"},
        {"type": "指令组", "cmd": "基金", "desc": "基金命令组"},
        {"type": "正则匹配", "cmd": "gold.*", "desc": "not a slash command"},
        {"type": "无", "cmd": "自动触发", "desc": "lifecycle hook"},
        {"type": "指令", "cmd": "黄金", "desc": "duplicate"},
    ]

    assert RecommendationRoute._commands_from_handlers(handlers) == [
        {"command": "/黄金", "description": "黄金价格查询"},
        {"command": "/基金小助手", "description": "查看帮助"},
        {"command": "/基金", "description": "基金命令组"},
    ]


def test_rank_commands_promotes_command_named_in_conversation():
    commands = [
        {"command": "/基金小助手", "description": "查看帮助"},
        {"command": "/黄金", "description": "黄金价格查询"},
        {"command": "/白银", "description": "白银价格查询"},
    ]

    ranked = RecommendationRoute._rank_commands(commands, "基金经理想看看黄金")

    assert [item["command"] for item in ranked] == ["/黄金", "/基金小助手", "/白银"]
