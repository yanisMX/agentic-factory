"""Ticket 41 — le garde juge aussi les tests Vitest."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from conftest import git

from factory.guards.test_writer import ALLOWED_RED
from factory.skeleton import skeleton_violations
from factory.testdiff import TestDelta, classify_tests, is_test_path
from factory.vitest import exc_type

PYTEST = (sys.executable, "-m", "pytest")
WEB = "web"
APP_TEST = "web/src/App.test.tsx"

BASE_TS = """import { describe, it, expect } from "vitest";

describe("tableau", () => {
  it("affiche les colonnes", () => {
    expect(1).toBe(1);
  });

  it("sera supprime", () => {
    expect(1).toBe(1);
  });
});
"""

AFTER_TS = """import { describe, it, expect } from "vitest";

describe("tableau", () => {
  it("affiche les colonnes", () => {
      expect(1).toBe(1);
  });

  it("ajoute une carte", () => {
    expect(render()).toBe(2);
  });

  it("vert justifie", ({ task }) => {
    task.meta.factory_green_ok = "caractérise le comportement existant";
    expect(1).toBe(1);
  });

  it("vert sans marqueur", () => {
    expect(1).toBe(1);
  });

  it("ouvre le tiroir", () => {
    screen.getByRole("dialog");
  });

  it("appelle un squelette", () => {
    render();
  });
});
"""


def _assertion(
    title: str, status: str, messages: list[str], meta: dict[str, object]
) -> dict[str, object]:
    return {
        "ancestorTitles": ["tableau"],
        "title": title,
        "fullName": f"tableau {title}",
        "status": status,
        "failureMessages": messages,
        "meta": meta,
    }


def _report(web: Path) -> dict[str, object]:
    app = str(web / "src" / "App.test.tsx")
    broken = str(web / "src" / "Broken.test.tsx")
    return {
        "testResults": [
            {
                "name": app,
                "status": "failed",
                "message": "",
                "assertionResults": [
                    _assertion("affiche les colonnes", "passed", [], {}),
                    _assertion(
                        "ajoute une carte",
                        "failed",
                        ["AssertionError: expected 1 to be 2 // Object.is equality\n    at ..."],
                        {},
                    ),
                    _assertion(
                        "vert justifie",
                        "passed",
                        [],
                        {"factory_green_ok": "caractérise le comportement existant"},
                    ),
                    _assertion("vert sans marqueur", "passed", [], {}),
                    _assertion(
                        "ouvre le tiroir",
                        "failed",
                        [
                            "TestingLibraryElementError: Unable to find an element "
                            'with the role "dialog"'
                        ],
                        {},
                    ),
                    _assertion(
                        "appelle un squelette",
                        "failed",
                        ["Error: not implemented\n    at render"],
                        {},
                    ),
                ],
            },
            {
                "name": broken,
                "status": "failed",
                "message": 'Error: Failed to resolve import "./Absent" from "src/Broken.test.tsx"',
                "assertionResults": [],
            },
        ]
    }


def _fake_vitest(tmp_path: Path, report: dict[str, object]) -> tuple[str, ...]:
    """Faux Vitest : écrit le rapport donné dans le fichier de --outputFile."""
    data = tmp_path / "rapport-vitest.json"
    data.write_text(json.dumps(report))
    script = tmp_path / "faux_vitest.py"
    script.write_text(
        "import shutil, sys\n"
        "out = [a.split('=', 1)[1] for a in sys.argv if a.startswith('--outputFile=')][0]\n"
        f"shutil.copy({str(data)!r}, out)\n"
        "sys.exit(1)\n"
    )
    return (sys.executable, str(script))


def _project(tmp_path: Path, *, with_package: bool = True) -> tuple[Path, str]:
    project = tmp_path / "projet"
    (project / "tests").mkdir(parents=True)
    (project / WEB / "src").mkdir(parents=True)
    git(project, "init", "-q", "-b", "main")
    git(project, "config", "user.email", "t@example.com")
    git(project, "config", "user.name", "T")
    (project / "tests" / "test_rien.py").write_text("def test_rien():\n    assert True\n")
    if with_package:
        (project / WEB / "package.json").write_text(
            json.dumps({"devDependencies": {"vitest": "3.2.4"}})
        )
    (project / APP_TEST).write_text(BASE_TS)
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "base")
    base = git(project, "rev-parse", "HEAD")
    (project / APP_TEST).write_text(AFTER_TS)
    (project / WEB / "src" / "Broken.test.tsx").write_text('import "./Absent";\n')
    return project, base


@pytest.fixture
def delta(tmp_path: Path) -> TestDelta:
    project, base = _project(tmp_path)
    fake = _fake_vitest(tmp_path, _report(project / WEB))
    return classify_tests(project, base, pytest_cmd=PYTEST, vitest_cmd=fake)


def _id(title: str) -> str:
    return f"{APP_TEST}::tableau > {title}"


def test_un_test_vitest_rouge_sur_expect_est_nouveau_et_echoue_sur_une_assertion(
    delta: TestDelta,
) -> None:
    assert _id("ajoute une carte") in delta.new_or_changed
    result = delta.results[_id("ajoute une carte")]
    assert (result.outcome, result.exc_type) == ("failed", "AssertionError")


def test_un_fichier_vitest_qui_n_importe_pas_echoue_sur_une_erreur_refusee(
    delta: TestDelta,
) -> None:
    result = delta.results["web/src/Broken.test.tsx"]
    assert result.outcome == "error"
    assert result.exc_type not in ALLOWED_RED


def test_un_element_introuvable_et_un_squelette_sont_des_raisons_rouges_admises(
    delta: TestDelta,
) -> None:
    tiroir = delta.results[_id("ouvre le tiroir")]
    squelette = delta.results[_id("appelle un squelette")]
    assert tiroir.exc_type in ALLOWED_RED
    assert squelette.exc_type == "NotImplementedError"


def test_le_marqueur_vert_d_avance_vient_de_la_meta_du_test(delta: TestDelta) -> None:
    assert delta.results[_id("vert justifie")].green_ok_reason == (
        "caractérise le comportement existant"
    )
    assert delta.results[_id("vert sans marqueur")].green_ok_reason is None
    assert _id("vert sans marqueur") in delta.new_or_changed


def test_un_test_vitest_seulement_reformate_est_inchange(delta: TestDelta) -> None:
    assert _id("affiche les colonnes") in delta.unchanged


def test_un_test_vitest_supprime_est_signale(delta: TestDelta) -> None:
    assert _id("sera supprime") in delta.removed


@pytest.mark.parametrize(
    "path",
    ["web/src/App.test.tsx", "web/src/api.test.ts", "web/src/board.spec.tsx"],
)
def test_un_fichier_de_test_typescript_est_un_test_pour_l_etape_code(path: str) -> None:
    assert is_test_path(path)


@pytest.mark.factory_green_ok(reason="témoin : un fichier source TypeScript n'est pas un test")
def test_un_fichier_source_typescript_n_est_pas_un_test() -> None:
    assert not is_test_path("web/src/App.tsx")


def test_sans_package_json_vitest_n_est_jamais_lance(tmp_path: Path) -> None:
    project, base = _project(tmp_path, with_package=False)
    trap = tmp_path / "piege"
    script = tmp_path / "piege.py"
    script.write_text(f"open({str(trap)!r}, 'w').close()\n")
    delta = classify_tests(
        project, base, pytest_cmd=PYTEST, vitest_cmd=(sys.executable, str(script))
    )
    assert not trap.exists()
    assert all(not n.startswith(WEB) for n in delta.results)
    assert delta.results["tests/test_rien.py::test_rien"].outcome == "passed"


SKELETON_OK = """import type { Card } from "./types";

export interface BoardProps {
  cards: Card[];
}

export function Board(props: BoardProps): JSX.Element {
  throw new Error("not implemented");
}

export const fetchCards = async (): Promise<Card[]> => {
  throw new Error("not implemented");
};
"""

SKELETON_LOGIC = """export function Board(): JSX.Element {
  const total = 1 + 1;
  return <div>{total}</div>;
}
"""


def _skeleton_project(tmp_path: Path, source: str) -> Path:
    project = tmp_path / "projet"
    archi = project / "docs" / "features" / "demo"
    archi.mkdir(parents=True)
    (archi / "architecture.md").write_text("```factory-skeleton\nweb/src/Board.tsx\n```\n")
    git(project, "init", "-q", "-b", "main")
    git(project, "config", "user.email", "t@example.com")
    git(project, "config", "user.name", "T")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "base")
    (project / "web" / "src").mkdir(parents=True)
    (project / "web" / "src" / "Board.tsx").write_text(source)
    return project


def test_un_squelette_typescript_qui_contient_de_la_logique_est_refuse(tmp_path: Path) -> None:
    project = _skeleton_project(tmp_path, SKELETON_LOGIC)
    found = skeleton_violations(project, "demo", "HEAD")
    assert any("web/src/Board.tsx" in f and "ligne 2" in f for f in found)


def test_un_squelette_typescript_qui_ne_fait_que_lever_est_accepte(tmp_path: Path) -> None:
    project = _skeleton_project(tmp_path, SKELETON_OK)
    assert skeleton_violations(project, "demo", "HEAD") == []


# --- Ticket 43 : rapports réels de Vitest ---------------------------------------


@pytest.mark.parametrize(
    "message",
    [
        "Error: Unable to find a label with the text of: /adresse e-mail/i\n\nIgnored nodes",
        'Error: Unable to find role="button" and name `/google/i`\n\nIgnored nodes',
        "Error: Unable to find an element with the text: eleve@example.com.",
    ],
)
def test_un_element_introuvable_ecrit_par_vitest_est_un_rouge_admis(message: str) -> None:
    assert exc_type([message]) == "TestingLibraryElementError"


def test_une_erreur_quelconque_reste_refusee() -> None:
    assert exc_type(["Error: boom\n    at x"]) not in ALLOWED_RED


EACH_TS = """import { describe, it, expect } from "vitest";

describe("client", () => {
  it.each(["a.md", "b.md"])("nomme le livrable %s", (name) => {
    expect(name).toBeTruthy();
  });
});
"""


def test_un_test_au_titre_dynamique_d_un_fichier_inchange_est_inchange(tmp_path: Path) -> None:
    project, base = _project(tmp_path)
    each = project / WEB / "src" / "Each.test.ts"
    each.write_text(EACH_TS)
    git(project, "add", "web/src/Each.test.ts")
    git(project, "commit", "-q", "-m", "each")
    base = git(project, "rev-parse", "HEAD")
    report: dict[str, object] = {
        "testResults": [
            {
                "name": str(each),
                "status": "passed",
                "message": "",
                "assertionResults": [
                    {
                        "ancestorTitles": ["client"],
                        "title": f"nomme le livrable {n}",
                        "status": "passed",
                        "failureMessages": [],
                        "meta": {},
                    }
                    for n in ("a.md", "b.md")
                ],
            }
        ]
    }
    delta = classify_tests(
        project, base, pytest_cmd=PYTEST, vitest_cmd=_fake_vitest(tmp_path, report)
    )
    ids = {f"web/src/Each.test.ts::client > nomme le livrable {n}" for n in ("a.md", "b.md")}
    assert ids <= delta.unchanged
    assert not ids & delta.new_or_changed


# --- Ticket 44 : assertions de jest-dom ------------------------------------------


@pytest.mark.parametrize(
    "message",
    [
        "Error: \x1b[2mexpect(\x1b[22m\x1b[31melement\x1b[39m\x1b[2m).toHaveAttribute("
        '\x1b[22m\x1b[32m"data-highlighted"\x1b[39m) // element.getAttribute',
        "Error: expect(element).toBeInTheDocument()\n\nreceived value must be an HTMLElement",
    ],
)
def test_une_assertion_de_jest_dom_est_un_rouge_admis(message: str) -> None:
    assert exc_type([message]) == "AssertionError"
