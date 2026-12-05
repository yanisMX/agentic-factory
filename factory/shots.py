"""Captures d'écran des pages principales (v2, ticket 09) : mobile et bureau.

Les pages principales sont listées dans `web/pages.txt`, une par ligne (défaut : `/`).
La commande construit le front, le sert avec `vite preview`, puis prend les captures avec
Playwright. Elles vont dans `shots/`, ignoré par git via `.git/info/exclude`.
"""

from __future__ import annotations

import socket
import time
from collections.abc import Callable
from pathlib import Path

from factory import gitops, runner

SIZES = {"mobile": (390, 844), "desktop": (1440, 900)}
OUT = "shots"
SETTLE = "--wait-for-timeout=1000"  # laisse finir les animations d'entrée (Motion)
Shooter = Callable[[list[str], dict[str, tuple[int, int]], Path], None]


class ShotsError(Exception):
    """Captures impossibles (build, serveur ou Playwright en échec)."""


def pages(project: Path) -> list[str]:
    path = project / "web" / "pages.txt"
    if not path.exists():
        return ["/"]
    found = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()]
    return [p for p in found if p.startswith("/")] or ["/"]


def shot_name(page: str, label: str) -> str:
    slug = page.strip("/").replace("/", "-") or "accueil"
    return f"{slug}-{label}.png"


def _ignore(project: Path) -> None:
    exclude = gitops.git_dir(project) / "info" / "exclude"
    exclude.parent.mkdir(parents=True, exist_ok=True)
    text = exclude.read_text(encoding="utf-8") if exclude.exists() else ""
    if f"/{OUT}/" not in text.splitlines():
        exclude.write_text(text + ("" if text.endswith("\n") or not text else "\n") + f"/{OUT}/\n")


def take_shots(project: Path, shooter: Shooter | None = None) -> list[Path]:
    _ignore(project)
    out = project / OUT
    out.mkdir(exist_ok=True)
    for old in out.glob("*.png"):  # une page retirée de pages.txt ne garde pas sa capture
        old.unlink()
    (shooter or _playwright(project))(pages(project), SIZES, out)
    return sorted(out.glob("*.png"))


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait(port: int, timeout: float = 30) -> None:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.2)
    raise ShotsError(f"vite preview ne répond pas sur le port {port}")


def _playwright(project: Path) -> Shooter:
    web = project / "web"

    def shoot(paths: list[str], sizes: dict[str, tuple[int, int]], out: Path) -> None:
        build = runner.run(web, "npm", "run", "--silent", "build")
        if build.returncode != 0:
            raise ShotsError(f"build du front en échec : {build.output.strip()[-500:]}")
        install = runner.run(web, "npx", "--no-install", "playwright", "install", "chromium")
        if install.returncode != 0:
            raise ShotsError(f"Chromium introuvable : {install.output.strip()[-500:]}")
        port = _free_port()
        preview = ("vite", "preview", "--host", "127.0.0.1", "--port", str(port), "--strictPort")
        server = runner.start(web, "npx", "--no-install", *preview)
        try:
            _wait(port)
            for page in paths:
                for label, (width, height) in sizes.items():
                    result = runner.run(
                        web, "npx", "--no-install", "playwright", "screenshot",
                        f"--viewport-size={width},{height}", "--full-page", SETTLE,
                        f"http://127.0.0.1:{port}{page}", str(out / shot_name(page, label)),
                    )  # fmt: skip
                    if result.returncode != 0:
                        raise ShotsError(f"capture {page} {label} : {result.output[-500:]}")
        finally:
            runner.stop(server)

    return shoot
