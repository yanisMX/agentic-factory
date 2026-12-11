"""factory delegate : prépare un passage délégué, le lance, puis le termine (ticket 06)."""

from __future__ import annotations

import re
import shlex
import tomllib
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from factory import (
    conversations,
    gitops,
    journal,
    lock,
    pending,
    prompt,
    roles,
    roles_store,
    runner,
    safe_io,
    snapshot,
    tools,
)
from factory.install import LAUNCHER
from factory.launch import LaunchResult, timeout_seconds
from factory.machine import READ_ONLY_ROLES, role_of
from factory.next_step import Step, plan_step
from factory.snapshot import DEFAULT_FACTORY_ROOT
from factory.tools import VERSIONS, PassSpec

BINARIES = {"claude-code": "claude", "codex": "codex", "agy": "agy"}
_ANSI = re.compile(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b\[[0-?]*[ -/]*[@-~]|\x1b[@-Z\\-_]")
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


@dataclass(frozen=True)
class Prepared:
    spec: PassSpec
    step: Step
    report_path: Path  # .factory/delegate/<feature>-<ticket>-<n>.md
    n: int
    substituted: bool  # --tool ou --model différent de la table
    table_tool: str = ""  # outil de la table, pour la ligne « substitution »
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class DelegateResult:
    exit_code: int  # 0 rapport écrit, 75 quota, 1 erreur ou durée dépassée
    message: str  # chemin du rapport, ou raison ; heure de remise à zéro


class DelegateRefused(Exception):
    """Passage refusé avant tout lancement (code 1)."""


def _delegate_dir(project: Path) -> Path:
    return project / ".factory" / "delegate"


def _next_n(project: Path, feature: str, ticket: str) -> int:
    pattern = re.compile(rf"{re.escape(feature)}-{re.escape(ticket)}-(\d+)\.(?:md|log)")
    found = [
        int(m.group(1))
        for p in _delegate_dir(project).glob(f"{feature}-{ticket}-*")
        if (m := pattern.fullmatch(p.name))
    ]
    return max(found, default=0) + 1


def prepare(
    project: Path,
    feature: str,
    ticket: str,
    tool: str | None = None,
    model: str | None = None,
    factory_root: Path = DEFAULT_FACTORY_ROOT,
) -> Prepared:
    """Relit l'étape, résout le réglage, construit le prompt ; lève DelegateRefused."""
    project = project.resolve()
    pend = _delegate_dir(project) / "pending"
    if pend.is_symlink() or (pend.exists() and not pend.is_dir()):
        raise DelegateRefused(f"{pend} est un lien ou n'est pas un dossier : passage refusé")
    for link in (_delegate_dir(project), _delegate_dir(project) / "tmp"):
        if link.is_symlink():  # l'agent écrit dans `.factory/` : jamais à travers un lien
            raise DelegateRefused(f"{link} est un lien symbolique : passage refusé")
    try:
        gitops.git(project, "check-ignore", "-q", ".factory/delegate/x")
    except gitops.GitError as exc:
        raise DelegateRefused(
            "`.factory/` n'est pas ignoré par Git : ajoute `.factory/` à `.gitignore` et commite"
        ) from exc
    step = plan_step(project, feature)
    if not isinstance(step, Step) or step.ticket != ticket:
        current = f"étape en cours : {step.ticket}" if isinstance(step, Step) else step.reason
        raise DelegateRefused(f"le ticket {ticket} n'est pas l'étape en cours ({current})")
    snap = snapshot.load(project)
    if (
        snap is None
        or (snap.feature, snap.ticket) != (feature, ticket)
        or snap.head != gitops.head(project)
    ):
        raise DelegateRefused(
            f"pas d'instantané à jour pour {feature}/{ticket} : lancer factory next"
        )
    if snap.delegated_n is not None and snap.delegated_status is None:
        raise DelegateRefused("un passage délégué est déjà en cours : délégation imbriquée refusée")
    role = role_of(step.agent)
    try:
        table = roles_store.load(project)
        setting = roles.effective(table, role, tool, model)
        roles.validate(role, setting.tool, setting.model, setting.effort, setting.timeout_minutes)
    except (roles.RoleError, tomllib.TOMLDecodeError) as exc:
        raise DelegateRefused(str(exc)) from exc
    if tool is None and not roles.is_delegated(setting):  # --tool claude-code = relais
        raise DelegateRefused(f"le rôle {role} est tenu par claude-code : lancer l'outil Agent")
    warnings = _check_version(project, setting.tool)
    stored = conversations.load(project, feature, ticket, role)
    last = next(iter(gitops.factory_commits(project, feature, ticket)), (None, None))[1]
    resume = conversations.should_resume(step.phase, last, stored, setting.tool)
    if (
        stored
        and stored.tool == setting.tool
        and not tools.ADAPTERS[setting.tool].valid_conversation_id(stored.conversation_id)
    ):
        warnings += ("conversation enregistrée invalide : conversation neuve",)
    agent_file = factory_root / "agents" / f"{step.agent}.md"
    if not agent_file.is_file():
        raise DelegateRefused(f"consignes du rôle introuvables : {agent_file}")
    n = _next_n(project, feature, ticket)
    stem = f"{feature}-{ticket}-{n}"
    tmp = _delegate_dir(project) / "tmp"
    read_only = role in READ_ONLY_ROLES
    scratch = str(tmp / f"{stem}-scratch")
    skills_root = str(Path.home() / ".claude" / "skills")
    spec = PassSpec(
        project=str(project),
        feature=feature,
        ticket=ticket,
        role=role,
        setting=setting,
        read_only=read_only,
        prompt=prompt.build(
            agent_file.read_text(encoding="utf-8"),
            step,
            red_commit=step.red_commit,
            skills_root=skills_root,
            scratch_dir=scratch if read_only else None,
        ),
        resume_id=stored.conversation_id if resume and stored else None,
        session_id=str(uuid.uuid4()) if setting.tool == "claude-code" else None,
        scratch_dir=scratch,
        last_message_path=str(tmp / f"{stem}.md"),
        hook_command=f"{shlex.quote(str(Path.home() / '.claude' / LAUNCHER))} pre-bash",
    )
    return Prepared(
        spec,
        step,
        _delegate_dir(project) / f"{stem}.md",
        n,
        (setting.tool, setting.model) != (table[role].tool, table[role].model),
        table[role].tool,
        warnings,
    )


def _check_version(project: Path, tool: str) -> tuple[str, ...]:
    binary = BINARIES[tool]
    try:
        result = runner.run(project, binary, "--version")
    except OSError:
        result = None
    if result is None or result.returncode != 0:
        raise DelegateRefused(f"CLI introuvable ou en échec : {binary} --version")
    if VERSIONS[tool] in result.output:
        return ()
    return (f"version de {binary} différente de celle vérifiée ({VERSIONS[tool]})",)


def _log(prepared: Prepared, project: Path, action: str, state: str) -> None:
    spec = prepared.spec
    journal.append(
        project,
        f"{spec.feature}/{spec.ticket}",
        prepared.step.phase,
        action,
        state,
        spec.setting.tool,
        spec.setting.model or "défaut",
    )


def start(project: Path, prepared: Prepared) -> None:
    """Ligne de lancement au journal, et passage noté au verrou (jusqu'à la durée maximale)."""
    project = project.resolve()
    spec = prepared.spec
    prepared.report_path.parent.mkdir(parents=True, exist_ok=True)  # le courtier y écrit aussi
    _log(prepared, project, f"delegate : lancement du rôle {spec.role}", "en cours")
    if prepared.substituted:
        _log(
            prepared,
            project,
            f"substitution : {prepared.table_tool} → {spec.setting.tool}",
            "ce passage seul",
        )
    for warning in prepared.warnings:
        _log(prepared, project, f"avertissement : {warning}", "-")
    deadline = datetime.now() + timedelta(seconds=timeout_seconds(spec.setting))
    lock.set_delegation(project, spec.role, spec.setting.tool, spec.setting.model, deadline)
    snapshot.mark_delegated(project, prepared.n)  # dans l'instantané protégé : non forgeable


def clean_report(text: str) -> str:
    """Sans séquence ANSI ni caractère de contrôle, saut de ligne et tabulation exceptés."""
    return _CONTROL.sub("", _ANSI.sub("", text))


def _pass_tokens(project: Path, prepared: Prepared, tokens: int | None) -> int | None:
    """Jetons du passage : pour une reprise Codex, le total du fil moins le dernier total noté."""
    spec = prepared.spec
    if tokens is None or spec.setting.tool != "codex" or spec.resume_id is None:
        return tokens
    stored = conversations.load(project, spec.feature, spec.ticket, spec.role)
    if stored is None or stored.tokens is None or stored.tokens > tokens:
        return None  # total incohérent : inconnu plutôt qu'un chiffre faux
    return tokens - stored.tokens


def _write_pending(
    project: Path, prepared: Prepared, status: str, result: LaunchResult, tokens: int | None
) -> None:
    spec = prepared.spec
    snapshot.mark_status(project, status)  # le statut qui fait foi : dans l'instantané protégé
    snap = snapshot.load(project)
    pending.write(
        project,
        spec.feature,
        spec.ticket,
        snap.head if snap else gitops.head(project),
        {
            "status": status,
            "tool": spec.setting.tool,
            "model": spec.setting.model,
            "tokens": tokens,
            "duration_ms": result.duration_ms,
            "n": prepared.n,
        },
    )


def finish(project: Path, prepared: Prepared, result: LaunchResult) -> DelegateResult:
    """Rapport, passage en attente, journal, verrou, code de sortie."""
    project = project.resolve()
    outcome = result.outcome
    lock.clear_delegation(project)
    for link in (
        project / ".factory",
        _delegate_dir(project),
        _delegate_dir(project) / "tmp",
        _delegate_dir(project) / "pending",
    ):
        if link.is_symlink():  # reposé pendant le passage : aucune écriture à travers (revue 06-2)
            return DelegateResult(1, f"{link} est un lien symbolique : rapport refusé")
    prepared.report_path.parent.mkdir(parents=True, exist_ok=True)  # lanceur sans dossier local
    # Le rapport vient de la sortie de la CLI : un fichier écrit par l'agent est écrasé (C11).
    prepared.report_path.unlink(missing_ok=True)
    # Le total Codex se lit avant que `conversations.save` l'écrase ; le passage en attente de
    # l'agent est remplacé dans tous les cas (C12).
    tokens = _pass_tokens(project, prepared, outcome.tokens)
    if result.timed_out:
        _write_pending(project, prepared, "timeout", result, tokens)
        _log(prepared, project, "delegate : fin", "durée dépassée")
        return DelegateResult(1, "durée maximale dépassée : la CLI et ses processus sont tués")
    if outcome.status == "quota":
        _write_pending(project, prepared, "quota", result, tokens)
        _log(prepared, project, "delegate : fin", "quota épuisé")
        when = f" ; remise à zéro : {outcome.reset_at}" if outcome.reset_at else ""
        return DelegateResult(75, f"quota épuisé ({prepared.spec.setting.tool}){when}")
    if outcome.status != "ok" or not outcome.report:
        _write_pending(project, prepared, "error", result, tokens)
        _log(prepared, project, "delegate : fin", "erreur")
        return DelegateResult(1, f"passage en erreur : {outcome.detail or 'aucun rapport'}")
    safe_io.write_text_atomic(prepared.report_path, clean_report(outcome.report))
    _write_pending(project, prepared, "ok", result, tokens)
    if outcome.conversation_id:
        spec = prepared.spec
        conv = conversations.Conversation(
            spec.setting.tool, outcome.conversation_id, prepared.step.phase, outcome.tokens
        )
        conversations.save(project, spec.feature, spec.ticket, spec.role, conv)
    else:  # passage neuf sans identifiant : l'ancienne entrée ne doit plus servir
        spec = prepared.spec
        conversations.remove(project, spec.feature, spec.ticket, spec.role)
    _log(prepared, project, "delegate : fin", "ok")
    return DelegateResult(0, str(prepared.report_path))
