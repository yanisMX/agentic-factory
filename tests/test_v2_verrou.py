"""v2, ticket 06 : verrou du projet et reprise par next."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.cli import main

LOCK = Path("factory") / "lock.json"


@pytest.fixture(autouse=True)
def _no_identity(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FACTORY_TOOL", raising=False)
    monkeypatch.delenv("FACTORY_MODEL", raising=False)


@pytest.fixture
def project(make_project: ProjectFactory) -> Path:
    return make_project(T("01"))


def claim(project: Path, tool: str, *extra: str) -> int:
    return main(["claim", "--tool", tool, "--model", "m", "--project", str(project), *extra])


def age_lock(project: Path, minutes: int) -> None:
    """Recule l'heure de la dernière activité du verrou."""
    path = Path(git(project, "rev-parse", "--absolute-git-dir")) / LOCK
    data = json.loads(path.read_text())
    data["activity"] = (datetime.now() - timedelta(minutes=minutes)).isoformat()
    path.write_text(json.dumps(data))


def test_critere_1_un_verrou_actif_refuse_un_autre_orchestrateur(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert claim(project, "claude-code") == 0
    assert claim(project, "codex") == 1
    assert "claude-code/m" in capsys.readouterr().err
    assert git(project, "status", "--porcelain") == ""  # le verrou vit hors de git


def test_critere_1_le_meme_orchestrateur_reprend_son_verrou(project: Path) -> None:
    assert claim(project, "claude-code") == 0
    assert claim(project, "claude-code") == 0


def test_critere_2_apres_30_minutes_sans_activite_claim_reussit(project: Path) -> None:
    assert claim(project, "claude-code") == 0
    age_lock(project, 29)
    assert claim(project, "codex") == 1
    age_lock(project, 31)
    assert claim(project, "codex") == 0


def test_critere_2_une_commande_renouvelle_l_activite(project: Path) -> None:
    assert claim(project, "claude-code") == 0
    age_lock(project, 31)
    assert main(["next", "demo", "--project", str(project)]) == 0
    assert claim(project, "codex") == 1


def test_critere_3_force_reprend_le_verrou_et_l_ecrit_au_journal(project: Path) -> None:
    assert claim(project, "claude-code") == 0
    assert claim(project, "codex", "--force") == 0
    journal = (project / "docs" / "journal.md").read_text()
    (line,) = [line for line in journal.splitlines() if "claim --force" in line]
    assert "codex/m" in line and "claude-code/m" in line
    assert claim(project, "claude-code") == 1


def test_critere_4_next_affiche_le_detenteur_le_journal_puis_l_etape(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["log", "choix de SQLite", "--project", str(project)]) == 0
    assert claim(project, "claude-code") == 0
    capsys.readouterr()
    assert main(["next", "demo", "--project", str(project)]) == 0
    out = capsys.readouterr().out
    holder = out.index("claude-code/m")
    note = out.index("choix de SQLite")
    step = out.index("factory-developer")
    assert holder < note < step


def test_critere_4_une_ligne_sans_identite_prend_le_detenteur(project: Path) -> None:
    assert claim(project, "claude-code") == 0
    assert main(["next", "demo", "--project", str(project)]) == 0
    journal = (project / "docs" / "journal.md").read_text()
    assert "claude-code/m | demo/01" in journal
