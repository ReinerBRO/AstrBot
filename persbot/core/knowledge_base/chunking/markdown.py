"""Markdown-aware chunking compatibility for AstrBot plugins."""

import re
from dataclasses import dataclass

from .base import BaseChunker
from .recursive import RecursiveCharacterChunker


@dataclass
class _Section:
    heading_path: list[str]
    text: str


class MarkdownChunker(BaseChunker):
    """Split Markdown by headings and recursively split oversized sections."""

    def __init__(
        self,
        chunk_size: int = 1024,
        chunk_overlap: int = 50,
        include_heading_context: bool = True,
        max_heading_depth: int = 4,
        min_chunk_size: int = 0,
        continuation_prefix: str = "...",
    ) -> None:
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.include_heading_context = include_heading_context
        self.max_heading_depth = max(1, min(int(max_heading_depth), 6))
        self.min_chunk_size = min_chunk_size
        self.continuation_prefix = continuation_prefix
        self._fallback = RecursiveCharacterChunker(chunk_size, chunk_overlap)

    async def chunk(self, text: str, **kwargs) -> list[str]:
        if not text or not text.strip():
            return []

        chunk_size = int(kwargs.get("chunk_size", self.chunk_size))
        chunk_overlap = int(kwargs.get("chunk_overlap", self.chunk_overlap))
        sections = self._parse_sections(text)
        if not sections:
            return await self._fallback.chunk(
                text,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
            )

        chunks: list[str] = []
        for section in sections:
            prefix = self._heading_prefix(section.heading_path)
            full_text = (prefix + section.text).strip()
            if len(full_text) <= chunk_size:
                chunks.append(full_text)
                continue

            continuation = self._continuation_prefix(section.heading_path)
            available = max(chunk_size // 4, chunk_size - len(continuation))
            section_chunks = await self._fallback.chunk(
                section.text,
                chunk_size=available,
                chunk_overlap=min(chunk_overlap, max(0, available - 1)),
            )
            for index, section_chunk in enumerate(section_chunks):
                current_prefix = prefix if index == 0 else continuation
                chunks.append((current_prefix + section_chunk).strip())

        return self._merge_short_chunks(chunks, chunk_size)

    def _parse_sections(self, text: str) -> list[_Section]:
        pattern = re.compile(
            rf"^(#{{1,{self.max_heading_depth}}})\s*(.+)$",
            re.MULTILINE,
        )
        fenced_ranges = self._fenced_ranges(text)
        headings = [
            match
            for match in pattern.finditer(text)
            if not any(start <= match.start() < end for start, end in fenced_ranges)
        ]
        if not headings:
            return []

        sections: list[_Section] = []
        preamble = text[: headings[0].start()].strip()
        if preamble:
            sections.append(_Section([], preamble))

        stack: list[tuple[int, str]] = []
        for index, heading in enumerate(headings):
            level = len(heading.group(1))
            title = heading.group(2).strip()
            while stack and stack[-1][0] >= level:
                stack.pop()
            parent_titles = [item[1] for item in stack]
            stack.append((level, title))
            end = (
                headings[index + 1].start() if index + 1 < len(headings) else len(text)
            )
            sections.append(
                _Section(parent_titles, text[heading.start() : end].strip())
            )
        return sections

    def _heading_prefix(self, heading_path: list[str]) -> str:
        if not self.include_heading_context or not heading_path:
            return ""
        return " > ".join(heading_path) + "\n\n"

    def _continuation_prefix(self, heading_path: list[str]) -> str:
        if not self.include_heading_context or not heading_path:
            return ""
        return f"{self.continuation_prefix} {' > '.join(heading_path)}\n\n"

    def _merge_short_chunks(self, chunks: list[str], chunk_size: int) -> list[str]:
        if self.min_chunk_size <= 0:
            return [chunk for chunk in chunks if chunk]

        merged: list[str] = []
        for chunk in chunks:
            if (
                merged
                and len(chunk) < self.min_chunk_size
                and len(merged[-1]) + len(chunk) + 2 <= chunk_size
            ):
                merged[-1] += "\n\n" + chunk
            elif chunk:
                merged.append(chunk)
        return merged

    @staticmethod
    def _fenced_ranges(text: str) -> list[tuple[int, int]]:
        matches = list(re.finditer(r"^(`{3,}|~{3,})", text, re.MULTILINE))
        ranges: list[tuple[int, int]] = []
        index = 0
        while index < len(matches):
            opening = matches[index]
            for closing_index in range(index + 1, len(matches)):
                closing = matches[closing_index]
                if closing.group(1)[0] == opening.group(1)[0]:
                    ranges.append((opening.start(), closing.end()))
                    index = closing_index + 1
                    break
            else:
                ranges.append((opening.start(), len(text)))
                break
        return ranges
