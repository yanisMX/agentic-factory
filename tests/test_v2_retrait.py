"""v2, ticket 17 : retrait d'un site par le socle."""

from __future__ import annotations

from pathlib import Path

import pytest
from socle_fakes import KEY_SOCLE, docker_calls, make_apply, run_apply

KEY_DEMO = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIDemoDemoDemoDemoDemoDemoDemoDemoDemoDemo0 demo"
SITES = (
    f"domain: example.com\nsocle_key: {KEY_SOCLE}\nsites:\n"
    f"  - name: demo\n    subdomain: demo\n    repo: owner/demo\n    deploy_key: {KEY_DEMO}\n"
)


@pytest.fixture
def env(tmp_path: Path) -> dict[str, Path]:
    env = make_apply(tmp_path, SITES)
    socle = env["home"] / "socle"
    sites = socle / "caddy" / "sites"
    (sites / "demo.caddy").write_text("demo.x {\n}\n")
    (sites / "old.caddy").write_text("old.x {\n\tINVALIDE\n}\n")  # invalide : il ne compte plus
    for name in ("demo", "old"):
        (socle / "apps" / name).mkdir(parents=True)
        (socle / "apps" / name / "compose.yml").write_text(f"name: {name}\n")
        (socle / "apps" / f".{name}-deployed").write_text("a" * 40 + "\n")
    return env


def test_critere_1_la_route_d_un_site_retire_disparait_avant_le_rechargement(
    env: dict[str, Path],
) -> None:
    result = run_apply(env)
    assert result.returncode == 0, result.stderr
    sites = env["home"] / "socle" / "caddy" / "sites"
    assert not (sites / "old.caddy").exists()
    assert not (sites / "blog.caddy").exists()  # blog n'est pas non plus dans sites.yml
    assert "caddy reload" in docker_calls(env)


def test_critere_2_ses_conteneurs_s_arretent_sans_toucher_aux_volumes(
    env: dict[str, Path],
) -> None:
    assert run_apply(env).returncode == 0
    log = docker_calls(env)
    assert "docker compose -p old down" in log
    assert "-p demo down" not in log
    assert not [line for line in log.splitlines() if " down" in line and "-v" in line.split()]
    assert log.index("caddy reload") < log.index("-p old down")  # route retirée d'abord


def test_critere_3_son_dossier_est_archive_et_son_commit_oublie(env: dict[str, Path]) -> None:
    assert run_apply(env).returncode == 0
    apps = env["home"] / "socle" / "apps"
    assert not (apps / "old").exists() and not (apps / ".old-deployed").exists()
    (archived,) = (apps / ".retired").iterdir()
    assert archived.name.startswith("old-") and (archived / "compose.yml").is_file()


def test_critere_4_un_site_liste_garde_tout(env: dict[str, Path]) -> None:
    assert run_apply(env).returncode == 0
    socle = env["home"] / "socle"
    assert (socle / "caddy" / "sites" / "demo.caddy").read_text() == "demo.x {\n}\n"
    assert (socle / "apps" / "demo" / "compose.yml").is_file()
    assert (socle / "apps" / ".demo-deployed").is_file()
