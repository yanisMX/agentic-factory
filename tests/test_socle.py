"""Ticket 01 — socle de l'usine : paquet, contrôles et CI."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False)


def test_version_sans_aucune_dependance() -> None:
    # -S : aucun site-packages, donc aucune dépendance installée n'est visible.
    result = run([sys.executable, "-S", "-m", "factory", "--version"], ROOT)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "agentic-factory 0.1.0"


def test_aucune_dependance_d_execution_et_python_moderne() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    assert project.get("dependencies", []) == []
    assert project["requires-python"] == ">=3.11"


def test_gitignore_exclut_donnees_personnelles_et_secrets(tmp_path: Path) -> None:
    run(["git", "init", "-q"], tmp_path)
    shutil.copy(ROOT / ".gitignore", tmp_path / ".gitignore")
    personnels = [
        "projects/session/transcript.jsonl",
        "memory/note.md",
        ".env",
        ".venv/lib/x.py",
        "factory/__pycache__/x.pyc",
    ]
    for rel in [*personnels, "factory/module.py"]:
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("x")
    for rel in personnels:
        assert run(["git", "check-ignore", "-q", rel], tmp_path).returncode == 0, rel
    assert run(["git", "check-ignore", "-q", "factory/module.py"], tmp_path).returncode == 1


def _gitleaks(dossier: Path, rapport: Path) -> subprocess.CompletedProcess[str]:
    return run(
        [
            "gitleaks",
            "dir",
            str(dossier),
            "--no-banner",
            "--config",
            str(ROOT / ".gitleaks.toml"),
            "--report-format",
            "json",
            "--report-path",
            str(rapport),
        ],
        ROOT,
    )


def test_un_secret_factice_est_detecte(tmp_path: Path) -> None:
    projet = tmp_path / "projet"
    projet.mkdir()
    (projet / "config.py").write_text('NOM = "usine"\n')
    # Témoin : sans secret, la configuration est valide et rien n'est signalé.
    temoin = _gitleaks(projet, tmp_path / "temoin.json")
    assert temoin.returncode == 0, temoin.stderr

    # Construit à l'exécution : le fichier de test ne contient aucun secret.
    # Entropie élevée mais déterministe : gitleaks ignore les chaînes trop régulières.
    faux_jeton = "ghp_" + hashlib.sha256(b"agentic-factory").hexdigest()[:36]
    (projet / "config.py").write_text(f'TOKEN = "{faux_jeton}"\n')
    result = _gitleaks(projet, tmp_path / "fuite.json")
    assert result.returncode != 0
    fuites = json.loads((tmp_path / "fuite.json").read_text())
    assert len(fuites) == 1 and fuites[0]["File"].endswith("config.py")


def test_le_depot_ne_contient_aucun_secret() -> None:
    result = run(["make", "secrets"], ROOT)
    assert result.returncode == 0, result.stdout + result.stderr


def _copie_du_paquet(tmp_path: Path) -> Path:
    shutil.copytree(ROOT / "factory", tmp_path / "factory")
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    return tmp_path


def _lint_imports(cwd: Path) -> subprocess.CompletedProcess[str]:
    lint = Path(sys.executable).parent / "lint-imports"
    return run([str(lint)], cwd)


def test_les_invariants_d_imports_sont_respectes() -> None:
    assert _lint_imports(ROOT).returncode == 0


def test_machine_ne_peut_pas_faire_d_entree_sortie(tmp_path: Path) -> None:
    copie = _copie_du_paquet(tmp_path)
    (copie / "factory" / "machine.py").write_text("import subprocess\n")
    assert _lint_imports(copie).returncode != 0


def test_seul_gitops_et_runner_lancent_des_processus(tmp_path: Path) -> None:
    copie = _copie_du_paquet(tmp_path)
    (copie / "factory" / "gitops.py").write_text("import subprocess\n")
    assert _lint_imports(copie).returncode == 0
    (copie / "factory" / "cli.py").write_text("import subprocess\n")
    assert _lint_imports(copie).returncode != 0


def test_licence_des_skills_reutilises() -> None:
    licence = ROOT / "LICENSES" / "mattpocock-skills-MIT.txt"
    assert "MIT License" in licence.read_text()


def test_la_ci_rejoue_make_check() -> None:
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    assert "make check" in ci
