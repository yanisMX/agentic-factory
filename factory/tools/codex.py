"""Adaptateur pur de la CLI Codex (`codex exec --json`)."""

from __future__ import annotations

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


class CodexAdapter:
    name = "codex"
    shell_tool_name = "Bash"  # nom de l'outil shell dans l'entrée du hook
    requires_delegate_env = True  # hook actif seulement sous FACTORY_DELEGATE
    hook_reads_tool_call = False

    def invocation(self, spec: PassSpec) -> Invocation:
        check_ids(spec, self.valid_conversation_id)
        sandbox = "read-only" if spec.read_only else "workspace-write"
        common = ["-c", 'approval_policy="never"']
        common += ["-c", "sandbox_workspace_write.network_access=false"]  # menace C7
        if spec.setting.model:
            common.append(f"--model={spec.setting.model}")
        if spec.setting.effort:
            common += ["-c", f'model_reasoning_effort="{spec.setting.effort}"']
        if spec.resume_id:  # `resume` n'accepte pas -s : la sandbox passe par -c
            argv = ["codex", "exec", "resume", spec.resume_id, "--json"]
            argv += ["-c", f'sandbox_mode="{sandbox}"', *common, "-o", spec.last_message_path, "-"]
        else:
            argv = ["codex", "exec", "--json", "-s", sandbox, "-C", spec.project, *common]
            argv += ["-o", spec.last_message_path, "-"]
        return Invocation(
            tuple(argv), spec.prompt, env_set(spec), env_drop("OPENAI_API_KEY", ("CODEX_API_KEY",))
        )

    def events(self, line: str) -> list[ToolEvent]:
        data = parse(line)
        if data is None:
            return []
        kind = data.get("type")
        if kind == "thread.started" and isinstance(data.get("thread_id"), str):
            return [ToolEvent("conversation", data={"id": data["thread_id"]})]
        if kind == "item.completed":
            item = sub(data, "item")
            if item.get("type") == "agent_message" and isinstance(item.get("text"), str):
                return [ToolEvent("text", str(item["text"]))]
        if kind == "turn.completed":
            usage = sub(data, "usage")
            used = [usage.get("input_tokens"), usage.get("output_tokens")]
            if all(isinstance(n, int) for n in used):
                return [
                    ToolEvent("usage", data={"tokens": sum(n for n in used if isinstance(n, int))})
                ]
        if kind in ("error", "turn.failed"):
            text = str(data.get("message") or sub(data, "error").get("message") or "")
            if data.get("codex_error_info") == "usage_limit_exceeded":
                return [ToolEvent("quota")]
            return [ToolEvent("quota" if is_quota_text(text) else "error")]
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
