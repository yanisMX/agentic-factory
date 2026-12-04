#!/usr/bin/env bash
# Rejoue les abus d'une clé de site bridée. Chaque tentative doit échouer.
# Usage : scripts/verify-site-key.sh deploy@<serveur> <clé privée du site> <site>
# Sort en erreur si une seule tentative réussit.
set -uo pipefail

[ $# -eq 3 ] || { echo "usage : $0 deploy@<serveur> <clé privée> <site>" >&2; exit 2; }
host="$1"; key="$2"; site="$3"
other="pirate-$site"
opts=(-i "$key" -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=10)
failures=0

expect_refusal() {
  local label="$1"; shift
  if "$@" </dev/null >/dev/null 2>&1; then
    echo "ÉCHEC : $label a réussi"
    failures=$((failures + 1))
  else
    echo "OK : $label refusé"
  fi
}

fake_sha="$(printf '0%.0s' $(seq 1 40))"
fake_token="$(printf 'x%.0s' $(seq 1 30))"
expect_refusal "shell" ssh "${opts[@]}" "$host"
expect_refusal "commande piégée (;)" ssh "${opts[@]}" "$host" "$fake_sha; id"
expect_refusal "commande piégée (\$())" ssh "${opts[@]}" "$host" '$(id)'
expect_refusal "PTY" ssh -tt "${opts[@]}" "$host" "$fake_sha"
expect_refusal "autre site (argument)" ssh "${opts[@]}" "$host" "$fake_sha $other"
# Un commit hors de main (ici, un SHA inventé) ne se déploie jamais, même avec un jeton.
if printf '%s\n' "$fake_token" | ssh "${opts[@]}" "$host" "$fake_sha" >/dev/null 2>&1; then
  echo "ÉCHEC : commit hors de main a réussi"
  failures=$((failures + 1))
else
  echo "OK : commit hors de main refusé"
fi

# Tunnel : -N ouvre une redirection locale ; si elle mène au sshd du serveur, la clé tunnelise.
port=$((20000 + RANDOM % 20000))
ssh -N -o ExitOnForwardFailure=yes -L "$port:127.0.0.1:22" "${opts[@]}" "$host" 2>/dev/null &
tunnel=$!
sleep 3
banner="$(nc -w 3 127.0.0.1 "$port" </dev/null 2>/dev/null | head -c 4 || true)"
kill "$tunnel" 2>/dev/null || true
if [ "$banner" = "SSH-" ]; then
  echo "ÉCHEC : tunnel a réussi"
  failures=$((failures + 1))
else
  echo "OK : tunnel refusé"
fi

[ "$failures" -eq 0 ] && echo "Clé de $site : toutes les tentatives d'abus sont refusées."
exit "$failures"
