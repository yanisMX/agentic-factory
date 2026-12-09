"""Interface commune des adaptateurs d'outil, pure (contenu au ticket 05).

Module à part : les adaptateurs importent ces types sans importer factory.tools,
qui les indexe (sinon import circulaire).
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol

from factory.roles import RoleSetting


@dataclass(frozen=True)
class PassSpec:
    """Ce qu'il faut lancer, sans détail d'outil."""

    project: str
    feature: str
    ticket: str
    role: str
    setting: RoleSetting
    read_only: bool
    prompt: str
    resume_id: str | None  # None = conversation neuve
    session_id: str | None  # identifiant choisi d'avance (Claude Code seul)
    scratch_dir: str  # écrivable par un rôle en lecture seule
    last_message_path: str  # fichier de -o (Codex)
    hook_command: str  # lanceur factory-hook, pour pre-bash


@dataclass(frozen=True)
class Invocation:
    argv: tuple[str, ...]
    stdin: str | None
    env_set: Mapping[str, str]  # FACTORY_TOOL, FACTORY_MODEL, FACTORY_DELEGATE
    env_drop: tuple[str, ...]  # motifs de variables à retirer


@dataclass(frozen=True)
class ToolEvent:
    """Événement du flux d'une CLI, réutilisable par Studio."""

    kind: str  # text | tool_call | tool_result | usage | conversation | end | quota | error
    text: str = ""
    data: Mapping[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class PassOutcome:
    status: str  # ok | quota | error
    report: str | None
    conversation_id: str | None
    tokens: int | None  # None = inconnu, jamais 0 par défaut
    reset_at: str | None  # ISO 8601 UTC, si l'outil la donne
    detail: str  # une ligne, sans contenu du modèle


@dataclass(frozen=True)
class HookReply:
    code: int
    stdout: str
    stderr: str


class ToolAdapter(Protocol):
    name: str

    def invocation(self, spec: PassSpec) -> Invocation: ...

    def events(self, line: str) -> list[ToolEvent]: ...  # une ligne du flux

    def outcome(
        self, events: Sequence[ToolEvent], returncode: int, last_message: str | None
    ) -> PassOutcome: ...

    def quota_probe(self) -> tuple[str, ...] | None: ...  # agy : ("agy", "usage", "--json")

    def reset_from_probe(self, stdout: str, model: str | None) -> str | None: ...

    def hook_command(self, payload: Mapping[str, object]) -> str | None: ...

    def hook_reply(self, reasons: Sequence[str]) -> HookReply: ...

    def valid_conversation_id(self, value: str) -> bool: ...


class HookDeclarations(Protocol):
    """Ce que chaque adaptateur déclare pour le hook `pre-bash` (lu par `factory.hook`)."""

    shell_tool_name: str  # nom de l'outil shell dans l'entrée du hook
    requires_delegate_env: bool  # le hook ne s'applique que sous FACTORY_DELEGATE


# --- Aides communes des adaptateurs ---------------------------------------------

_UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
_SECRETS = ("SSH_AUTH_SOCK", "GH_TOKEN", "GITHUB_TOKEN", "FACTORY_DELEGATE_SOCKET")


def is_uuid(value: str) -> bool:
    return _UUID.fullmatch(value) is not None


def parse(line: str) -> dict[str, object] | None:
    """Une ligne de flux : un objet JSON, sinon None (jamais d'exception)."""
    try:
        data = json.loads(line)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def sub(data: Mapping[str, object], key: str) -> dict[str, object]:
    value = data.get(key)
    return value if isinstance(value, dict) else {}


def _all_but(kept: Sequence[str], suffix: str) -> list[str]:
    """Motifs de tout nom en `*suffix` sauf les noms de `kept` (de la forme `<préfixe>suffix`)."""
    prefixes = [k.removesuffix(suffix) for k in kept if k.endswith(suffix)]
    if not prefixes:
        return [f"*{suffix}"]
    nodes = {p[:i] for p in prefixes for i in range(len(p))}  # préfixes propres, vide compris
    out = [n + suffix for n in sorted(nodes) if n not in prefixes]
    for node in sorted(nodes):  # à chaque position, tout caractère qui n'en continue aucun
        nexts = {p[len(node)] for p in prefixes if p.startswith(node) and len(p) > len(node)}
        out.append(f"{node}[!{''.join(sorted(nexts))}]*{suffix}")
    return out + [p + "?*" + suffix for p in prefixes]


def env_drop(own_key: str, keep: Sequence[str] = ()) -> tuple[str, ...]:
    """Motifs fnmatch des variables à retirer, sauf `own_key` et `keep` (identifiants de l'outil).

    Une variable qui prolonge le nom d'un identifiant gardé est retirée aussi.
    """
    kept = (own_key, *keep)
    patterns = [*_SECRETS, *_all_but(kept, "_API_KEY"), *_all_but(kept, "_TOKEN")]
    return (*patterns, "*_SECRET*", *(f"{k}?*" for k in kept))


def check_ids(spec: PassSpec, valid: Callable[[str], bool]) -> None:
    """Refuse un identifiant de reprise ou de session mal formé (menaces C3 et C4)."""
    for value in (spec.resume_id, spec.session_id):
        if value is not None and not valid(value):
            raise ValueError("identifiant de conversation invalide")


def env_set(spec: PassSpec) -> dict[str, str]:
    return {
        "FACTORY_TOOL": spec.setting.tool,
        "FACTORY_MODEL": spec.setting.model or "",
        "FACTORY_DELEGATE": "1",
    }


def summarize(
    events: Sequence[ToolEvent], returncode: int, tool: str, last_message: str | None
) -> PassOutcome:
    """Issue commune : quota > erreur > ok. Le détail ne reprend jamais le texte du modèle."""
    conversation = None
    reset_at = None
    tokens: int | None = None
    report = None
    failed = returncode != 0
    quota = False
    for event in events:
        if event.kind == "conversation":
            conversation = str(event.data["id"])
        elif event.kind == "usage":
            tokens = (tokens or 0) + int(str(event.data["tokens"]))
        elif event.kind == "text" or event.kind == "end" and event.text:
            report = event.text
        elif event.kind == "quota":
            quota = True
            reset_at = str(event.data["reset_at"]) if event.data.get("reset_at") else reset_at
        elif event.kind == "error":
            failed = True
    if quota:
        return PassOutcome("quota", None, conversation, tokens, reset_at, f"{tool} : quota épuisé")
    if failed:
        return PassOutcome(
            "error", None, conversation, tokens, None, f"{tool} : échec (code {returncode})"
        )
    return PassOutcome(
        "ok",
        last_message if last_message is not None else report,
        conversation,
        tokens,
        None,
        f"{tool} : ok",
    )


def is_quota_text(text: str) -> bool:
    low = text.lower()
    return "usage limit" in low or "exhausted your quota" in low or "usage_limit" in low


def deny_stderr(reasons: Sequence[str]) -> HookReply:
    """Refus de Claude Code et de Codex : code 2, raisons sur la sortie d'erreur."""
    return HookReply(2, "", "; ".join(reasons) or "commande refusée")


def command_arg(args: Mapping[str, object], key: str) -> str | None:
    """Commande shell : None si absente (pas un outil shell), ValueError si illisible (C18)."""
    if key not in args:
        return None
    command = args[key]
    if not isinstance(command, str):
        raise ValueError("commande shell illisible")
    return command


def shell_command(payload: Mapping[str, object]) -> str | None:
    return command_arg(sub(payload, "tool_input"), "command")
