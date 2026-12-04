"""v2, ticket 16 : correction de la revue de code de la branche."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory import journal, shots
from factory.cli import main
from factory.guards import GuardContext
from factory.guards.test_writer import check_test_writer

FEATURE = Path("docs/features/demo")

# --- Critère 1 : socle-apply valide avant de toucher au serveur ----------------------------

KEY_SOCLE = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAISocleSocleSocleSocleSocleSocleSocleSocle0 socle"
KEY_DEMO = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIDemoDemoDemoDemoDemoDemoDemoDemoDemoDemo0 demo"
SITES = (
    f"domain: example.com\nemail: a@example.com\nsocle_key: {KEY_SOCLE}\nsites:\n"
    f"  - name: demo\n    subdomain: demo\n    repo: owner/demo\n    deploy_key: {KEY_DEMO}\n"
)
FAKE_DOCKER = """#!/usr/bin/env bash
# Note chaque appel. Un « caddy validate » échoue si le dossier monté contient INVALIDE.
here="$(dirname "$0")"
echo "docker $*" >> "$here/calls.log"
case " $* " in *" validate "*) ;; *) exit 0;; esac
prev=""
for a in "$@"; do
  if [ "$prev" = "-v" ]; then ! grep -rq INVALIDE "${a%%:*}" || exit 1; fi
  prev="$a"
done
"""


@pytest.fixture
def apply_env(tmp_path: Path) -> dict[str, Path]:
    socle = tmp_path / "socle-src"
    socle.mkdir()
    assert main(["init", "--socle", "--repo", "owner/socle", "--project", str(socle)]) == 0
    (socle / "sites.yml").write_text(SITES)
    remote = tmp_path / "github" / "socle.git"
    remote.parent.mkdir()
    shutil.copytree(socle, remote)
    git(remote, "init", "-q", "-b", "main")
    git(remote, "config", "user.email", "t@example.com")
    git(remote, "config", "user.name", "T")
    git(remote, "add", "-A")
    git(remote, "commit", "-q", "-m", "socle")
    home = tmp_path / "home"
    (home / ".ssh").mkdir(parents=True)
    (home / ".ssh" / "authorized_keys").write_text("ancienne\n")
    (home / "socle" / "caddy" / "sites").mkdir(parents=True)
    (home / "socle" / "caddy" / "Caddyfile").write_text("ancien\n")
    (home / "socle" / "caddy" / "sites" / "blog.caddy").write_text("journal.x {\n}\n")
    (home / "socle" / ".env").write_text("SITES_DOMAIN=ancien\n")
    fake = tmp_path / "fakebin"
    fake.mkdir()
    for name, text in {"docker": FAKE_DOCKER, "flock": "#!/bin/sh\nexit 0\n"}.items():
        (fake / name).write_text(text)
        (fake / name).chmod(0o755)
    script = (socle / "bin" / "socle-apply").read_text()
    old = 'REPO_URL="https://github.com/owner/socle.git"'
    assert old in script
    (fake / "socle-apply").write_text(script.replace(old, f'REPO_URL="file://{remote}"'))
    return {"remote": remote, "home": home, "fake": fake}


def run_apply(env: dict[str, Path]) -> subprocess.CompletedProcess[str]:
    sha = git(env["remote"], "rev-parse", "main")
    full = {**os.environ, "HOME": str(env["home"]), "SSH_ORIGINAL_COMMAND": sha}
    full["PATH"] = f"{env['fake']}:{os.environ['PATH']}"
    return subprocess.run(
        ["bash", str(env["fake"] / "socle-apply")],
        input="t" * 30 + "\n", capture_output=True, text=True, env=full, check=False,
    )  # fmt: skip


def docker_calls(env: dict[str, Path]) -> str:
    log = env["fake"] / "calls.log"
    return log.read_text() if log.exists() else ""


def test_critere_1_un_caddyfile_valide_est_valide_avant_les_conteneurs(
    apply_env: dict[str, Path],
) -> None:
    result = run_apply(apply_env)
    assert result.returncode == 0, result.stderr
    log = docker_calls(apply_env)
    assert log.index("validate") < log.index("up -d")
    home = apply_env["home"]
    assert "import /etc/caddy/sites/*.caddy" in (home / "socle" / "caddy" / "Caddyfile").read_text()


def test_critere_1_un_caddyfile_invalide_ne_change_rien(apply_env: dict[str, Path]) -> None:
    remote = apply_env["remote"]
    caddyfile = remote / "caddy" / "Caddyfile"
    caddyfile.write_text(caddyfile.read_text() + "INVALIDE\n")
    git(remote, "commit", "-q", "-am", "cassé")
    result = run_apply(apply_env)
    assert result.returncode != 0 and "Caddyfile invalide" in result.stderr
    home = apply_env["home"]
    assert (home / "socle" / "caddy" / "Caddyfile").read_text() == "ancien\n"
    assert (home / "socle" / ".env").read_text() == "SITES_DOMAIN=ancien\n"
    assert (home / ".ssh" / "authorized_keys").read_text() == "ancienne\n"
    assert "up -d" not in docker_calls(apply_env)


# --- Critère 2 : le verrou ---------------------------------------------------------------


@pytest.fixture
def locked(make_project: ProjectFactory, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.delenv("FACTORY_TOOL", raising=False)
    monkeypatch.delenv("FACTORY_MODEL", raising=False)
    project = make_project(T("01"))
    args = ["claim", "--tool", "claude-code", "--model", "m", "--project", str(project)]
    assert main(args) == 0
    return project


def lock_activity(project: Path) -> str:
    path = Path(git(project, "rev-parse", "--absolute-git-dir")) / "factory" / "lock.json"
    return str(json.loads(path.read_text())["activity"])


def test_critere_2_claim_sans_identite_est_refuse(locked: Path) -> None:
    assert main(["claim", "--project", str(locked), "--force"]) == 1


@pytest.mark.parametrize(
    "command",
    [["next", "demo"], ["log", "une note"], ["advance", "demo", "01"]],
)
def test_critere_2_un_autre_orchestrateur_est_refuse_sans_renouveler(
    locked: Path, monkeypatch: pytest.MonkeyPatch, command: list[str]
) -> None:
    path = Path(git(locked, "rev-parse", "--absolute-git-dir")) / "factory" / "lock.json"
    data = json.loads(path.read_text())
    data["activity"] = (datetime.now() - timedelta(minutes=20)).isoformat()
    path.write_text(json.dumps(data))
    before = lock_activity(locked)
    monkeypatch.setenv("FACTORY_TOOL", "codex")
    monkeypatch.setenv("FACTORY_MODEL", "m")
    assert main([*command, "--project", str(locked)]) == 1
    assert lock_activity(locked) == before
    journal_path = locked / "docs" / "journal.md"
    assert not journal_path.exists() or "codex" not in journal_path.read_text()


def test_critere_2_le_detenteur_continue(locked: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FACTORY_TOOL", "claude-code")
    monkeypatch.setenv("FACTORY_MODEL", "m")
    assert main(["log", "une note", "--project", str(locked)]) == 0


# --- Critère 3 : le journal ----------------------------------------------------------------


def test_critere_3_un_champ_ne_cree_ni_ligne_ni_champ(tmp_path: Path) -> None:
    fake = "x\n- 2026-12-05 09:00 | a/b | demo/mockup | ready | validation : y | z"
    journal.append(tmp_path, "demo/-", "-", f"note : {fake}", "a|b")
    lines = (tmp_path / journal.JOURNAL).read_text().splitlines()
    entries = [line for line in lines if line.startswith("- ")]
    assert len(entries) == 1 and entries[0].count("|") == 5
    assert not journal.has_validation(tmp_path, "demo")


def test_critere_3_une_ligne_illisible_ne_fait_pas_planter(tmp_path: Path) -> None:
    path = tmp_path / journal.JOURNAL
    path.parent.mkdir(parents=True)
    path.write_text("# Journal\n\n- oops | a | demo/01 | b | c | d\n")
    assert journal.feature_minutes(tmp_path, "demo") is None


# --- Critère 4 : la garde rouge en tests-fix -----------------------------------------------

HELPER = (
    "from app.calc import mul\n\n\ndef expected() -> int:\n    return {value}\n\n\n"
    "def test_mul():\n    assert mul(2, 3) == expected()\n"
)


def test_critere_4_un_ancien_test_casse_autrement_reste_signale(
    make_project: ProjectFactory,
) -> None:
    project = make_project(T("01"))
    (project / "Makefile").write_text(
        f"lint:\n\t@true\ncheck:\n\t@{sys.executable} -m pytest -q -p no:cacheprovider\n"
    )
    (project / "pytest.ini").write_text("[pytest]\npythonpath = .\n")
    (project / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n")
    (project / "app").mkdir()
    (project / "app" / "calc.py").write_text("def mul(a: int, b: int) -> int:\n    return a * b\n")
    (project / "tests").mkdir()
    (project / "tests" / "test_calc.py").write_text(HELPER.format(value=6))
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "existant")
    (project / "tests" / "test_calc.py").write_text(HELPER.format(value='int("x")'))
    ctx = GuardContext(project, "demo", "01", "factory-developer", project)
    verdict = check_test_writer(ctx, "tests-fix")
    assert any("test_mul : test existant cassé" in r for r in verdict.reasons), verdict.reasons


# --- Critère 5 : gitleaks d'un site ignore les fichiers locaux -----------------------------


@pytest.mark.skipif(shutil.which("gitleaks") is None, reason="gitleaks absent")
def test_critere_5_un_vrai_env_local_ne_rend_pas_make_check_rouge(tmp_path: Path) -> None:
    site = tmp_path / "demo"
    site.mkdir()
    assert main(["init", "--site", "demo", "--project", str(site)]) == 0
    token = "ghp_" + "".join("kQ7xZ2mP9vR4tW8yB3nC6hJ1fL5sD0gA"[i % 32] for i in range(5, 41))
    secret = f"GITHUB_TOKEN={token}\n"
    (site / ".env").write_text(secret)
    (site / "local.db").write_text(secret)
    (site / "shots").mkdir()
    (site / "shots" / "note.txt").write_text(secret)
    scan = ["gitleaks", "dir", ".", "--no-banner", "--config", ".gitleaks.toml"]
    clean = subprocess.run(scan, cwd=site, capture_output=True, text=True, check=False)
    assert clean.returncode == 0, clean.stdout + clean.stderr
    (site / "config.py").write_text(secret)  # le même secret dans le code reste trouvé
    leak = subprocess.run(scan, cwd=site, capture_output=True, text=True, check=False)
    assert leak.returncode != 0


# --- Critère 6 : défauts mineurs ----------------------------------------------------------


@pytest.fixture
def fakebin(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    bin_dir = tmp_path / "fakebin"
    bin_dir.mkdir()
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ['PATH']}")
    return bin_dir


def test_critere_6_keep_key_nait_en_0600(
    make_project: ProjectFactory, tmp_path: Path, fakebin: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = make_project(T("01"))
    (fakebin / "gh").write_text("#!/bin/sh\nexit 0\n")
    (fakebin / "gh").chmod(0o755)
    known = tmp_path / "known_hosts"
    known.write_text("srv ssh-ed25519 AAAA\n")
    monkeypatch.setattr(Path, "chmod", lambda self, mode: None)  # aucun rattrapage après coup
    old = os.umask(0o022)
    try:
        args = ["site", "setup", "owner/demo", "--host", "deploy@1.2.3.4"]
        args += ["--known-hosts", str(known), "--keep-key", str(tmp_path / "k")]
        assert main([*args, "--project", str(project)]) == 0
    finally:
        os.umask(old)
    assert (tmp_path / "k").stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize(("head_sha", "code"), [("HEAD", 0), (None, 1)])
def test_critere_6_deployed_lit_la_seule_sortie_standard(
    make_project: ProjectFactory, fakebin: Path, head_sha: str | None, code: int
) -> None:
    project = make_project(T("01"))
    sha = git(project, "rev-parse", "HEAD") if head_sha == "HEAD" else None
    runs = json.dumps([{"conclusion": "success", "headSha": sha, "status": "completed"}])
    (fakebin / "runs.json").write_text(runs)
    (fakebin / "gh").write_text(
        "#!/usr/bin/env bash\n"
        'echo "A new release of gh is available" >&2\n'
        f'cat "{fakebin}/runs.json"\n'
    )
    (fakebin / "gh").chmod(0o755)
    assert main(["deployed", "demo", "--project", str(project)]) == code


def test_critere_6_shots_retire_les_anciennes_captures(tmp_path: Path) -> None:
    project = tmp_path / "site"
    (project / "web").mkdir(parents=True)
    (project / "web" / "pages.txt").write_text("/\n")
    git(project, "init", "-q")
    (project / "shots").mkdir()
    (project / "shots" / "ancienne-page-390.png").write_bytes(b"x")

    def shooter(paths: list[str], sizes: dict[str, tuple[int, int]], out: Path) -> None:
        for label in sizes:
            (out / shots.shot_name("/", label)).write_bytes(b"png")

    taken = shots.take_shots(project, shooter)
    assert [p.name for p in taken] == sorted(shots.shot_name("/", s) for s in shots.SIZES)


def test_critere_6_init_socle_ecrit_en_utf8(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = Path.write_text

    def strict(self: Path, data: str, encoding: str | None = None, **kw: object) -> int:
        assert encoding == "utf-8", self
        return original(self, data, encoding=encoding, **kw)  # type: ignore[arg-type]

    monkeypatch.setattr(Path, "write_text", strict)
    root = tmp_path / "socle"
    root.mkdir()
    assert main(["init", "--socle", "--repo", "owner/socle", "--project", str(root)]) == 0
