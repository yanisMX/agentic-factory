"""Adaptateur pur de la CLI Claude Code (relais sur quota) (contenu au ticket 05)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from factory.tools.base import HookReply, Invocation, PassOutcome, PassSpec, ToolEvent


class ClaudeAdapter:
    name = "claude-code"

    def invocation(self, spec: PassSpec) -> Invocation:
        raise NotImplementedError

    def events(self, line: str) -> list[ToolEvent]:
        raise NotImplementedError

    def outcome(
        self, events: Sequence[ToolEvent], returncode: int, last_message: str | None
    ) -> PassOutcome:
        raise NotImplementedError

    def quota_probe(self) -> tuple[str, ...] | None:
        raise NotImplementedError

    def reset_from_probe(self, stdout: str, model: str | None) -> str | None:
        raise NotImplementedError

    def hook_command(self, payload: Mapping[str, object]) -> str | None:
        raise NotImplementedError

    def hook_reply(self, reasons: Sequence[str]) -> HookReply:
        raise NotImplementedError

    def valid_conversation_id(self, value: str) -> bool:
        raise NotImplementedError
