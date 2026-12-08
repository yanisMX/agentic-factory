"""Durcissement des adaptateurs d'outil (ticket 16).

Seam : `factory.tools.ADAPTERS`, sur les fixtures de `tests/fixtures/tools/`.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from fnmatch import fnmatchcase
from pathlib import Path

import pytest

from factory import tools
from factory.machine import READ_ONLY_ROLES, ROLES
from factory.roles import RoleSetting
from factory.tools import PassSpec, ToolEvent

FIXTURES = Path(__file__).parent / "fixtures" / "tools"
UUID = "01a252d8-8d9f-7260-9ac3-7339fe26334c"
OUTILS = ("codex", "agy", "claude-code")
FORGES = ("--dangerously-bypass-approvals-and-sandbox", "", "pas-un-uuid", UUID + " --trust")


def spec(
    tool: str,
    role: str = "developer",
    *,
    resume_id: str | None = None,
    session_id: str | None = None,
) -> PassSpec:
    return PassSpec(
        project="/work/projet",
        feature="f",
        ticket="16",
        role=role,
        setting=RoleSetting(tool, "m-test.1", "high", 60, "usine"),
        read_only=role in READ_ONLY_ROLES,
        prompt="Fais ceci",
        resume_id=resume_id,
        session_id=session_id,
        scratch_dir="/work/scratch",
        last_message_path="/work/tmp/last.md",
        hook_command="/usr/bin/factory-hook pre-bash",
    )


def has_pair(argv: Sequence[str], option: str, value: str) -> bool:
    return any(a == option and b == value for a, b in zip(argv, argv[1:], strict=False))


def stream(tool: str, source: Sequence[str]) -> list[ToolEvent]:
    events: list[ToolEvent] = []
    for line in source:
        events.extend(tools.ADAPTERS[tool].events(line))
    return events


# --- Critère 1 : identifiants de conversation refusés par invocation -----------


@pytest.mark.parametrize("tool", OUTILS)
@pytest.mark.parametrize("forge", FORGES)
def test_critere_1_resume_id_invalide_refuse(tool: str, forge: str) -> None:
    with pytest.raises(ValueError):
        tools.ADAPTERS[tool].invocation(spec(tool, resume_id=forge))


@pytest.mark.parametrize("tool", OUTILS)
@pytest.mark.parametrize("forge", FORGES)
def test_critere_1_session_id_invalide_refuse(tool: str, forge: str) -> None:
    with pytest.raises(ValueError):
        tools.ADAPTERS[tool].invocation(spec(tool, session_id=forge))


@pytest.mark.parametrize("tool", OUTILS)
def test_critere_1_identifiant_valide_reste_accepte(tool: str) -> None:
    adapter = tools.ADAPTERS[tool]
    assert UUID in adapter.invocation(spec(tool, resume_id=UUID)).argv


# --- Critère 2 : réseau de la sandbox Codex coupé -------------------------------

RESEAU = "sandbox_workspace_write.network_access=false"


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("resume", (None, UUID))
def test_critere_2_codex_coupe_le_reseau_de_la_sandbox(role: str, resume: str | None) -> None:
    argv = tools.ADAPTERS["codex"].invocation(spec("codex", role, resume_id=resume)).argv
    assert has_pair(argv, "-c", RESEAU)


# --- Critère 3 : hook_command, trois cas ----------------------------------------

ILLISIBLES: dict[str, list[dict[str, object]]] = {
    "codex": [
        {"tool_input": {"command": 7}},
        {"tool_input": {"command": ["git", "status"]}},
    ],
    "claude-code": [
        {"tool_input": {"command": 7}},
        {"tool_input": {"command": ["git", "status"]}},
    ],
    "agy": [
        {"toolCall": {"name": "run_command", "args": {"CommandLine": 7}}},
        {"toolCall": {"name": "run_command", "args": {"CommandLine": ["git", "status"]}}},
    ],
}


@pytest.mark.parametrize("tool", OUTILS)
def test_critere_3_entree_shell_illisible_est_signalee(tool: str) -> None:
    for payload in ILLISIBLES[tool]:
        with pytest.raises(ValueError):
            tools.ADAPTERS[tool].hook_command(payload)


def test_critere_3_outil_sans_commande_shell_reste_none() -> None:
    payload = {"toolCall": {"name": "view_file", "args": {"AbsolutePath": "/x"}}}
    assert tools.ADAPTERS["agy"].hook_command(payload) is None
    for tool in ("codex", "claude-code"):
        assert tools.ADAPTERS[tool].hook_command({"tool_name": "Read", "tool_input": {}}) is None


@pytest.mark.parametrize("tool", ("codex", "claude-code"))
def test_critere_3_commande_shell_lue(tool: str) -> None:
    payload = {"tool_input": {"command": "git status"}}
    assert tools.ADAPTERS[tool].hook_command(payload) == "git status"


def test_critere_3_agy_commande_shell_lue() -> None:
    payload = json.loads((FIXTURES / "agy" / "hook-input.json").read_text(encoding="utf-8"))
    assert tools.ADAPTERS["agy"].hook_command(payload) == "cat a.txt"


# --- Critères 4 et 5 : identifiants propres gardés, ceux des autres retirés ----

PROPRES = {
    "codex": {"CODEX_API_KEY", "OPENAI_API_KEY"},
    "agy": {"GEMINI_API_KEY"},
    "claude-code": {"CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_API_KEY"},
}
TOUS = set().union(*PROPRES.values())


def retires(tool: str, names: Sequence[str]) -> set[str]:
    patterns = tools.ADAPTERS[tool].invocation(spec(tool)).env_drop
    return {n for n in names if any(fnmatchcase(n, p) for p in patterns)}


@pytest.mark.parametrize("tool", OUTILS)
def test_critere_4_identifiants_propres_gardes_et_autres_retires(tool: str) -> None:
    assert retires(tool, sorted(TOUS)) == TOUS - PROPRES[tool]


EXTENSIONS = {
    "codex": ("OPENAI_ORG_API_KEY", "CODEX_ORG_API_KEY"),
    "agy": ("GEMINI_ORG_API_KEY",),
    "claude-code": ("ANTHROPIC_ADMIN_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN_OLD"),
}


@pytest.mark.parametrize("tool", OUTILS)
def test_critere_5_variable_qui_prolonge_la_cle_de_l_outil_retiree(tool: str) -> None:
    assert retires(tool, EXTENSIONS[tool]) == set(EXTENSIONS[tool])


# --- Critère 6 : agy, ok seulement après un événement de fin --------------------


def _delta(text: str) -> str:
    step = {"step_index": 1, "state": "ACTIVE", "step_type": "agent_response", "text_delta": text}
    return json.dumps({"event": "step_update", "step_update": step})


def _result(response: str) -> str:
    result = {"status": "SUCCESS", "response": response, "usage": {"total_tokens": 5}}
    return json.dumps({"event": "result", "result": result})


INIT = json.dumps({"event": "init", "conversation_id": "44d418a2-042f-4c48-b2da-c961d94d56df"})


def test_critere_6_agy_code_0_sans_evenement_de_fin_n_est_pas_ok() -> None:
    events = stream("agy", [INIT, _delta("OK")])
    out = tools.ADAPTERS["agy"].outcome(events, 0, None)
    assert out.status != "ok"
    assert out.report is None


def test_critere_6_agy_sans_aucun_evenement_n_est_pas_ok() -> None:
    assert tools.ADAPTERS["agy"].outcome([], 0, None).status != "ok"


def test_critere_6_agy_rapport_vient_de_response() -> None:
    events = stream("agy", [INIT, _delta("x"), _delta("y"), _result("Z")])
    out = tools.ADAPTERS["agy"].outcome(events, 0, None)
    assert out.status == "ok"
    assert out.report == "Z"


def test_critere_6_agy_rapport_vient_de_la_suite_des_fragments() -> None:
    events = stream("agy", [INIT, _delta("Hel"), _delta("lo"), _result("")])
    out = tools.ADAPTERS["agy"].outcome(events, 0, None)
    assert out.status == "ok"
    assert out.report == "Hello"


# --- Critère 7 : branches non prouvées ------------------------------------------


def _usage_epuise(*ids: str, reset_5h: str | None = None) -> str:
    data = json.loads((FIXTURES / "agy" / "usage.json").read_text(encoding="utf-8"))
    for g in data["command"]["data"]["groups"]:
        for b in g["buckets"]:
            if g["name"] == "Gemini Models" and b["id"] in ids:
                b["remaining_fraction"] = 0
            if b["id"] == "gemini-5h" and reset_5h:
                b["reset_time"] = reset_5h
    return json.dumps(data)


def test_critere_7_agy_deux_creneaux_epuises_l_heure_la_plus_tardive_gagne() -> None:
    adapter = tools.ADAPTERS["agy"]
    both = _usage_epuise("gemini-5h", "gemini-weekly")
    assert adapter.reset_from_probe(both, None) == "2026-12-13T19:47:44Z"
    # La plus tardive gagne aussi quand elle n'est pas la première de la liste.
    later = _usage_epuise("gemini-5h", "gemini-weekly", reset_5h="2026-12-20T00:00:00Z")
    assert adapter.reset_from_probe(later, None) == "2026-12-20T00:00:00Z"


@pytest.mark.parametrize("code", ("usage_limit_exceeded",))
def test_critere_7_codex_code_d_erreur_de_quota_sans_mot_de_quota_dans_le_message(
    code: str,
) -> None:
    line = json.dumps({"type": "error", "message": "boom", "codex_error_info": code})
    events = stream("codex", [line])
    assert [e.kind for e in events] == ["quota"]
    assert tools.ADAPTERS["codex"].outcome(events, 1, None).status == "quota"


def test_critere_7_claude_hook_pre_bash_passe_par_settings() -> None:
    for role in ROLES:
        argv = tools.ADAPTERS["claude-code"].invocation(spec("claude-code", role)).argv
        i = argv.index("--settings")
        entry = json.loads(argv[i + 1])["hooks"]["PreToolUse"][0]
        assert entry["matcher"] == "Bash"
        assert entry["hooks"][0]["type"] == "command"
        assert entry["hooks"][0]["command"] == f"/usr/bin/factory-hook pre-bash factory-{role}"


# --- Critère 8 : rate_limit_exceeded n'est pas un quota -------------------------


def test_critere_8_rate_limit_exceeded_donne_error_pas_quota() -> None:
    line = json.dumps(
        {"type": "error", "message": "slow down", "codex_error_info": "rate_limit_exceeded"}
    )
    events = stream("codex", [line])
    assert [e.kind for e in events] == ["error"]
    assert tools.ADAPTERS["codex"].outcome(events, 1, None).status == "error"
