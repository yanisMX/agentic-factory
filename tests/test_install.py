"""Ticket 11 — installation par liens dans ~/.claude (toujours sur un faux dossier personnel)."""

from __future__ import annotations

import json
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path

import pytest

from factory.install import Action, InstallRefused, install

ROOT = Path(__file__).resolve().parent.parent
NOW = datetime(2026, 11, 17, 12, 0, 0)


@pytest.fixture(autouse=True)
def testing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FACTORY_TESTING", "1")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    repo = tmp_path / "usine"
    (repo / "agents").mkdir(parents=True)
    (repo / "agents" / "factory-reviewer.md").write_text("---\nname: factory-reviewer\n---\n")
    (repo / "agents" / "factory-developer.md").write_text("---\nname: factory-developer\n---\n")
    (repo / "skills" / "factory-run").mkdir(parents=True)
    (repo / "skills" / "factory-run" / "SKILL.md").write_text("# run\n")
    (repo / "pipeline").mkdir()
    (repo / "pipeline" / "ARTIFACTS.md").write_text("# contrat\n")
    (repo / "factory").mkdir()
    return repo


@pytest.fixture
def home(tmp_path: Path) -> Path:
    home = tmp_path / "home"
    claude = home / ".claude"
    (claude / "skills" / "synced" / "perso").mkdir(parents=True)
    (claude / "skills" / "synced" / "perso" / "SKILL.md").write_text("perso\n")
    (claude / "projects" / "p").mkdir(parents=True)
    (claude / "projects" / "p" / "session.jsonl").write_text("{}\n")
    (claude / "settings.json").write_text('{"permissions": {}}\n')
    (claude / ".credentials.json").write_text('{"secret": "x"}\n')
    return home


def snapshot_tree(path: Path) -> dict[str, str]:
    found = {}
    for p in sorted(path.rglob("*")):
        rel = str(p.relative_to(path))
        if p.is_symlink():
            found[rel] = "-> " + os.readlink(p)
        elif p.is_file():
            found[rel] = p.read_text()
        else:
            found[rel] = "<dir>"
    return found


def test_les_liens_attendus_sont_crees(home: Path, repo: Path) -> None:
    install(home, repo=repo, now=NOW)
    claude = home / ".claude"
    expected = {
        claude / "agentic-factory": repo,
        claude / "agents" / "factory-reviewer.md": repo / "agents" / "factory-reviewer.md",
        claude / "agents" / "factory-developer.md": repo / "agents" / "factory-developer.md",
        claude / "skills" / "factory-run": repo / "skills" / "factory-run",
        claude / "skills" / "pipeline": repo / "pipeline",
    }
    for link, target in expected.items():
        assert link.is_symlink(), link
        assert link.resolve() == target.resolve()
    assert not (claude / "agents").is_symlink()
    assert not (claude / "skills").is_symlink()


def test_le_lanceur_du_hook_est_genere(home: Path, repo: Path) -> None:
    install(home, repo=repo, now=NOW, python="/opt/python3.12")
    launcher = home / ".claude" / "agentic-factory-bin" / "factory-hook"
    text = launcher.read_text()
    assert os.access(launcher, os.X_OK)
    assert "/opt/python3.12" in text and "factory.hook" in text and str(repo) in text


def test_un_element_existant_est_sauvegarde(home: Path, repo: Path) -> None:
    agents = home / ".claude" / "agents"
    agents.mkdir()
    (agents / "factory-reviewer.md").write_text("ancienne version\n")
    install(home, repo=repo, now=NOW)
    backup = home / ".claude" / "agentic-factory-backup" / "20261117-120000"
    assert (backup / "agents" / "factory-reviewer.md").read_text() == "ancienne version\n"
    assert (agents / "factory-reviewer.md").is_symlink()


def test_un_lien_vers_ailleurs_est_sauvegarde(home: Path, repo: Path, tmp_path: Path) -> None:
    ailleurs = tmp_path / "ailleurs"
    ailleurs.mkdir()
    (home / ".claude" / "skills" / "factory-run").symlink_to(ailleurs)
    install(home, repo=repo, now=NOW)
    backup = home / ".claude" / "agentic-factory-backup" / "20261117-120000"
    assert (backup / "skills" / "factory-run").is_symlink()
    assert (home / ".claude" / "skills" / "factory-run").resolve() == (
        repo / "skills" / "factory-run"
    ).resolve()


def test_une_seconde_execution_ne_change_rien(home: Path, repo: Path) -> None:
    install(home, repo=repo, now=NOW)
    before = snapshot_tree(home)
    report = install(home, repo=repo, now=datetime(2026, 11, 18))
    assert snapshot_tree(home) == before
    assert all(action.kind == "unchanged" for action in report.actions)


def test_les_elements_personnels_ne_sont_jamais_touches(home: Path, repo: Path) -> None:
    protected = ["skills/synced", "projects", "settings.json", ".credentials.json"]
    before = {
        p: snapshot_tree(home / ".claude" / p)
        if (home / ".claude" / p).is_dir()
        else (home / ".claude" / p).read_text()
        for p in protected
    }
    (repo / "skills" / "synced").mkdir()
    (repo / "skills" / "synced" / "SKILL.md").write_text("piège\n")
    install(home, repo=repo, now=NOW)
    for p in protected:
        path = home / ".claude" / p
        assert not path.is_symlink(), p
        now = snapshot_tree(path) if path.is_dir() else path.read_text()
        assert now == before[p], p
    assert not (
        home / ".claude" / "agentic-factory-backup" / "20261117-120000" / "skills" / "synced"
    ).exists()


def test_refus_sur_le_vrai_dossier_personnel_en_test(repo: Path) -> None:
    with pytest.raises(InstallRefused):
        install(Path.home(), repo=repo, dry_run=True, now=NOW)


def test_dry_run_ne_modifie_rien(home: Path, repo: Path) -> None:
    (home / ".claude" / "agents").mkdir()
    (home / ".claude" / "agents" / "factory-reviewer.md").write_text("ancienne\n")
    before = snapshot_tree(home)
    report = install(home, repo=repo, dry_run=True, now=NOW)
    assert snapshot_tree(home) == before
    kinds = {action.kind for action in report.actions}
    assert {"link", "backup", "launcher"} <= kinds


def test_install_sh_en_dry_run(home: Path) -> None:
    before = snapshot_tree(home)
    result = subprocess.run(
        [str(ROOT / "install.sh"), "--dry-run", "--home", str(home)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "FACTORY_TESTING": "1"},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "agentic-factory" in result.stdout
    assert "Relancer Claude Code" in result.stdout
    assert snapshot_tree(home) == before


def test_install_sh_refuse_le_vrai_dossier_personnel_en_test() -> None:
    result = subprocess.run(
        [str(ROOT / "install.sh"), "--dry-run"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "FACTORY_TESTING": "1"},
    )
    assert result.returncode != 0
    assert "FACTORY_TESTING" in result.stdout + result.stderr


# Skills tierces (vendor.json) : clonées à un tag épinglé, commit vérifié, sans réseau.


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=True
    ).stdout.strip()


@pytest.fixture
def source(tmp_path: Path) -> tuple[Path, str]:
    src = tmp_path / "archify-src"
    for skill in ("archify", "archify-pr"):
        (src / skill).mkdir(parents=True)
        (src / skill / "SKILL.md").write_text(f"---\nname: {skill}\n---\n")
    git(src, "init", "-q")
    git(src, "add", ".")
    git(src, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "v1")
    git(src, "tag", "v1.0.0")
    return src, git(src, "rev-parse", "HEAD")


def manifest(repo: Path, src: Path, commit: str) -> None:
    entry = {
        "url": src.as_uri(),
        "tag": "v1.0.0",
        "commit": commit,
        "skills": ["archify", "archify-pr"],
    }
    (repo / "vendor.json").write_text(json.dumps({"archify": entry}))


def test_les_skills_tierces_sont_clonees_puis_reliees(
    home: Path, repo: Path, source: tuple[Path, str]
) -> None:
    manifest(repo, *source)
    report = install(home, repo=repo, now=NOW)
    clone = home / ".claude" / "agentic-factory-vendor" / "archify-v1.0.0"
    for skill in ("archify", "archify-pr"):
        link = home / ".claude" / "skills" / skill
        assert link.is_symlink() and link.resolve() == (clone / skill).resolve()
    assert Action("vendor", clone) in report.actions
    again = install(home, repo=repo, now=NOW)
    assert Action("unchanged", clone) in again.actions
    assert not {"vendor", "link", "backup"} & {a.kind for a in again.actions}


def test_un_commit_inattendu_n_installe_rien(
    home: Path, repo: Path, source: tuple[Path, str]
) -> None:
    manifest(repo, source[0], "0" * 40)
    report = install(home, repo=repo, now=NOW)
    assert not (home / ".claude" / "skills" / "archify").exists()
    assert not (home / ".claude" / "agentic-factory-vendor" / "archify-v1.0.0").exists()
    assert any("attendu" in note for note in report.notes)
    assert (home / ".claude" / "skills" / "factory-run").is_symlink()


def test_une_source_injoignable_est_notee_sans_bloquer(
    home: Path, repo: Path, tmp_path: Path
) -> None:
    manifest(repo, tmp_path / "absent", "0" * 40)
    report = install(home, repo=repo, now=NOW)
    assert any("non installées" in note for note in report.notes)
    assert (home / ".claude" / "skills" / "factory-run").is_symlink()


def test_dry_run_ne_clone_rien(home: Path, repo: Path, source: tuple[Path, str]) -> None:
    manifest(repo, *source)
    before = snapshot_tree(home)
    report = install(home, repo=repo, dry_run=True, now=NOW)
    assert snapshot_tree(home) == before
    assert "vendor" in {a.kind for a in report.actions}


def test_le_manifeste_du_depot_epingle_archify() -> None:
    entry = json.loads((ROOT / "vendor.json").read_text())["archify"]
    assert entry["url"] == "https://github.com/tt-a1i/archify.git"
    assert re.fullmatch(r"v\d+\.\d+\.\d+", entry["tag"])
    assert re.fullmatch(r"[0-9a-f]{40}", entry["commit"])
    assert entry["skills"] == ["archify", "archify-pr"]
