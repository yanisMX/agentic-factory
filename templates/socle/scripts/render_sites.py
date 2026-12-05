"""Lit sites.yml (format strict, sans dépendance) et produit les clés bridées ou l'environnement.

Usage : python3 render_sites.py keys|env|entries|names < sites.yml
- keys : authorized_keys de l'utilisateur deploy. La clé du socle ne lance que socle-apply ;
  la clé d'un site ne lance que `site-deploy <nom> <sous-domaine> <dépôt>`, fixés ici, jamais
  par elle.
  Un site au champ `entry` (kanban-agent) garde son propre point d'entrée : sa clé ne lance que
  `/home/deploy/bin/<entry>`, sans argument.
- env : SITES_DOMAIN pour le Caddy partagé.
- entries : les points d'entrée propres, un par ligne, que socle-apply amorce.
- names : les noms des sites, un par ligne ; socle-apply retire du serveur les autres.
Toute ligne inattendue, toute valeur mal formée ou en double est refusée : rien n'est écrit.
"""

from __future__ import annotations

import re
import sys

NAME = re.compile(r"^[a-z][a-z0-9-]{0,40}$")
DOMAIN = re.compile(r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}$")
# Une clé publique seule : type, base64, commentaire simple. Pas d'option possible devant.
KEY = re.compile(
    r"^(ssh-ed25519|ecdsa-sha2-nistp256) [A-Za-z0-9+/]{40,}={0,3}( [A-Za-z0-9@._-]+)?$"
)
REPO = re.compile(r"^[A-Za-z0-9_-][A-Za-z0-9_.-]*/[A-Za-z0-9_-][A-Za-z0-9_.-]*$")
SITE_FIELDS = ("name", "subdomain", "repo", "deploy_key")
OPTIONAL_FIELDS = ("entry",)
RESERVED_ENTRIES = ("site-deploy", "socle-apply")


class SitesError(Exception):
    pass


def parse(text: str) -> tuple[dict[str, str], list[dict[str, str]]]:
    top: dict[str, str] = {}
    sites: list[dict[str, str]] = []
    in_sites = False
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        top_match = re.match(r"^([a-z_]+):\s*(.*)$", line)
        item = re.match(r"^  - ([a-z_]+):\s*(.+)$", line)
        field = re.match(r"^    ([a-z_]+):\s*(.+)$", line)
        if top_match:
            key, value = top_match.groups()
            if key in top or (key == "sites") == bool(value) or key == "sites" and in_sites:
                raise SitesError(f"ligne {number} : {key} inattendu")
            in_sites = key == "sites"
            if not in_sites:
                top[key] = value
        elif in_sites and item:
            sites.append({item.group(1): item.group(2)})
        elif in_sites and field and sites:
            key, value = field.groups()
            if key in sites[-1]:
                raise SitesError(f"ligne {number} : {key} en double")
            sites[-1][key] = value
        else:
            raise SitesError(f"ligne {number} : format inattendu")
    return top, sites


def check(top: dict[str, str], sites: list[dict[str, str]]) -> None:
    if set(top) != {"domain", "socle_key"}:
        raise SitesError("champs attendus : domain, socle_key, sites")
    if not DOMAIN.match(top["domain"]):
        raise SitesError("domain mal formé")
    keys = [top["socle_key"]]
    for site in sites:
        if not set(SITE_FIELDS) <= set(site) <= set(SITE_FIELDS + OPTIONAL_FIELDS):
            raise SitesError(f"site {site.get('name', '?')} : champs attendus {SITE_FIELDS}")
        if not NAME.match(site["name"]) or not NAME.match(site["subdomain"]):
            raise SitesError(f"site {site['name']!r} : nom ou sous-domaine mal formé")
        if not REPO.match(site["repo"]) or ".." in site["repo"]:
            raise SitesError(f"site {site['name']!r} : repo attendu propriétaire/nom")
        entry = site.get("entry")
        if entry is not None and (not NAME.match(entry) or entry in RESERVED_ENTRIES):
            raise SitesError(f"site {site['name']!r} : entry mal formé ou réservé")
        keys.append(site["deploy_key"])
    for key in keys:
        if not KEY.match(key):
            raise SitesError("clé publique mal formée (une clé seule, sans option)")
    # Comparer la partie base64 : deux commentaires différents ne font pas deux clés.
    bodies = [key.split()[1] for key in keys]
    for label, values in (
        ("clé", bodies),
        ("nom", [s["name"] for s in sites]),
        ("sous-domaine", [s["subdomain"] for s in sites]),
    ):
        if len(set(values)) != len(values):
            raise SitesError(f"{label} en double : une clé ou un site doit rester unique")


def keys(top: dict[str, str], sites: list[dict[str, str]]) -> str:
    lines = [f'restrict,command="/home/deploy/bin/socle-apply" {top["socle_key"]}']
    for s in sites:
        if "entry" in s:
            command = f"/home/deploy/bin/{s['entry']}"
        else:
            command = f"/home/deploy/bin/site-deploy {s['name']} {s['subdomain']} {s['repo']}"
        lines.append(f'restrict,command="{command}" {s["deploy_key"]}')
    return "\n".join(lines) + "\n"


def main() -> int:
    what = sys.argv[1] if len(sys.argv) == 2 else ""
    try:
        top, sites = parse(sys.stdin.read())
        check(top, sites)
    except SitesError as exc:
        print(f"sites.yml : {exc}", file=sys.stderr)
        return 1
    if what == "keys":
        sys.stdout.write(keys(top, sites))
    elif what == "names":
        sys.stdout.write("".join(f"{s['name']}\n" for s in sites))
    elif what == "entries":
        sys.stdout.write("".join(f"{s['entry']}\n" for s in sites if "entry" in s))
    elif what == "env":
        sys.stdout.write(f"SITES_DOMAIN={top['domain']}\n")
    else:
        print("usage : render_sites.py keys|env|entries|names < sites.yml", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
