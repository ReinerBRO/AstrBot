import asyncio
import sys


def test_astrbot_plugin_imports_are_compatible():
    from persbot.core.star.plugin_compat import install_astrbot_compat

    install_astrbot_compat()

    namespace = {}
    exec(
        "from astrbot.api.event import filter, AstrMessageEvent\n"
        "from astrbot.api.star import Context, Star, register\n"
        "from astrbot.api import logger, AstrBotConfig\n"
        "from astrbot.api.all import AstrBotConfig as AllAstrBotConfig\n"
        "from astrbot.api.web import error_response, json_response, request\n"
        "from astrbot.core.utils.astrbot_path import get_astrbot_temp_path\n"
        "from persbot.core.utils.persbot_path import get_persbot_temp_path",
        namespace,
    )

    assert namespace["AstrBotConfig"].__name__ == "PersbotConfig"
    assert namespace["AllAstrBotConfig"].__name__ == "PersbotConfig"
    assert namespace["AstrMessageEvent"].__name__ == "AstrMessageEvent"
    assert callable(namespace["filter"].on_astrbot_loaded)
    assert callable(namespace["error_response"])
    assert callable(namespace["json_response"])
    assert namespace["get_astrbot_temp_path"]() == namespace["get_persbot_temp_path"]()
    assert "astrbot" in sys.modules


def test_markdown_chunker_compatibility():
    from persbot.core.star.plugin_compat import install_astrbot_compat

    install_astrbot_compat()
    from astrbot.core.knowledge_base.chunking.markdown import MarkdownChunker

    text = "# Research\n\nIntro\n\n## Methods\n\n" + ("experiment " * 80)
    chunks = asyncio.run(MarkdownChunker(chunk_size=180, chunk_overlap=20).chunk(text))

    assert len(chunks) > 1
    assert any("Research" in chunk for chunk in chunks)
    assert any("Methods" in chunk for chunk in chunks)
    assert all(len(chunk) <= 180 for chunk in chunks)
