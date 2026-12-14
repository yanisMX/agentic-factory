"""Adaptateur ligne de commande de l'usine."""

from __future__ import annotations

import argparse
import json
import os
import sys
import tomllib
from collections.abc import Sequence
from pathlib import Path

from factory import (
    __version__,
    delegate,
    gitops,
    journal,
    launch,
    lock,
    publish,
    roles,
    roles_store,
    shots,
    snapshot,
    vault,
)
from factory.advance import advance
from factory.guards import build_context, check
from factory.init import InitError, init, init_socle
from factory.install import InstallRefused, install
from factory.machine import role_of
from factory.next_step import Step, next_step, plan_step
from factory.snapshot import DEFAULT_FACTORY_ROOT
from factory.state import StateError
from factory.stats import (
    AgentPasses,
    PhaseDurations,
    blocking_defects,
    pass_stats,
    phase_durations,
    tool_stats,
)
from factory.usage import record_usage


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="factory", description="Usine logicielle agentique.")
    parser.add_argument("--version", action="version", version=f"agentic-factory {__version__}")
    sub = parser.add_subparsers(dest="command")
    nxt = sub.add_parser("next", help="étape suivante d'une fonctionnalité")
    nxt.add_argument("feature")
    nxt.add_argument("--project", type=Path, default=Path.cwd())
    dlg = sub.add_parser("delegate", help="lancer un rôle tenu par Codex ou agy")
    dlg.add_argument("feature")
    dlg.add_argument("ticket")
    dlg.add_argument("--tool", help="outil de ce seul passage (sinon la table des rôles)")
    dlg.add_argument("--model", help="modèle de ce seul passage")
    dlg.add_argument("--project", type=Path, default=Path.cwd())
    dlg.add_argument("--factory-root", type=Path, default=DEFAULT_FACTORY_ROOT)
    grd = sub.add_parser("guard", help="verdict du garde-fou d'un agent, sans effet")
    grd.add_argument("agent")
    grd.add_argument("feature")
    grd.add_argument("ticket")
    grd.add_argument("--project", type=Path, default=Path.cwd())
    grd.add_argument("--factory-root", type=Path, default=DEFAULT_FACTORY_ROOT)
    adv = sub.add_parser("advance", help="faire avancer un ticket : garde-fou, commit, statut")
    adv.add_argument("feature")
    adv.add_argument("ticket")
    adv.add_argument("--project", type=Path, default=Path.cwd())
    adv.add_argument("--factory-root", type=Path, default=DEFAULT_FACTORY_ROOT)
    adv.add_argument("--tokens", type=int, help="jetons du passage (notification de l'agent)")
    adv.add_argument("--duration-ms", type=int, help="durée du passage, en millisecondes")
    usg = sub.add_parser("usage", help="rattacher l'usage au dernier passage d'un ticket")
    usg.add_argument("feature")
    usg.add_argument("ticket")
    usg.add_argument("--project", type=Path, default=Path.cwd())
    usg.add_argument("--tokens", type=int, help="jetons du passage (notification de l'agent)")
    usg.add_argument("--duration-ms", type=int, help="durée du passage, en millisecondes")
    dep = sub.add_parser("deployed", help="noter au journal le déploiement réussi de HEAD")
    dep.add_argument("feature")
    dep.add_argument("--project", type=Path, default=Path.cwd())
    pub = sub.add_parser("publish", help="passer le dépôt en public si la spec le demande")
    pub.add_argument("feature")
    pub.add_argument("--project", type=Path, default=Path.cwd())
    sit = sub.add_parser("site", help="mise en ligne d'un site")
    ssub = sit.add_subparsers(dest="site_command", required=True)
    sset = ssub.add_parser("setup", help="dépôt privé, clé de déploiement et secrets")
    sset.add_argument("repo", help="propriétaire/nom-du-site")
    ssrv = ssub.add_parser("server", help="serveur par défaut des sites, enregistré une fois")
    ssrv.add_argument("--host", required=True, help="deploy@<serveur>")
    ssrv.add_argument("--known-hosts", type=Path, required=True, help="sortie de ssh-keyscan")
    ssrv.add_argument("--socle", help="dépôt git du socle, dont sites.yml reçoit chaque site")
    ssrv.add_argument("--project", type=Path, default=Path.cwd())
    sset.add_argument("--host", help="deploy@<serveur> (défaut : factory site server)")
    sset.add_argument(
        "--known-hosts", type=Path, help="sortie de ssh-keyscan (défaut : factory site server)"
    )
    sset.add_argument("--keep-key", type=Path, help="copie de la clé privée, hors du projet")
    sset.add_argument("--project", type=Path, default=Path.cwd())
    les = sub.add_parser("lesson", help="écrire au coffre une leçon pour l'usine")
    les.add_argument("feature")
    les.add_argument("finding", help="le constat, en une ligne")
    les.add_argument("--fix", required=True, help="la correction proposée pour l'usine")
    les.add_argument("--project", type=Path, default=Path.cwd())
    prf = sub.add_parser("pref", help="écrire au coffre une préférence de l'utilisateur")
    prf.add_argument("choice", help="le choix, en une ligne")
    prf.add_argument("--replaces", help="identifiant de la préférence que ce choix remplace")
    prf.add_argument("--project", type=Path, default=Path.cwd())
    sub.add_parser("prefs", help="préférences en vigueur du coffre")
    lss = sub.add_parser("lessons", help="leçons ouvertes du coffre ; done <id> <commit> coche")
    lss.add_argument("action", nargs="?", choices=["done"])
    lss.add_argument("ident", nargs="?")
    lss.add_argument("sha", nargs="?")
    vlt = sub.add_parser("vault", help="mémoire Obsidian de l'usine")
    vsub = vlt.add_subparsers(dest="vault_command", required=True)
    vin = vsub.add_parser("init", help="poser le coffre et l'enregistrer")
    vin.add_argument("path", type=Path, nargs="?", default=Path("~/obsidian/agentic-factory"))
    vin.add_argument("--project", type=Path, action="append", default=[])
    vsub.add_parser("path", help="afficher l'emplacement du coffre")
    rls = sub.add_parser("roles", help="outil, modèle et effort de chaque rôle")
    rls.add_argument("--project", type=Path)
    rls.add_argument("--json", action="store_true")
    rsub = rls.add_subparsers(dest="roles_command")
    rset = rsub.add_parser("set", help="régler un rôle")
    rset.add_argument("role")
    rset.add_argument("tool")
    rset.add_argument("--model")
    rset.add_argument("--effort")
    rset.add_argument("--timeout-minutes", type=int, default=roles.DEFAULT_TIMEOUT_MINUTES)
    rset.add_argument("--project", type=Path, dest="set_project")
    rrst = rsub.add_parser("reset", help="retirer le réglage d'un rôle")
    rrst.add_argument("role")
    rrst.add_argument("--project", type=Path, dest="set_project")
    sht = sub.add_parser("shots", help="captures mobile et bureau des pages principales")
    sht.add_argument("--project", type=Path, default=Path.cwd())
    clm = sub.add_parser("claim", help="prendre le verrou du projet")
    clm.add_argument("--tool", help="outil qui prend le verrou (sinon FACTORY_TOOL)")
    clm.add_argument("--model", help="modèle qui prend le verrou (sinon FACTORY_MODEL)")
    clm.add_argument("--force", action="store_true", help="reprendre un verrou actif")
    clm.add_argument("--project", type=Path, default=Path.cwd())
    tfx = sub.add_parser(
        "tests-fix", help="commiter un test faux corrigé par l'orchestrateur, en phase code"
    )
    tfx.add_argument("feature")
    tfx.add_argument("ticket")
    tfx.add_argument("reason", help="quel test est faux, et pourquoi")
    tfx.add_argument("--tool", help="outil qui écrit (sinon FACTORY_TOOL)")
    tfx.add_argument("--model", help="modèle qui écrit (sinon FACTORY_MODEL)")
    tfx.add_argument("--project", type=Path, default=Path.cwd())
    for name, text, what in (
        ("unblock", "débloquer un ticket par une décision de l'utilisateur", "decision"),
        ("abandon", "abandonner un ticket, sur décision de l'utilisateur", "reason"),
    ):
        dec = sub.add_parser(name, help=text)
        dec.add_argument("feature")
        dec.add_argument("ticket")
        dec.add_argument(what, help="texte de l'utilisateur, en un seul argument")
        dec.add_argument("--project", type=Path, default=Path.cwd())
    mck = sub.add_parser("mockup", help="maquette d'un site")
    mck_sub = mck.add_subparsers(dest="mockup_command", required=True)
    mrd = mck_sub.add_parser("redo", help="refaire la maquette refusée, avant la validation")
    mrd.add_argument("feature")
    mrd.add_argument("reason", help="ce que l'utilisateur a refusé")
    mrd.add_argument("--project", type=Path, default=Path.cwd())
    log = sub.add_parser("log", help="ajouter une note au journal du projet")
    log.add_argument("note")
    log.add_argument("--feature", default="-", help="fonctionnalité concernée")
    log.add_argument("--ticket", default="-", help="ticket concerné")
    log.add_argument("--tool", help="outil qui écrit (sinon FACTORY_TOOL)")
    log.add_argument("--model", help="modèle qui écrit (sinon FACTORY_MODEL)")
    log.add_argument("--project", type=Path, default=Path.cwd())
    sts = sub.add_parser("stats", help="défauts bloquants des reviews, par catégorie et par ticket")
    sts.add_argument("feature")
    sts.add_argument("--project", type=Path, default=Path.cwd())
    ins = sub.add_parser("install", help="liens de l'usine dans ~/.claude, avec sauvegarde")
    ins.add_argument("--dry-run", action="store_true", help="afficher sans rien modifier")
    ins.add_argument("--home", type=Path, default=Path.home())
    ini = sub.add_parser("init", help="gabarits et tickets du socle, sans jamais écraser")
    ini.add_argument("--project", type=Path, default=Path.cwd())
    ini.add_argument("--light", action="store_true", help="profil light : socle Python sans agent")
    ini.add_argument("--site", help="point de départ d'un site : API FastAPI et front React")
    ini.add_argument("--socle", action="store_true", help="dépôt socle d'un serveur")
    ini.add_argument("--repo", help="dépôt GitHub du socle, propriétaire/nom (avec --socle)")
    ini.add_argument("--socle-key", help="clé publique du socle (avec --socle)")
    return parser


def _print_socle(project: Path, repo: str | None, socle_key: str | None) -> int:
    if not repo:
        print("Refusé : --socle demande --repo propriétaire/nom", file=sys.stderr)
        return 1
    try:
        report = init_socle(project.resolve(), repo, socle_key)
    except InitError as exc:
        print(f"Refusé : {exc}", file=sys.stderr)
        return 1
    for rel in report.created:
        print(f"  Créé : {rel}")
    print("Suite : lire README.md, section « Mise en route ».")
    return 0


def _print_init(project: Path, light: bool = False, site: str | None = None) -> int:
    try:
        report = init(project.resolve(), light=light, site=site)
    except InitError as exc:
        print(f"Refusé : {exc}", file=sys.stderr)
        return 1
    kind = "existant" if report.existing_project else "nouveau"
    print(f"Projet {kind} : {project}")
    for rel in report.created:
        print(f"  Créé : {rel}")
    for rel in report.skipped:
        print(f"  Ignoré : {rel} (existe déjà, jamais écrasé)")
    if site:
        print(
            "Suite : git init, uv sync, npm install --prefix web, make check, "
            "puis commit du socle (uv.lock et web/package-lock.json compris)."
        )
    elif light:
        print("Suite : uv sync, make check, puis commit du socle (uv.lock compris).")
    else:
        print("Suite : relire docs/architecture.md, puis factory next socle.")
    return 0


_KIND_LABEL = {
    "link": "lien",
    "backup": "sauvegarde",
    "unchanged": "inchangé",
    "launcher": "lanceur",
    "skipped": "ignoré (protégé)",
    "unlink": "lien retiré (agent supprimé)",
    "hook": "hook posé",
    "vendor": "source tierce clonée",
}


def _print_install(home: Path, dry_run: bool) -> int:
    try:
        report = install(home, dry_run=dry_run)
    except InstallRefused as exc:
        print(f"Installation refusée : {exc}", file=sys.stderr)
        return 1
    if dry_run:
        print("Simulation (--dry-run) : rien n'est modifié.")
    for action in report.actions:
        arrow = f" → {action.source}" if action.source else ""
        print(f"  {_KIND_LABEL.get(action.kind, action.kind)} : {action.target}{arrow}")
    for note in report.notes:
        print(note)
    print("Relancer Claude Code pour charger les agents et les skills.")
    return 0


def _print_lessons(args: argparse.Namespace) -> int:
    try:
        if args.command == "lesson":
            where = vault.add_lesson(args.project.resolve(), args.feature, args.finding, args.fix)
            print(f"OK : leçon écrite dans {where}")
        elif args.action == "done":
            if not args.ident or not args.sha:
                raise vault.LessonError("usage : factory lessons done <id> <commit>")
            print(f"OK : leçon cochée : {vault.close_lesson(args.ident, args.sha)}")
        else:
            lessons = vault.open_lessons()
            for ident, body in lessons:
                print(f"{ident} {body}")
            if not lessons:
                print("aucune leçon ouverte")
    except vault.LessonError as exc:
        print(f"Refusé : {exc}", file=sys.stderr)
        return 1
    return 0


def _print_stats(feature: str, project: Path) -> int:
    stats = blocking_defects(project.resolve(), feature)
    print(f"Défauts bloquants — {feature}")
    print("Par catégorie :")
    for category, count in sorted(stats.by_category.items(), key=lambda kv: (-kv[1], kv[0])):
        print(f"  {category} : {count}")
    print("Par ticket :")
    for ticket, count in sorted(stats.by_ticket.items()):
        print(f"  {ticket} : {count}")
    print("Défauts bloquants par revue :")
    for name, count in sorted(stats.by_review.items()):
        print(f"  {name} : {count}")
    for name in stats.unreadable:
        print(f"  (illisible : {name})")
    passes = pass_stats(project.resolve(), feature)
    print("Passages par agent (passages, refusés, jetons, durée) :")
    total = AgentPasses()
    for agent, row in sorted(passes.items()):
        print(f"  {agent} : {_passes_line(row)}")
        for name in vars(total):
            setattr(total, name, getattr(total, name) + getattr(row, name))
    print(f"  total : {_passes_line(total)}")
    print("Passages par outil (passages, refusés, jetons, durée) :")
    for tool, tool_row in sorted(tool_stats(project.resolve(), feature).items()):
        print(f"  {tool} : {_passes_line(tool_row)}")
    minutes = journal.yes_to_deploy_minutes(project.resolve(), feature)
    shown = "inconnu" if minutes is None else f"{minutes // 60} h {minutes % 60:02d} min"
    print(f"Du oui sur la maquette au déploiement : {shown}")
    print("Durée par phase (passages, médiane, maximum, temps agent) :")
    durations = phase_durations(project.resolve(), feature)
    if not durations:
        print("  aucun passage")
    for phase, phase_row in sorted(durations.items()):
        print(f"  {phase} : {_durations_line(phase_row)}")
    return 0


def _minutes(seconds: float | None) -> str:
    return "?" if seconds is None else f"{seconds / 60:.0f} min"


def _durations_line(row: PhaseDurations) -> str:
    passes = f"{len(row.durations)}" + (f" (+{row.unknown} inconnu)" if row.unknown else "")
    agent = f"{row.agent_ms / 1000:.0f} s" + (
        f" (+{row.unknown_agent} inconnus)" if row.unknown_agent else ""
    )
    return f"{passes}, {_minutes(row.median)}, {_minutes(row.maximum)}, {agent}"


def _passes_line(row: AgentPasses) -> str:
    tokens = f"{row.tokens}" + (f" (+{row.unknown_tokens} inconnus)" if row.unknown_tokens else "")
    seconds = f"{row.duration_ms / 1000:.0f} s"
    if row.unknown_duration:
        seconds += f" (+{row.unknown_duration} inconnus)"
    return f"{row.passes}, {row.refused} refusés, {tokens} jetons, {seconds}"


def _print_advance(
    feature: str,
    ticket: str,
    project: Path,
    factory: Path,
    tokens: int | None = None,
    duration_ms: int | None = None,
) -> int:
    result = advance(
        project.resolve(),
        feature,
        ticket,
        factory_root=factory.resolve(),
        tokens=tokens,
        duration_ms=duration_ms,
    )
    if result.ok:
        print(f"OK : {result.summary} → phase {result.phase} ({(result.commit or '')[:7]})")
        return 0
    print(f"Refusé : {feature}/{ticket} (phase {result.phase})")
    for reason in result.reasons:
        print(f"  - {reason}")
    return 1


def _print_guard(agent: str, feature: str, ticket: str, project: Path, factory: Path) -> int:
    ctx = build_context(project.resolve(), feature, ticket, agent, factory.resolve())
    verdict = check(agent, ctx)
    if verdict.ok:
        print(f"OK : {agent} sur {feature}/{ticket}")
        return 0
    print(f"Refusé : {agent} sur {feature}/{ticket}")
    for reason in verdict.reasons:
        print(f"  - {reason}")
    return 1


def _drift_refusal(project: Path, feature: str) -> str | None:
    """Raison de ne pas démarrer : une référence a changé depuis le passage refusé du ticket."""
    planned = plan_step(project, feature)
    before = snapshot.load(project)
    if (
        not isinstance(planned, Step)
        or before is None
        or (before.feature, before.ticket) != (feature, planned.ticket)
    ):
        return None
    changed = snapshot.drifted(project, before)
    if not changed:
        return None
    return (
        f"{' ; '.join(changed)} a changé depuis le dernier passage de {feature}/{planned.ticket} : "
        "annuler le changement, puis relancer next"
    )


def _print_next(project: Path, feature: str) -> int:
    project = project.resolve()
    try:
        table = roles_store.load(project)
    except (roles.RoleError, tomllib.TOMLDecodeError) as exc:
        print(f"Refusé : {exc}", file=sys.stderr)
        return 1
    try:
        refusal = _drift_refusal(project, feature)
        if refusal:
            print(f"Refusé : {refusal}", file=sys.stderr)
            return 1
        print(lock.describe(project))
        result = next_step(project, feature)
    except gitops.ConfigTooBig as exc:
        print(f"Refusé : {exc}", file=sys.stderr)
        return 1
    journal_path = project / journal.JOURNAL
    if journal_path.exists():
        print(f"\n--- {journal.JOURNAL} ---")
        print(journal_path.read_text(encoding="utf-8").rstrip())
        print("---\n")
    if not isinstance(result, Step):
        print(f"Rien à lancer : {result.reason}")
        return 0
    print(f"Ticket {result.ticket} — phase : {result.phase}")
    setting = table[role_of(result.agent)]
    if roles.is_delegated(setting):
        print(f"Outil: {setting.tool}/{setting.model or 'défaut'}")
        print(f"→ Lancer : factory delegate {feature} {result.ticket}")
    else:
        print(f"→ Lancer : {result.agent}")
    print("→ Lire :")
    for path in result.read:
        print(f"   - {path}")
    if result.red_commit:
        print(f"→ Commit rouge : {result.red_commit}")
    print(f"→ Ensuite : {result.then}")
    return 0


def _print_delegate(args: argparse.Namespace) -> int:
    project = args.project.resolve()
    try:
        prepared = delegate.prepare(
            project, args.feature, args.ticket, args.tool, args.model, args.factory_root.resolve()
        )
    except delegate.DelegateRefused as exc:
        print(f"Refusé : {exc}", file=sys.stderr)
        return 1
    delegate.start(project, prepared)
    try:
        launched = launch.from_env(os.environ).launch(prepared.spec)
    finally:
        lock.clear_delegation(project)  # aussi sur SIGTERM : le verrou n'affiche plus le passage
    done = delegate.finish(project, prepared, launched)
    print(done.message, file=sys.stdout if done.exit_code == 0 else sys.stderr)
    return done.exit_code


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return _run(args)
    except StateError as exc:
        print(f"Refusé : {exc}", file=sys.stderr)
        return 1


def _roles(args: argparse.Namespace) -> int:
    after = getattr(args, "set_project", None)
    if after and args.project and after.resolve() != args.project.resolve():
        print("Refusé : deux --project différents", file=sys.stderr)
        return 1
    chosen = after or args.project
    where = chosen.resolve() if chosen else None
    try:
        if args.roles_command == "set":
            setting = roles.RoleSetting(
                args.tool, args.model, args.effort, args.timeout_minutes, "usine"
            )
            print(f"OK : {roles_store.set_role(args.role, setting, where)}")
            return 0
        if args.roles_command == "reset":
            print(f"OK : {roles_store.reset_role(args.role, where)}")
            return 0
    except roles.RoleError as exc:
        print(f"Refusé : {exc}", file=sys.stderr)
        return 1
    try:
        table = roles_store.load(where)
    except roles.RoleError as exc:
        print(f"Refusé : {exc}", file=sys.stderr)
        return 1
    rows = [
        {
            "role": r,
            "tool": s.tool,
            "model": s.model,
            "effort": s.effort,
            "timeout_minutes": s.timeout_minutes,
            "source": s.source,
        }
        for r, s in table.items()
    ]
    if args.json:
        print(json.dumps(rows, ensure_ascii=False))
        return 0
    for row in rows:
        tool = f"{row['tool']}/{row['model']}" if row["model"] else row["tool"]
        print(
            f"{row['role']:<18} {tool:<28} {row['effort'] or '-':<8} "
            f"{row['timeout_minutes']:>4} min  {row['source']}"
        )
    return 0


def _run(args: argparse.Namespace) -> int:
    if args.command == "deployed":
        try:
            print(f"OK : {publish.record_deployment(args.project.resolve(), args.feature)}")
        except publish.PublishError as exc:
            print(f"Refusé : {exc}", file=sys.stderr)
            return 1
        return 0
    if args.command == "publish":
        try:
            print(f"OK : {publish.publish(args.project.resolve(), args.feature)}")
        except publish.PublishError as exc:
            print(f"Refusé : {exc}", file=sys.stderr)
            return 1
        return 0
    if args.command == "site" and args.site_command == "server":
        try:
            saved = publish.save_server(args.host, args.known_hosts, args.socle)
        except publish.PublishError as exc:
            print(f"Refusé : {exc}", file=sys.stderr)
            return 1
        print(f"OK : serveur par défaut {args.host}, clés copiées dans {saved}.")
        return 0
    if args.command == "site":
        try:
            done = publish.setup(
                args.project.resolve(), args.repo, args.host, args.known_hosts, args.keep_key
            )
        except publish.PublishError as exc:
            print(f"Refusé : {exc}", file=sys.stderr)
            return 1
        print(f"OK : dépôt privé {done.repo}, clé de déploiement rangée dans ses secrets.")
        if done.socle:
            print(f"OK : site inscrit dans sites.yml du socle (commit {done.socle}), Apply suit.")
            return 0
        print("Bloc à ajouter sous « sites: » dans sites.yml du dépôt socle :\n")
        print(done.sites_block)
        if done.socle_error:
            print(f"Refusé : inscription au socle en échec : {done.socle_error}", file=sys.stderr)
            return 1
        return 0
    if args.command in ("pref", "prefs"):
        try:
            if args.command == "pref":
                new = vault.add_pref(args.project.resolve(), args.choice, args.replaces)
                print(f"OK : préférence {new} écrite")
            else:
                for ident, body in vault.active_prefs():
                    print(f"{ident} {body}")
        except vault.LessonError as exc:
            print(f"Refusé : {exc}", file=sys.stderr)
            return 1
        return 0
    if args.command in ("lesson", "lessons"):
        return _print_lessons(args)
    if args.command == "vault":
        if args.vault_command == "init":
            for path in vault.init(args.path, args.project):
                print(f"  Créé : {path}")
            print(f"OK : coffre enregistré, {vault.location()}")
            return 0
        where = vault.location()
        print(where if where is not None else "aucun coffre configuré (factory vault init)")
        return 0 if where is not None else 1
    if args.command == "roles":
        return _roles(args)
    if args.command == "shots":
        try:
            taken = shots.take_shots(args.project.resolve())
        except shots.ShotsError as exc:
            print(f"Refusé : {exc}", file=sys.stderr)
            return 1
        for path in taken:
            print(f"  Capture : {path}")
        return 0
    if args.command == "claim":
        try:
            held = lock.claim(args.project.resolve(), args.tool, args.model, args.force)
        except lock.LockHeld as exc:
            print(f"Refusé : {exc}", file=sys.stderr)
            return 1
        print(f"OK : verrou pris par {held.holder}")
        return 0
    project = getattr(args, "project", None)
    if project is not None and gitops.is_repo(project):
        try:
            # --tool et --model de delegate choisissent l'outil du passage, pas l'identité du verrou
            who = (
                (None, None)
                if args.command == "delegate"
                else (getattr(args, "tool", None), getattr(args, "model", None))
            )
            lock.touch(project.resolve(), *who)
        except lock.LockHeld as exc:
            print(f"Refusé : {exc}", file=sys.stderr)
            return 1
    if args.command == "next":
        return _print_next(args.project, args.feature)
    if args.command == "delegate":
        return _print_delegate(args)
    if args.command == "advance":
        return _print_advance(
            args.feature,
            args.ticket,
            args.project,
            args.factory_root,
            args.tokens,
            args.duration_ms,
        )
    if args.command == "init":
        if args.socle:
            return _print_socle(args.project, args.repo, args.socle_key)
        return _print_init(args.project, args.light, args.site)
    if args.command == "install":
        return _print_install(args.home, args.dry_run)
    if args.command == "usage":
        usage = record_usage(
            args.project.resolve(), args.feature, args.ticket, args.tokens, args.duration_ms
        )
        print(f"{'OK' if usage.ok else 'Refusé'} : {usage.message}")
        return 0 if usage.ok else 1
    if args.command == "tests-fix":
        from factory.tests_fix import commit_tests_fix  # testdiff importe pytest

        fix = commit_tests_fix(
            args.project.resolve(), args.feature, args.ticket, args.reason, args.tool, args.model
        )
        print(f"{'OK' if fix.ok else 'Refusé'} : {fix.message}")
        return 0 if fix.ok else 1
    if args.command in ("unblock", "abandon"):
        from factory import decisions

        project = args.project.resolve()
        if args.command == "unblock":
            refused = decisions.unblock(project, args.feature, args.ticket, args.decision)
        else:
            refused = decisions.abandon(project, args.feature, args.ticket, args.reason)
        if refused:
            print(f"Refusé : {refused}", file=sys.stderr)
            return 1
        print(
            f"OK : ticket {args.ticket} {'débloqué' if args.command == 'unblock' else 'abandonné'}."
        )
        return 0
    if args.command == "mockup":
        from factory import mockup
        from factory.next_step import feature_dir

        project = args.project.resolve()
        refused = mockup.redo(
            project, feature_dir(project, args.feature), args.feature, args.reason
        )
        if refused:
            print(f"Refusé : {refused}", file=sys.stderr)
            return 1
        print(f"OK : maquette rouverte ; factory next {args.feature} la redonne au développeur.")
        return 0
    if args.command == "log":
        path = journal.append(
            args.project.resolve(),
            f"{args.feature}/{args.ticket}",
            "-",
            f"note : {args.note}",
            "-",
            args.tool,
            args.model,
        )
        print(f"OK : note ajoutée à {path}")
        return 0
    if args.command == "stats":
        return _print_stats(args.feature, args.project)
    if args.command == "guard":
        return _print_guard(args.agent, args.feature, args.ticket, args.project, args.factory_root)
    build_parser().print_help()
    return 0
