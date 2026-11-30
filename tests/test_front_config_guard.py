"""Ticket 42 — le garde protège la configuration du front."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import ProjectFactory, git
from test_config_guard import build, refusal

from factory.advance import advance
from factory.next_step import next_step

FRONT = {
    "web/package.json": '{"devDependencies": {"eslint": "9.0.0"}}\n',
    "web/package-lock.json": '{"lockfileVersion": 3}\n',
    "web/eslint.config.js": "export default [];\n",
    "web/tsconfig.json": '{"compilerOptions": {"strict": true}}\n',
    "web/tsconfig.app.json": '{"compilerOptions": {"strict": true}}\n',
    "web/vite.config.ts": "export default {};\n",
    "web/vitest.config.ts": "export default {};\n",
}


def with_front(make_project: ProjectFactory, factory: Path, kind: str | None = None) -> Path:
    project = build(make_project, factory, kind=kind)
    (project / "web").mkdir()
    for rel, text in FRONT.items():
        (project / rel).write_text(text)
    (project / "web" / "node_modules" / "x").mkdir(parents=True)
    (project / "web" / "node_modules" / "x" / "package.json").write_text("{}\n")
    git(project, "add", "-A", "--", "web/package.json", "web/package-lock.json")
    git(project, "add", "--", *[r for r in FRONT if r not in ("web/package.json",)])
    git(project, "commit", "-q", "--amend", "--no-edit")
    next_step(project, "demo", factory_root=factory)
    return project


@pytest.mark.parametrize("rel", sorted(FRONT))
def test_un_fichier_de_configuration_du_front_modifie_est_refuse(
    make_project: ProjectFactory, fake_factory: Path, rel: str
) -> None:
    project = with_front(make_project, fake_factory)
    (project / rel).write_text(FRONT[rel] + "\n// affaibli\n")
    assert f"{rel} : configuration des contrôles" in refusal(project, fake_factory)


def test_un_ticket_d_outillage_peut_changer_la_configuration_du_front(
    make_project: ProjectFactory, fake_factory: Path
) -> None:
    project = with_front(make_project, fake_factory, kind="tooling")
    (project / "web" / "eslint.config.js").write_text("export default [{ rules: {} }];\n")
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert result.ok, result.reasons


@pytest.mark.factory_green_ok(reason="témoin : node_modules n'est pas de la configuration")
def test_un_package_json_de_node_modules_n_est_pas_de_la_configuration(
    make_project: ProjectFactory, fake_factory: Path
) -> None:
    project = with_front(make_project, fake_factory)
    (project / "web" / "node_modules" / "x" / "package.json").write_text('{"a": 1}\n')
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert result.ok, result.reasons
