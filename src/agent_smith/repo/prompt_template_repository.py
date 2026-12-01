"""Prompt text kept as data in repo/prompt_text/*.md (see prompt_text/README.md)."""

from __future__ import annotations

from pathlib import Path


class PromptTemplateRepository:
    TEXT_DIR = Path(__file__).with_name("prompt_text")

    @classmethod
    def read(cls, name: str) -> str:
        return (cls.TEXT_DIR / f"{name}.md").read_text(encoding="utf-8").removesuffix("\n")
