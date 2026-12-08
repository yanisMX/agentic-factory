"""factory init : gabarits de documentation et tickets du socle, sans jamais écraser."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from factory.snapshot import DEFAULT_FACTORY_ROOT

TEMPLATES = DEFAULT_FACTORY_ROOT / "templates"
# fichier du projet → gabarit
BASE_FILES = {
    "docs/architecture.md": "project-architecture.md",
    "docs/standards.md": "project-standards.md",
    "docs/features/socle/architecture.md": "feature-architecture.md",
    "docs/features/socle/tickets/00-socle.md": "tickets/00-socle.md",
    "Makefile": "Makefile.bootstrap",
    ".gitignore": "gitignore.tmpl",
}
EXISTING_FILES = {
    "docs/features/socle/tickets/01-documenter-existant.md": "tickets/01-documenter-existant.md",
}
# Profil light (ticket 52) : socle Python posé directement, sans fonctionnalité socle.
LIGHT_FILES = {
    "docs/architecture.md": "project-architecture.md",
    "docs/standards.md": "project-standards.md",
    "Makefile": "python/Makefile",
    ".github/workflows/ci.yml": "python/ci.yml",
    "pyproject.toml": "python/pyproject.toml.tmpl",
    ".gitleaks.toml": "python/gitleaks.toml.tmpl",
    ".gitignore": "python/gitignore.tmpl",
    "src/{{package}}/__init__.py": "python/init.py.tmpl",
    "src/{{package}}/core.py": "python/core.py.tmpl",
    "src/{{package}}/cli.py": "python/cli.py.tmpl",
    "tests/test_socle.py": "python/test_socle.py.tmpl",
}
# Point de départ « site » (v2, ticket 08) : API FastAPI + SQLite, front React servi
# sur la même origine. Les règles du front viennent de la skill frontend.
SITE_FILES = {
    "AGENTS.md": "site/AGENTS.md.tmpl",
    "CLAUDE.md": "site/CLAUDE.md",
    "Dockerfile": "site/Dockerfile",
    "Makefile": "site/Makefile",
    "{{name}}.caddy": "site/site.caddy",
    "compose.yml": "site/compose.yml",
    ".env.example": "site/env.example",
    ".github/workflows/ci.yml": "site/ci.yml",
    ".github/workflows/deploy.yml": "site/deploy.yml",
    ".gitignore": "site/gitignore.tmpl",
    ".gitleaks.toml": "site/gitleaks.toml.tmpl",
    "pyproject.toml": "site/pyproject.toml.tmpl",
    "docs/architecture.md": "project-architecture.md",
    "docs/standards.md": "project-standards.md",
    "src/{{package}}/__init__.py": "site/init.py.tmpl",
    "src/{{package}}/api.py": "site/api.py.tmpl",
    "src/{{package}}/db.py": "site/db.py.tmpl",
    "tests/test_health.py": "site/test_health.py.tmpl",
    "web/package.json": "site/web/package.json.tmpl",
    "web/components.json": "site/web/components.json",
    "web/index.html": "site/web/index.html.tmpl",
    "web/pages.txt": "site/web/pages.txt",
    "web/tsconfig.json": "site/web/tsconfig.json",
    "web/vite.config.ts": "site/web/vite.config.ts",
    "web/src/main.tsx": "site/web/src/main.tsx",
    "web/src/index.css": "site/web/src/index.css",
    "web/src/test-setup.ts": "site/web/src/test-setup.ts",
    "web/src/App.tsx": "site/web/src/App.tsx.tmpl",
    "web/src/App.test.tsx": "site/web/src/App.test.tsx.tmpl",
    "web/src/lib/utils.ts": "site/web/src/lib/utils.ts",
    "web/src/components/ui/button.tsx": "site/web/src/components/ui/button.tsx",
}
# Dépôt socle d'un serveur (v2, ticket 10) : cloud-init, Caddy partagé, sites.yml.
SOCLE_FILES = {
    "README.md": "socle/README.md.tmpl",
    ".gitignore": "socle/gitignore",
    "sites.yml": "socle/sites.yml.tmpl",
    "compose.yml": "socle/compose.yml",
    "caddy/Caddyfile": "socle/caddy/Caddyfile",
    "bin/site-deploy": "socle/bin/site-deploy",
    "bin/socle-apply": "socle/bin/socle-apply",
    "scripts/render_sites.py": "socle/scripts/render_sites.py",
    "scripts/verify-site-key.sh": "socle/scripts/verify-site-key.sh",
    ".github/workflows/apply.yml": "socle/workflows/apply.yml",
    "cloud-init.yml": "socle/cloud-init.yml.tmpl",
}
_EXECUTABLE = {"bin/site-deploy", "bin/socle-apply", "scripts/verify-site-key.sh"}
_REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_SITE_NAME = re.compile(r"^[a-z][a-z0-9-]{0,40}$")  # sous-domaine du site
_NOT_A_PROJECT = {".git", ".gitignore", ".DS_Store"}


class InitError(Exception):
    """Initialisation impossible (profil light sur un projet existant)."""


@dataclass(frozen=True)
class InitReport:
    existing_project: bool
    created: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)


def is_existing_project(project: Path) -> bool:
    """Vrai si le dossier contient autre chose que Git, un README ou une licence."""
    for entry in project.iterdir():
        name = entry.name
        if name in _NOT_A_PROJECT or name.upper().startswith(("README", "LICENSE")):
            continue
        if name == "docs" and not any(p.is_file() for p in entry.rglob("*")):
            continue
        return True
    return False


def init(project: Path, light: bool = False, site: str | None = None) -> InitReport:
    project.mkdir(parents=True, exist_ok=True)
    existing = is_existing_project(project)
    if site is not None:
        return _init_site(project, site, existing)
    if light and existing:
        raise InitError(
            "init --light ne s'applique qu'à un projet neuf ; pour un projet existant, "
            "lancer factory init (ticket de documentation de l'existant)"
        )
    values = {"{{name}}": project.name, "{{package}}": package_name(project.name)}
    files = dict(LIGHT_FILES if light else BASE_FILES)
    if existing:
        files.update(EXISTING_FILES)
    report = InitReport(existing_project=existing)
    for rel_template, template in files.items():
        rel = _fill(rel_template, values)
        target = project / rel
        if target.exists() or target.is_symlink():
            report.skipped.append(rel)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        text = (TEMPLATES / template).read_text(encoding="utf-8")
        target.write_text(_fill(text, values), encoding="utf-8")
        report.created.append(rel)
    return report


def _init_site(project: Path, site: str, existing: bool) -> InitReport:
    if not _SITE_NAME.match(site):
        raise InitError(f"nom de site « {site} » invalide : minuscules, chiffres et tirets")
    if existing:
        raise InitError(f"{project} n'est pas vide : init --site pose un projet neuf")
    values = {"{{name}}": site, "{{package}}": package_name(site)}
    report = InitReport(existing_project=False)
    for rel_template, template in SITE_FILES.items():
        rel = _fill(rel_template, values)
        target = project / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        text = (TEMPLATES / template).read_text(encoding="utf-8")
        target.write_text(_fill(text, values), encoding="utf-8")
        report.created.append(rel)
    return report


def init_socle(project: Path, repo: str, socle_key: str | None = None) -> InitReport:
    """Pose un dépôt socle neuf ; refuse un dossier non vide sans rien écrire."""
    if not _REPO.match(repo):
        raise InitError(f"dépôt « {repo} » invalide : propriétaire/nom")
    project.mkdir(parents=True, exist_ok=True)
    if is_existing_project(project):
        raise InitError(f"{project} n'est pas vide : init --socle pose un dépôt neuf")
    values = {"{{repo}}": repo, "{{socle_key}}": socle_key or "ssh-ed25519 À_REMPLACER socle"}
    apply = _fill((TEMPLATES / SOCLE_FILES["bin/socle-apply"]).read_text(encoding="utf-8"), values)
    values["{{socle_apply}}"] = "".join(
        f"      {line}\n" if line else "\n" for line in apply.splitlines()
    ).rstrip("\n")
    report = InitReport(existing_project=False)
    for rel, template in SOCLE_FILES.items():
        target = project / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            _fill((TEMPLATES / template).read_text(encoding="utf-8"), values), encoding="utf-8"
        )
        if rel in _EXECUTABLE:
            target.chmod(0o755)
        report.created.append(rel)
    return report


def package_name(folder: str) -> str:
    """Nom de paquet Python dérivé du dossier : minuscules, autre caractère → « _ »."""
    name = re.sub(r"[^a-z0-9]+", "_", folder.lower()).strip("_") or "app"
    return f"p_{name}" if name[0].isdigit() else name


def _fill(text: str, values: dict[str, str]) -> str:
    for key, value in values.items():
        text = text.replace(key, value)
    return text
