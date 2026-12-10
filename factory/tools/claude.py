"""Adaptateur pur de la CLI Claude Code (relais sur quota)."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence

from factory.tools.base import (
    HookReply,
    Invocation,
    PassOutcome,
    PassSpec,
    ToolEvent,
    check_ids,
    deny_stderr,
    env_drop,
    env_set,
    is_quota_text,
    is_uuid,
    parse,
    shell_command,
    sub,
    summarize,
)


class ClaudeAdapter:
    name = "claude-code"
    shell_tool_name = "Bash"  # nom de l'outil shell dans l'entrée du hook
    requires_delegate_env = False  # le hook filtre aussi hors de FACTORY_DELEGATE
    hook_reads_tool_call = False

    def invocation(self, spec: PassSpec) -> Invocation:
        check_ids(spec, self.valid_conversation_id)
        argv = ["claude", "-p", "--output-format", "stream-json", "--verbose"]
        argv += ["--agent", f"factory-{spec.role}"]
        if spec.setting.model:
            argv.append(f"--model={spec.setting.model}")
        if spec.setting.effort:
            argv += ["--effort", spec.setting.effort]
        if spec.resume_id:
            argv += ["--resume", spec.resume_id]
        elif spec.session_id:
            argv += ["--session-id", spec.session_id]
        hook = {
            "hooks": {
                "PreToolUse": [
                    {
                        "matcher": "Bash",
                        "hooks": [
                            {
                                "type": "command",
                                "command": f"{spec.hook_command} factory-{spec.role}",
                            }
                        ],
                    }
                ]
            }
        }
        argv += ["--settings", json.dumps(hook)]
        return Invocation(
            tuple(argv),
            spec.prompt,
            env_set(spec),
            env_drop("ANTHROPIC_API_KEY", ("CLAUDE_CODE_OAUTH_TOKEN",)),
        )

    def events(self, line: str) -> list[ToolEvent]:
        data = parse(line)
        if data is None:
            return []
        kind = data.get("type")
        session = data.get("session_id")
        if kind == "system" and data.get("subtype") == "init" and isinstance(session, str):
            return [ToolEvent("conversation", data={"id": session})]
        if kind == "assistant":
            content = sub(data, "message").get("content")
            texts = [
                str(b["text"])
                for b in (content if isinstance(content, list) else [])
                if isinstance(b, dict) and isinstance(b.get("text"), str)
            ]
            return [ToolEvent("text", "".join(texts))] if texts else []
        if kind == "result":
            out: list[ToolEvent] = []
            if isinstance(session, str):
                out.append(ToolEvent("conversation", data={"id": session}))
            usage = sub(data, "usage")
            used = [usage.get("input_tokens"), usage.get("output_tokens")]
            if all(isinstance(n, int) for n in used):
                out.append(
                    ToolEvent("usage", data={"tokens": sum(n for n in used if isinstance(n, int))})
                )
            result = str(data.get("result") or "")
            if data.get("is_error"):
                out.append(ToolEvent("quota" if is_quota_text(result) else "error"))
            else:
                out.append(ToolEvent("end", result))
            return out
        return []

    def outcome(
        self, events: Sequence[ToolEvent], returncode: int, last_message: str | None
    ) -> PassOutcome:
        return summarize(events, returncode, self.name, last_message)

    def quota_probe(self) -> tuple[str, ...] | None:
        return None

    def reset_from_probe(self, stdout: str, model: str | None) -> str | None:
        return None

    def hook_command(self, payload: Mapping[str, object]) -> str | None:
        return shell_command(payload)

    def hook_reply(self, reasons: Sequence[str]) -> HookReply:
        return deny_stderr(reasons)

    def valid_conversation_id(self, value: str) -> bool:
        return is_uuid(value)
