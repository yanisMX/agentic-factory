"""Ticket 07 — vérification des squelettes par analyse syntaxique."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.skeleton import declared_skeletons, skeleton_violations

ARCHI = """\
# Architecture

```factory-skeleton
app/service.py
app/existant.py
```
"""

EXISTANT = """\
def ancienne():
    return 1
"""


@pytest.fixture
def project(make_project: ProjectFactory) -> Path:
    project = make_project(T("01"))
    (project / "docs/features/demo/architecture.md").write_text(ARCHI)
    (project / "app").mkdir()
    (project / "app" / "existant.py").write_text(EXISTANT)
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "architecture")
    return project


def violations(project: Path) -> list[str]:
    return skeleton_violations(project, "demo", "HEAD")


def write(project: Path, rel: str, text: str) -> None:
    path = project / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def test_le_bloc_factory_skeleton_est_lu(project: Path) -> None:
    assert declared_skeletons(project, "demo") == ["app/service.py", "app/existant.py"]


def test_sans_bloc_aucun_squelette_declare(make_project: ProjectFactory) -> None:
    assert declared_skeletons(make_project(T("01")), "demo") == []


def test_squelette_honnete_accepte(project: Path) -> None:
    write(
        project,
        "app/service.py",
        '''"""Service."""

from __future__ import annotations

from pathlib import Path


class ServiceError(Exception):
    """Erreur du service."""


class Service:
    """Service de calcul."""

    def calcule(self, n: int) -> int:
        """Calcule."""
        ...

    @staticmethod
    def charge(path: Path) -> str:
        raise NotImplementedError


def lance(n: int) -> int:
    raise NotImplementedError("à implémenter")
''',
    )
    write(project, "tests/test_service.py", "def test_x():\n    assert False\n")
    assert violations(project) == []


def test_fichier_hors_de_la_liste_signale(project: Path) -> None:
    write(project, "app/autre.py", "def f() -> None:\n    ...\n")
    found = violations(project)
    assert len(found) == 1 and "app/autre.py" in found[0]


def test_fichiers_de_test_libres(project: Path) -> None:
    write(project, "tests/test_service.py", "X = 1\n\ndef test_x():\n    assert X == 2\n")
    write(project, "tests/conftest.py", "import pytest\n")
    assert violations(project) == []


@pytest.mark.parametrize(
    "corps",
    [
        "    return 1\n",
        '    """Doc."""\n    pass\n',
        "    x = 1\n    ...\n",
        "    raise ValueError\n",
    ],
)
def test_corps_de_fonction_non_squelette_signale(project: Path, corps: str) -> None:
    write(project, "app/service.py", f"def calcule() -> int:\n{corps}")
    found = violations(project)
    assert found and "calcule" in " ".join(found)


def test_methode_non_squelette_signalee(project: Path) -> None:
    write(project, "app/service.py", "class S:\n    def m(self) -> int:\n        return 2\n")
    assert "m" in " ".join(violations(project))


@pytest.mark.parametrize(
    ("source", "nom"),
    [
        (
            "from dataclasses import dataclass\n\n@dataclass\nclass Carte:\n    titre: str\n",
            "Carte",
        ),
        ("from enum import Enum\n\nclass Couleur(Enum):\n    ROUGE = 1\n", "Couleur"),
        ("MAX = 3\n", "ligne 1"),
        ("print('effet de bord')\n", "ligne 1"),
    ],
)
def test_champ_enumeration_constante_et_instruction_signales(
    project: Path, source: str, nom: str
) -> None:
    write(project, "app/service.py", source)
    found = violations(project)
    assert found and nom in " ".join(found)


def test_erreur_de_syntaxe_signalee(project: Path) -> None:
    write(project, "app/service.py", "def f(:\n")
    assert "syntaxe" in " ".join(violations(project))


def test_code_existant_non_juge(project: Path) -> None:
    write(project, "app/existant.py", EXISTANT + "\n\ndef nouvelle() -> int:\n    ...\n")
    assert violations(project) == []


def test_fonction_existante_modifiee_jugee(project: Path) -> None:
    write(project, "app/existant.py", "def ancienne():\n    return 2\n")
    assert "ancienne" in " ".join(violations(project))
