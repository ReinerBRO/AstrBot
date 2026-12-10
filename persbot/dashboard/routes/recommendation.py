from typing import Any
from urllib.parse import urlsplit

from quart import g, request

from persbot.core.recommendation import RecommendationService
from persbot.core.skills.skill_manager import SkillManager
from persbot.core.utils.datetime_utils import to_utc_isoformat

from .route import Response, Route, RouteContext


class RecommendationRoute(Route):
    def __init__(self, context: RouteContext, core_lifecycle, plugin_route) -> None:
        super().__init__(context)
        self.core_lifecycle = core_lifecycle
        self.plugin_route = plugin_route
        self.service = RecommendationService()
        self.routes = {
            "/recommendation/query": ("POST", self.query),
            "/recommendation/feedback": ("POST", self.feedback),
            "/recommendation/events": ("GET", self.events),
            "/recommendation/preferences": ("GET", self.preferences),
            "/recommendation/plugin-state": ("GET", self.plugin_state),
        }
        self.register_routes()

    async def query(self):
        payload = await request.get_json() or {}
        query = str(payload.get("query", "")).strip()
        context = str(payload.get("context", "")).strip()[-1600:]
        session_id = str(payload.get("session_id", "")).strip()
        if not query or not session_id:
            return Response().error("query and session_id are required").__dict__
        persist = payload.get("persist") is True
        message = payload.get("message")
        if persist and (not isinstance(message, str) or not message.strip()):
            return (
                Response()
                .error("message is required for saved recommendations")
                .__dict__
            )
        username = g.get("username", "persbot")
        candidates = await self._candidates()
        command_context = f"{query}\n{context}".lower()
        for candidate in candidates:
            candidate["commands"] = self._rank_commands(
                candidate.get("commands", []), command_context
            )
        result = self.service.recommend(
            username,
            session_id,
            query,
            candidates,
            context=context,
        )
        result["candidate_pool"] = {
            "total": len(candidates),
            "marketplace": sum(
                candidate.get("source") == "marketplace" for candidate in candidates
            ),
            "installed": sum(
                candidate.get("source") == "installed" for candidate in candidates
            ),
            "skills": sum(
                candidate.get("source") == "skill" for candidate in candidates
            ),
        }
        if persist:
            history = self.core_lifecycle.platform_message_history_manager
            user_record = await history.insert(
                platform_id="webchat",
                user_id=session_id,
                content={
                    "type": "user",
                    "message": [{"type": "plain", "text": message}],
                },
                sender_id=username,
                sender_name=username,
            )
            recommendation_record = await history.insert(
                platform_id="webchat",
                user_id=session_id,
                content={
                    "type": "recommendation",
                    "message": [],
                    "recommendation": result,
                },
                sender_id="bot",
                sender_name="bot",
            )
            result = dict(
                result,
                history_records={
                    "user": {
                        "id": user_record.id,
                        "created_at": to_utc_isoformat(user_record.created_at),
                    },
                    "recommendation": {
                        "id": recommendation_record.id,
                        "created_at": to_utc_isoformat(
                            recommendation_record.created_at
                        ),
                    },
                },
            )
        return Response().ok(result).__dict__

    async def feedback(self):
        payload = await request.get_json() or {}
        required = ("session_id", "recommendation_id", "candidate_id", "action")
        if any(not str(payload.get(key, "")).strip() for key in required):
            return Response().error("Missing recommendation feedback fields").__dict__
        try:
            event = self.service.record_feedback(
                g.get("username", "persbot"),
                str(payload["session_id"]),
                str(payload["recommendation_id"]),
                str(payload["candidate_id"]),
                str(payload["action"]),
            )
        except ValueError as exc:
            return Response().error(str(exc)).__dict__
        return Response().ok(event).__dict__

    async def events(self):
        raw_limit = request.args.get("limit", "30")
        try:
            limit = int(raw_limit)
        except ValueError:
            limit = 30
        return (
            Response()
            .ok(self.service.events_for(g.get("username", "persbot"), limit))
            .__dict__
        )

    async def preferences(self):
        profile = self.service.profile_for(g.get("username", "persbot"))
        return Response().ok(dict(profile)).__dict__

    async def plugin_state(self):
        repo = request.args.get("repo", "").strip()
        name = request.args.get("name", "").strip()
        if not repo and not name:
            return Response().error("repo or name is required").__dict__
        candidate = self._find_installed_plugin(
            await self._installed_plugin_candidates(), repo, name
        )
        return Response().ok(candidate).__dict__

    @classmethod
    def _find_installed_plugin(cls, installed, repo: str, name: str):
        repo_key = cls._repo_key(repo)
        name_key = cls._name_key(name)
        repo_matches = [
            item
            for item in installed
            if repo_key and cls._repo_key(item.get("repo")) == repo_key
        ]
        matches = repo_matches or [
            item
            for item in installed
            if name_key
            and name_key
            in {
                cls._name_key(item.get("name")),
                cls._name_key(item["id"].removeprefix("plugin:")),
            }
            and (not repo_key or not cls._repo_key(item.get("repo")))
        ]
        if len({item["id"] for item in matches}) != 1:
            return None
        return max(matches, key=lambda item: bool(item.get("available")), default=None)

    async def _candidates(self) -> list[dict[str, Any]]:
        installed_by_id: dict[str, dict[str, Any]] = {}
        for candidate in await self._installed_plugin_candidates():
            previous = installed_by_id.get(candidate["id"])
            if previous is None or (
                candidate.get("available") and not previous.get("available")
            ):
                installed_by_id[candidate["id"]] = candidate
        installed = list(installed_by_id.values())
        marketplace = await self._marketplace_candidates()
        unmatched_marketplace = []
        for market_candidate in marketplace:
            market_repo = self._repo_key(market_candidate.get("repo"))
            market_name = self._name_key(market_candidate.get("name"))
            match = next(
                (
                    candidate
                    for candidate in installed
                    if market_repo
                    and market_repo == self._repo_key(candidate.get("repo"))
                ),
                None,
            )
            if match is None and market_name:
                name_matches = [
                    candidate
                    for candidate in installed
                    if market_name == self._name_key(candidate.get("name"))
                    and (not market_repo or not self._repo_key(candidate.get("repo")))
                ]
                if len(name_matches) == 1:
                    match = name_matches[0]
            if match is None:
                unmatched_marketplace.append(market_candidate)
                continue
            match["tags"] = list(
                dict.fromkeys(
                    [*(match.get("tags") or []), *(market_candidate.get("tags") or [])]
                )
            )
            if not match.get("description"):
                match["description"] = market_candidate.get("description", "")
            if not match.get("repo"):
                match["repo"] = market_candidate.get("repo", "")
        candidates = installed + self._skill_candidates()
        candidates.extend(unmatched_marketplace)
        deduped: dict[str, dict[str, Any]] = {}
        for candidate in candidates:
            deduped.setdefault(candidate["id"], candidate)
        return list(deduped.values())

    @staticmethod
    def _repo_key(repo: Any) -> str:
        value = str(repo or "").strip().rstrip("/")
        if not value:
            return ""
        parsed = urlsplit(value)
        key = f"{parsed.netloc}{parsed.path}" if parsed.netloc else parsed.path
        return key.casefold().removesuffix(".git").rstrip("/")

    @staticmethod
    def _name_key(name: Any) -> str:
        return "".join(char for char in str(name or "").casefold() if char.isalnum())

    @staticmethod
    def _commands_from_handlers(handlers: list[dict[str, Any]]) -> list[dict[str, str]]:
        commands: list[dict[str, str]] = []
        seen: set[str] = set()
        for handler in handlers:
            if handler.get("type") not in {"指令", "指令组"}:
                continue
            raw_command = str(handler.get("cmd") or "").strip().lstrip("/")
            if not raw_command or raw_command in {"未知", "自动触发"}:
                continue
            command = f"/{raw_command}"
            if command in seen:
                continue
            seen.add(command)
            commands.append(
                {
                    "command": command,
                    "description": str(handler.get("desc") or "").strip(),
                }
            )
        return commands

    @staticmethod
    def _rank_commands(
        commands: list[dict[str, str]], context: str
    ) -> list[dict[str, str]]:
        def relevance(item: tuple[int, dict[str, str]]) -> tuple[int, int]:
            index, command = item
            command_name = command.get("command", "").lstrip("/").lower()
            return (int(bool(command_name and command_name in context)), -index)

        return [
            command
            for _, command in sorted(enumerate(commands), key=relevance, reverse=True)
        ]

    async def _installed_plugin_candidates(self) -> list[dict[str, Any]]:
        candidates = []
        for plugin in self.core_lifecycle.plugin_manager.context.get_all_stars():
            name = str(plugin.name or plugin.display_name or "").strip()
            if not name:
                continue
            handlers = await self.plugin_route.get_plugin_handlers_info(
                plugin.star_handler_full_names
            )
            candidates.append(
                {
                    "id": f"plugin:{name}",
                    "name": str(plugin.display_name or name),
                    "description": str(plugin.desc or ""),
                    "kind": "plugin",
                    "source": "installed",
                    "available": bool(plugin.activated),
                    "repo": str(plugin.repo or ""),
                    "commands": self._commands_from_handlers(handlers),
                }
            )
        return candidates

    def _skill_candidates(self) -> list[dict[str, Any]]:
        return [
            {
                "id": f"skill:{skill.name}",
                "name": skill.name.replace("-", " ").title(),
                "description": skill.description,
                "kind": "skill",
                "source": "skill",
                "available": skill.active,
                "repo": "",
            }
            for skill in SkillManager().list_skills(active_only=True)
        ]

    async def _marketplace_candidates(self) -> list[dict[str, Any]]:
        entries = await self.plugin_route.get_marketplace_data()
        if isinstance(entries, dict):
            entries = [
                dict(entry, registry_name=name) for name, entry in entries.items()
            ]
        candidates = []
        for entry in entries if isinstance(entries, list) else []:
            if not isinstance(entry, dict):
                continue
            name = str(
                entry.get("name")
                or entry.get("display_name")
                or entry.get("registry_name")
                or ""
            ).strip()
            repo = str(entry.get("repo") or entry.get("url") or "").strip()
            if not name:
                continue
            candidates.append(
                {
                    "id": f"market:{repo or name}",
                    "name": str(entry.get("display_name") or name),
                    "description": str(
                        entry.get("desc") or entry.get("description") or ""
                    ),
                    "tags": entry.get("tags") or [],
                    "kind": "plugin",
                    "source": "marketplace",
                    "available": False,
                    "repo": repo,
                }
            )
        return candidates
