"""Adaptateur pur de la CLI Antigravity (`agy -p`, flux stream-json)."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import datetime

from factory.tools.base import (
    HookReply,
    Invocation,
    PassOutcome,
    PassSpec,
    ToolEvent,
    check_ids,
    command_arg,
    env_drop,
    env_set,
    is_quota_text,
    is_uuid,
    parse,
    sub,
    summarize,
)


class AgyAdapter:
    name = "agy"
    shell_tool_name = "run_command"  # nom de l'outil shell dans l'entrée du hook
    requires_delegate_env = True  # hook actif seulement sous FACTORY_DELEGATE
    hook_reads_tool_call = True

    def invocation(self, spec: PassSpec) -> Invocation:
        check_ids(spec, self.valid_conversation_id)
        argv = ["agy", "--input-format", "stream-json", "--output-format", "stream-json", "-p", ""]
        argv += ["--mode", "plan" if spec.read_only else "auto", "--sandbox"]
        if spec.setting.model:
            argv += ["--model", spec.setting.model]
        if spec.setting.effort:
            argv += ["--effort", spec.setting.effort]
        if spec.resume_id:
            argv += ["--conversation", spec.resume_id]
        message = {"event": "user", "message": {"role": "user", "content": spec.prompt}}
        stdin = json.dumps(message, ensure_ascii=False) + "\n"
        return Invocation(tuple(argv), stdin, env_set(spec), env_drop("GEMINI_API_KEY"))

    def events(self, line: str) -> list[ToolEvent]:
        data = parse(line)
        if data is None:
            return []
        kind = data.get("event")
        if kind == "init" and isinstance(data.get("conversation_id"), str):
            return [ToolEvent("conversation", data={"id": data["conversation_id"]})]
        if kind == "step_update":
            delta = sub(data, "step_update").get("text_delta")
            return [ToolEvent("text", delta)] if isinstance(delta, str) and delta else []
        if kind == "result":
            result = sub(data, "result")
            out: list[ToolEvent] = []
            total = sub(result, "usage").get("total_tokens")
            if isinstance(total, int):
                out.append(ToolEvent("usage", data={"tokens": total}))
            if result.get("status") == "SUCCESS":
                out.append(ToolEvent("end", str(result.get("response") or "")))
            else:
                text = str(result.get("error") or "")
                out.append(ToolEvent("quota" if is_quota_text(text) else "error"))
            return out
        return []

    def outcome(
        self, events: Sequence[ToolEvent], returncode: int, last_message: str | None
    ) -> PassOutcome:
        out = summarize(events, returncode, self.name, last_message)
        if out.status != "ok":
            return out
        ends = [e.text for e in events if e.kind == "end"]
        if not ends:  # ok seulement après l'événement de fin
            return replace(out, status="error", report=None, detail="agy : pas d'événement de fin")
        fragments = "".join(e.text for e in events if e.kind == "text")
        return replace(out, report=ends[-1] or fragments or None)

    def quota_probe(self) -> tuple[str, ...] | None:
        return ("agy", "usage", "--json")

    def reset_from_probe(self, stdout: str, model: str | None) -> str | None:
        """Heure de remise à zéro du créneau épuisé le plus tardif (le modèle n'affine pas)."""
        data = parse(stdout)
        groups = sub(sub(data or {}, "command"), "data").get("groups")
        resets = []
        for group in groups if isinstance(groups, list) else []:
            buckets = group.get("buckets") if isinstance(group, dict) else None
            for bucket in buckets if isinstance(buckets, list) else []:
                if not isinstance(bucket, dict):
                    continue
                left, reset = bucket.get("remaining_fraction"), bucket.get("reset_time")
                if isinstance(left, int | float) and left <= 0 and isinstance(reset, str):
                    try:
                        datetime.fromisoformat(reset)
                    except ValueError:
                        continue  # revue finale : texte libre refusé, comme parse_reply
                    resets.append(reset)
        return max(resets) if resets else None

    def hook_command(self, payload: Mapping[str, object]) -> str | None:
        return command_arg(sub(sub(payload, "toolCall"), "args"), "CommandLine")

    def hook_reply(self, reasons: Sequence[str]) -> HookReply:
        reason = "; ".join(reasons) or "commande refusée"
        return HookReply(0, json.dumps({"decision": "deny", "reason": reason}), "")

    def valid_conversation_id(self, value: str) -> bool:
        return is_uuid(value)
