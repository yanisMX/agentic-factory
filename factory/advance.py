"""advance : seul chemin de transition d'un ticket (garde-fou, commit, statut)."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path

from factory import gitops, journal, lock, mockup, pending, runner, snapshot, vault
from factory.guards import FINAL, Verdict, build_context, check
from factory.machine import (
    ARCHITECT,
    ARCHITECT_KINDS,
    FEATURE_AGENTS,
    AttemptFailed,
    Event,
    GuardPassed,
    Progress,
    ReviewRead,
    agent_for,
    architect_transition,
    next_feature_phase,
    transition,
)
from factory.next_step import feature_dir
from factory.reviews import (
    ReviewFormatError,
    expected_feature_file,
    expected_review,
    parse_integration,
    parse_qa,
    parse_review,
    review_number,
    reviews_dir,
)
from factory.snapshot import DEFAULT_FACTORY_ROOT
from factory.state import (
    CLOSED,
    FeatureState,
    effective_feature_phase,
    load_state,
    save_state,
    status_for,
)
from factory.tickets import load_tickets, set_status

# Phase de travail → libellé de base inscrit dans le commit, et titre du commit.
_COMMIT_PHASE = {
    "ready": "red",
    "tests-fix": "tests-fix",
    "code": "green",
    "review": "review",
    "security-review": "security",
}
_TITLE = {
    "docs": "documentation",
    "prep": "types d'interface",
    "red": "tests nouveaux",
    "tests-fix": "correction des tests",
    "green": "implémentation",
    "review": "review",
    "security": "review de sécurité",
}


@dataclass(frozen=True)
class AdvanceResult:
    ok: bool
    phase: str
    reasons: list[str] = field(default_factory=list)
    commit: str | None = None
    summary: str = ""


def _early_refusal(project: Path, feature: str, ticket: str) -> AdvanceResult | None:
    """Refus sans tentative : ticket inconnu, Status incohérent, phase non gérée."""
    fdir = feature_dir(project, feature)
    tickets = {t.num: t for t in load_tickets(fdir)}
    state = load_state(fdir, list(tickets.values()))
    if ticket not in state.tickets:
        return AdvanceResult(False, "?", [f"ticket {ticket} inconnu dans {feature}"])
    progress = state.tickets[ticket].progress
    t = tickets[ticket]
    expected = status_for(progress.phase)
    if t.status != expected:
        return AdvanceResult(
            False,
            progress.phase,
            [
                f"Status du ticket « {t.status} » incohérent avec la phase « {progress.phase} » "
                f"(attendu « {expected} ») : statut modifié hors d'advance"
            ],
        )
    architect = t.kind in ARCHITECT_KINDS and progress.phase == "ready"
    if architect or (agent_for(progress.phase) and _COMMIT_PHASE.get(progress.phase)):
        return None
    return AdvanceResult(
        False, progress.phase, [f"advance ne gère pas la phase {progress.phase!r}"]
    )


def advance(
    project: Path,
    feature: str,
    ticket: str,
    factory_root: Path | None = None,
    tokens: int | None = None,
    duration_ms: int | None = None,
) -> AdvanceResult:
    problems = usage_problems(tokens, duration_ms)
    if problems:
        return AdvanceResult(False, "?", problems)
    snap = snapshot.load(project)
    special = ticket in (mockup.MOCKUP, FINAL)
    if not special:
        early = _early_refusal(project, feature, ticket)
        if early is not None:  # refus sans tentative : le passage en attente reste pour le suivant
            return early
    passage = pending.take(
        project,
        feature,
        ticket,
        snap.head if snap else None,
        snap.delegated_n if snap else None,
        snap.delegated_status if snap else None,
    )
    quota_key = f"{feature}/{ticket}"
    if passage is not None and passage.status == "quota":
        free = snapshot.quota_refusals(project, quota_key)
        if special or free < MAX_FREE_QUOTAS:  # au-delà, le refus compte (faux quota, C12)
            if not special:
                snapshot.set_quota_refusals(project, quota_key, free + 1)
            return AdvanceResult(False, "?", [QUOTA_MESSAGE])
    quota_capped = passage is not None and passage.status == "quota"
    interrupted = passage is not None and passage.status != "ok"
    if interrupted and special:
        return AdvanceResult(False, "?", [INTERRUPTED_MESSAGE])
    if passage is not None:  # les valeurs données à la main priment
        tokens = passage.tokens if tokens is None else tokens
        duration_ms = passage.duration_ms if duration_ms is None else duration_ms
    usage = usage_trailers(tokens, duration_ms, passage.tool if passage else _lock_tool(project))
    if ticket == mockup.MOCKUP:
        return _advance_mockup(project, feature, usage)
    if ticket == FINAL:
        return _advance_feature(project, feature, factory_root or DEFAULT_FACTORY_ROOT, usage)
    fdir = feature_dir(project, feature)
    tickets = {t.num: t for t in load_tickets(fdir)}
    state = load_state(fdir, list(tickets.values()))
    record = state.tickets[ticket]
    progress = record.progress
    t = tickets[ticket]
    agent = agent_for(progress.phase)
    label = _COMMIT_PHASE.get(progress.phase)
    architect = t.kind in ARCHITECT_KINDS and progress.phase == "ready"
    step = architect_transition if architect else transition
    if architect:
        agent, label = ARCHITECT, t.kind
    if agent is None or label is None:  # déjà refusé par _early_refusal ; sert le typage
        return AdvanceResult(False, progress.phase, ["phase non gérée"])

    ctx = build_context(project, feature, ticket, agent, factory_root or DEFAULT_FACTORY_ROOT)
    verdict = check(agent, ctx)
    event: Event = GuardPassed()
    if verdict.ok and interrupted:  # même si le garde-fou passerait
        verdict = Verdict(False, [INTERRUPTED_MESSAGE])
    if quota_capped:  # le refus quota compte une tentative : on nomme le plafond
        verdict = Verdict(False, [*verdict.reasons, QUOTA_CAP_MESSAGE])
    if verdict.ok and label in ("review", "security"):
        verdict, event = _read_review(project, feature, ticket, label, progress)

    if not verdict.ok:
        new = step(progress, AttemptFailed())
        snapshot.set_quota_refusals(project, quota_key, 0)  # une tentative comptée
        state.tickets[ticket] = replace(record, progress=new)
        paths = [_rel(project, save_state(fdir, state))]
        if status_for(new.phase) != t.status:
            set_status(t.path, status_for(new.phase))
            paths.append(_rel(project, t.path))
        phase_label = "blocked" if new.phase == "blocked" else f"attempt-{new.attempts}"
        paths.append(
            _rel(
                project,
                journal.append(
                    project,
                    f"{feature}/{ticket}",
                    progress.phase,
                    f"advance refusé ({phase_label}, raisons dans le commit)",
                    new.phase,
                ),
            )
        )
        message = _message(
            feature,
            ticket,
            phase_label,
            f"passage de {agent} refusé",
            "\n".join(verdict.reasons),
            agent,
            usage,
        )
        sha = gitops.commit_paths(project, message, paths)
        return AdvanceResult(False, new.phase, verdict.reasons, sha, message.splitlines()[0])

    new = step(progress, event)
    snapshot.set_quota_refusals(project, quota_key, 0)  # passage accepté
    state.tickets[ticket] = replace(record, progress=new)
    save_state(fdir, state)
    set_status(t.path, status_for(new.phase))
    title = _TITLE[label]
    body = f"Garde-fou de {agent} validé."
    if label == "tests-fix":
        done = sum(
            1 for _, ph in gitops.factory_commits(project, feature, ticket) if ph.startswith(label)
        )
        label = f"tests-fix-{done + 1}"
    elif label in ("review", "security"):
        label = f"{label}-{review_number(project, feature, ticket, progress)}"
    if isinstance(event, ReviewRead):
        body = f"Verdict : {event.verdict} → phase {new.phase}."
    message = _message(feature, ticket, label, title, body, agent, usage)
    journal.append(
        project, f"{feature}/{ticket}", progress.phase, f"advance accepté ({label})", new.phase
    )
    sha = gitops.commit_all(project, message)
    return AdvanceResult(True, new.phase, [], sha, message.splitlines()[0])


def _advance_mockup(project: Path, feature: str, usage: str) -> AdvanceResult:
    """Maquette construite : make check vert, puis commit ; l'utilisateur valide ensuite."""
    fdir = feature_dir(project, feature)
    state = load_state(fdir, load_tickets(fdir))
    if not mockup.is_site(fdir) or state.mockup_done:
        return AdvanceResult(False, "?", ["pas de maquette à faire avancer"])
    reasons = journal.append_only_violations(project)
    check_run = runner.run(project, "make", "check")
    if check_run.returncode != 0:
        tail = " | ".join(check_run.output.strip().splitlines()[-5:])
        reasons.append(f"make check est rouge : {tail}")
    if reasons:
        journal.append(project, f"{feature}/{mockup.MOCKUP}", mockup.MOCKUP, "advance refusé", "-")
        return AdvanceResult(False, mockup.MOCKUP, reasons)
    state.mockup_done = True
    save_state(fdir, state)
    journal.append(
        project, f"{feature}/{mockup.MOCKUP}", mockup.MOCKUP, "advance accepté", "validation"
    )
    message = _message(
        feature, mockup.MOCKUP, mockup.MOCKUP, "maquette", "Maquette à valider.",
        mockup.DEVELOPER, usage,
    )  # fmt: skip
    sha = gitops.commit_all(project, message)
    return AdvanceResult(True, "validation", [], sha, message.splitlines()[0])


def _advance_feature(
    project: Path, feature: str, factory_root: Path, usage: str = ""
) -> AdvanceResult:
    fdir = feature_dir(project, feature)
    state = load_state(fdir, load_tickets(fdir))
    if not all(rec.progress.phase in CLOSED for rec in state.tickets.values()):
        return AdvanceResult(False, "?", ["des tickets ne sont pas terminés : pas de phase finale"])
    phase = effective_feature_phase(state)
    agent = FEATURE_AGENTS.get(phase)
    if agent is None:
        return AdvanceResult(
            False, phase, [f"aucune phase de fonctionnalité à faire avancer ({phase})"]
        )
    verdict = check(agent, build_context(project, feature, FINAL, agent, factory_root))
    accepted = True
    path = expected_feature_file(project, feature, phase, state)
    if verdict.ok and path is not None:
        if not path.exists():
            verdict = Verdict(False, [f"fichier attendu absent : {_rel(project, path)}"])
        else:
            try:
                if phase == "final-review" and mockup.is_site(fdir):
                    missing = mockup.missing_review_sections(path)
                    if missing:
                        raise ReviewFormatError(
                            f"{path.name} : section(s) absente(s) : {', '.join(missing)} "
                            "(revue finale d'un site : code et sécurité, interface, accessibilité)"
                        )
                if phase in ("final-security", "final-review"):
                    accepted = parse_review(path).status == "clean"
                    journal.append(
                        project,
                        f"{feature}/{FINAL}",
                        phase,
                        f"revue {_rel(project, path)} lue",
                        "clean" if accepted else "blocking",
                    )
                elif phase == "acceptance":
                    accepted = parse_qa(path) == "pass"
                else:
                    accepted = parse_integration(path) == "ready"
            except ReviewFormatError as exc:
                verdict = Verdict(False, [str(exc)])
    if not verdict.ok:
        journal.append(project, f"{feature}/{FINAL}", phase, "advance refusé", phase)
        return AdvanceResult(False, phase, verdict.reasons)

    new = next_feature_phase(phase, accepted, light=state.light)
    if phase == "final-review" and not accepted:
        # v2, ticket 05 : la 1re revue finale bloquante écrit le ticket de correction
        # groupé ; la 2e arrête la fonctionnalité pour une décision humaine.
        if state.final_cycles + 1 >= MAX_FINAL_REVIEWS:
            new = "blocked"
        elif path is not None:
            _write_correction_ticket(fdir, path)
    if phase == "final-security":
        state.final_cycles += 1
        label, title = f"final-security-{state.final_cycles}", "sécurité finale"
    elif phase == "final-review":
        state.final_cycles += 1
        label, title = f"final-review-{state.final_cycles}", "revue finale"
    elif phase == "acceptance":
        state.qa_cycles += 1
        label, title = f"qa-{state.qa_cycles}", "acceptation"
    else:
        state.integration_cycles += 1
        label, title = f"integration-{state.integration_cycles}", "intégration"
    if new == "needs-ticket":
        state.tickets_at_block = len(state.tickets)
    state.feature_phase = new
    save_state(fdir, state)
    if new == "done":
        synthesis = _synthesis(project, feature, state)
        journal.append_block(project, synthesis)
        if vault.record_synthesis(project, synthesis) is None:
            journal.append(
                project, f"{feature}/{FINAL}", "done",
                "coffre Obsidian non configuré : synthèse gardée au journal seul", "-",
            )  # fmt: skip
    body = f"Verdict : {'accepté' if accepted else 'refusé'} → phase de fonctionnalité {new}."
    message = _message(feature, FINAL, label, title, body, agent, usage)
    journal.append(project, f"{feature}/{FINAL}", phase, f"advance accepté ({label})", new)
    sha = gitops.commit_all(project, message)
    return AdvanceResult(True, new, [], sha, message.splitlines()[0])


MAX_FINAL_REVIEWS = 2


def _write_correction_ticket(fdir: Path, review_path: Path) -> Path:
    """Ticket de correction groupé : un critère par défaut bloquant de la revue finale."""
    tickets = load_tickets(fdir)
    num = f"{max((int(t.num) for t in tickets), default=0) + 1:02d}"
    defects = parse_review(review_path).blocking
    criteria = "\n".join(
        f"{i}. {f'[{d.section}] ' if d.section else ''}{d.text}" for i, d in enumerate(defects, 1)
    )
    text = (
        f"# {num}: correction de la revue finale\n\n"
        "Status: ready\nBlocked by: None\nSecurity boundary: no\n\n"
        "## Ce que livre ce ticket\n"
        f"Corrige les défauts bloquants de `{review_path.name}`, écrit par advance.\n\n"
        f"## Critères\n{criteria}\n"
    )
    path = fdir / "tickets" / f"{num}-correction-revue-finale.md"
    path.write_text(text, encoding="utf-8")
    return path


def _synthesis(project: Path, feature: str, state: FeatureState) -> str:
    """Bloc de 5 lignes : livré, décisions, dette, revues finales, temps."""
    done = sorted(num for num, rec in state.tickets.items() if rec.progress.phase == "done")
    reviews = sorted(reviews_dir(project, feature).glob("final-*.md"))
    blocking = 0
    for review in reviews:
        try:
            blocking += len(parse_review(review).blocking)
        except ReviewFormatError:
            continue
    minutes = journal.feature_minutes(project, feature)
    debt = gitops.shortcut_markers(project)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    return (
        f"### Synthèse : {feature} ({stamp})\n"
        f"- Livré : {len(done)} tickets ({', '.join(done)})\n"
        f"- Décisions : {journal.feature_notes(project, feature)} notes au journal\n"
        f"- Dette : {debt} marqueurs `shortcut:` dans le dépôt\n"
        f"- Revues finales : {len(reviews)} passages, {blocking} défauts bloquants\n"
        f"- Temps : {'inconnu' if minutes is None else f'{minutes} min'} depuis la première "
        "ligne de la fonctionnalité au journal\n"
    )


def _read_review(
    project: Path, feature: str, ticket: str, kind: str, progress: Progress
) -> tuple[Verdict, Event]:
    path = expected_review(project, feature, ticket, progress)
    assert path is not None
    if not path.exists():
        missing = f"fichier de review attendu absent : {_rel(project, path)}"
        return Verdict(False, [missing]), GuardPassed()
    try:
        review = parse_review(path)
    except ReviewFormatError as exc:
        return Verdict(False, [str(exc)]), GuardPassed()
    journal.append(
        project,
        f"{feature}/{ticket}",
        progress.phase,
        f"revue {_rel(project, path)} lue",
        review.status,
    )
    return Verdict(True), ReviewRead(kind, review.status, review.targets_tests)


def _rel(project: Path, path: Path) -> str:
    return str(path.relative_to(project))


def _message(
    feature: str, ticket: str, phase: str, title: str, body: str, agent: str, usage: str = ""
) -> str:
    return (
        f"factory({ticket}): {phase} — {title}\n\n{body}\n\n"
        f"Factory-Agent: {agent}\nFactory-Ticket: {ticket}\nFactory-Phase: {phase}\n"
        f"Factory-Feature: {feature}\n{usage}"
    )


MAX_FREE_QUOTAS = 3
QUOTA_MESSAGE = "quota épuisé : attendre ou factory delegate --tool"
QUOTA_CAP_MESSAGE = f"plafond de {MAX_FREE_QUOTAS} refus quota sans tentative atteint"
INTERRUPTED_MESSAGE = "passage délégué interrompu"


def usage_problems(tokens: object, duration_ms: object) -> list[str]:
    """Usage d'un passage (lu dans la notification de l'agent) : entier positif ou absent."""
    problems = []
    for name, value in (("--tokens", tokens), ("--duration-ms", duration_ms)):
        if value is None:
            continue
        if type(value) is not int or value < 0:
            problems.append(f"{name} doit être un entier positif ou nul, reçu {value!r}"[:120])
    return problems


def _lock_tool(project: Path) -> str | None:
    """Outil du détenteur du verrou (`outil/modèle`), pour un passage sans délégation."""
    try:
        held = lock.read(project)
    except (OSError, ValueError, KeyError):
        return None
    tool = held.holder.split("/")[0] if held else None
    return tool if tool and tool != journal.UNKNOWN and pending.valid_tool(tool) else None


def usage_trailers(tokens: int | None, duration_ms: int | None, tool: str | None = None) -> str:
    lines = f"Factory-Tool: {tool}\n" if tool else ""
    if tokens is not None:
        lines += f"Factory-Tokens: {tokens}\n"
    if duration_ms is not None:
        lines += f"Factory-Duration-Ms: {duration_ms}\n"
    return lines
