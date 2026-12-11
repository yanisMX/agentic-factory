"""Adaptateurs purs codex, agy et claude : argv, environnement, flux, quota, hook (ticket 05).

Seam : `factory.tools.ADAPTERS` (invocation, events, outcome, quota_probe,
reset_from_probe, hook_command, hook_reply, valid_conversation_id), sur les
fixtures enregistrées au ticket 00.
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
from factory.tools import PassOutcome, PassSpec, ToolEvent

FIXTURES = Path(__file__).parent / "fixtures" / "tools"
UUID = "01a252d8-8d9f-7260-9ac3-7339fe26334c"
INTERDITS = (
    "--dangerously-bypass-approvals-and-sandbox",
    "danger-full-access",
    "--dangerously-skip-permissions",
    "--dangerously-bypass-hook-trust",
    "--trust",
)
OUTILS = ("codex", "agy", "claude-code")


def spec(
    tool: str,
    role: str = "developer",
    *,
    model: str | None = "m-test.1",
    effort: str | None = "high",
    resume_id: str | None = None,
    session_id: str | None = None,
) -> PassSpec:
    return PassSpec(
        project="/work/projet",
        feature="f",
        ticket="05",
        role=role,
        setting=RoleSetting(tool, model, effort, 60, "usine"),
        read_only=role in READ_ONLY_ROLES,
        prompt='Fais "ceci"\net cela',
        resume_id=resume_id,
        session_id=session_id,
        scratch_dir="/work/scratch",
        last_message_path="/work/tmp/last.md",
        hook_command="/usr/bin/factory-hook pre-bash",
    )


def pair(argv: Sequence[str], option: str) -> str | None:
    """Valeur de l'option, en deux éléments ou en `option=valeur`."""
    for i, item in enumerate(argv):
        if item == option and i + 1 < len(argv):
            return argv[i + 1]
        if item.startswith(option + "="):
            return item.split("=", 1)[1]
    return None


def has_pair(argv: Sequence[str], option: str, value: str) -> bool:
    return any(a == option and b == value for a, b in zip(argv, argv[1:], strict=False))


def lines(*parts: str) -> list[str]:
    return (FIXTURES.joinpath(*parts)).read_text(encoding="utf-8").splitlines()


def run_stream(
    tool: str, source: list[str], returncode: int = 0, last: str | None = None
) -> tuple[list[ToolEvent], PassOutcome]:
    adapter = tools.ADAPTERS[tool]
    events: list[ToolEvent] = []
    for line in source:
        events.extend(adapter.events(line))
    return events, adapter.outcome(events, returncode, last)


# --- Critère 1 : Codex ---------------------------------------------------------


def test_critere_1_codex_ecriture_neuve() -> None:
    inv = tools.ADAPTERS["codex"].invocation(spec("codex"))
    argv = inv.argv
    assert argv[:3] == ("codex", "exec", "--json")
    assert has_pair(argv, "-C", "/work/projet")
    assert "-o" not in argv  # ticket 20 : rapport lu dans le flux, plus de fichier -o
    assert has_pair(argv, "-c", 'approval_policy="never"')
    assert has_pair(argv, "-s", "workspace-write")
    assert argv[-1] == "-"
    assert "resume" not in argv
    assert inv.stdin == spec("codex").prompt


def test_critere_1_codex_lecture_seule_pour_chaque_role_en_lecture_seule() -> None:
    for role in READ_ONLY_ROLES:
        argv = tools.ADAPTERS["codex"].invocation(spec("codex", role)).argv
        assert has_pair(argv, "-s", "read-only"), role
        assert "workspace-write" not in " ".join(argv), role


def test_critere_1_codex_reprise_passe_la_sandbox_par_config() -> None:
    argv = tools.ADAPTERS["codex"].invocation(spec("codex", resume_id=UUID)).argv
    assert argv[:3] == ("codex", "exec", "resume")
    assert UUID in argv
    assert "-s" not in argv
    assert has_pair(argv, "-c", 'sandbox_mode="workspace-write"')
    assert has_pair(argv, "-c", 'approval_policy="never"')
    assert argv[-1] == "-"


def test_critere_1_codex_reprise_en_lecture_seule() -> None:
    argv = tools.ADAPTERS["codex"].invocation(spec("codex", "reviewer", resume_id=UUID)).argv
    assert has_pair(argv, "-c", 'sandbox_mode="read-only"')
    assert "-s" not in argv


def test_critere_1_codex_modele_et_effort() -> None:
    argv = tools.ADAPTERS["codex"].invocation(spec("codex")).argv
    assert "--model=m-test.1" in argv  # forme jointe : jamais lu comme une option (menace C1)
    assert "m-test.1" not in argv
    assert has_pair(argv, "-c", 'model_reasoning_effort="high"')


def test_critere_1_codex_sans_modele_ni_effort_ne_passe_aucune_option() -> None:
    argv = tools.ADAPTERS["codex"].invocation(spec("codex", model=None, effort=None)).argv
    assert not any(a.startswith("--model") or a == "-m" for a in argv)
    assert not any("model_reasoning_effort" in a for a in argv)


def test_critere_1_codex_efforts_confirmes() -> None:
    # Chaque effort admis par `tools.EFFORTS` passe tel quel.
    for effort in tools.EFFORTS["codex"]:
        argv = tools.ADAPTERS["codex"].invocation(spec("codex", effort=effort)).argv
        assert has_pair(argv, "-c", f'model_reasoning_effort="{effort}"')


# --- Critère 2 : agy -----------------------------------------------------------


def test_critere_2_agy_ecriture_neuve_prompt_sur_stdin() -> None:
    inv = tools.ADAPTERS["agy"].invocation(spec("agy"))
    argv = inv.argv
    assert argv[0] == "agy"
    assert has_pair(argv, "--input-format", "stream-json")
    assert has_pair(argv, "--output-format", "stream-json")
    assert has_pair(argv, "-p", "")
    assert "--conversation" not in argv
    assert inv.stdin is not None
    assert inv.stdin.endswith("\n") and inv.stdin.count("\n") == 1  # une seule ligne
    assert json.loads(inv.stdin) == {
        "event": "user",
        "message": {"role": "user", "content": spec("agy").prompt},
    }
    assert spec("agy").prompt not in argv  # jamais visible par ps


def test_critere_2_agy_reprise_par_conversation() -> None:
    argv = tools.ADAPTERS["agy"].invocation(spec("agy", resume_id=UUID)).argv
    assert pair(argv, "--conversation") == UUID


def test_critere_2_agy_jamais_print_timeout() -> None:
    for role in ROLES:
        for resume in (None, UUID):
            argv = tools.ADAPTERS["agy"].invocation(spec("agy", role, resume_id=resume)).argv
            assert not any(a.startswith("--print-timeout") for a in argv), role


def test_critere_2_agy_mode_plan_en_lecture_seule_seulement() -> None:
    lecture = tools.ADAPTERS["agy"].invocation(spec("agy", "reviewer")).argv
    ecriture = tools.ADAPTERS["agy"].invocation(spec("agy", "developer")).argv
    assert pair(lecture, "--mode") == "plan"
    assert pair(ecriture, "--mode") != "plan"
    assert "--sandbox" in lecture and "--sandbox" in ecriture


def test_critere_2_agy_modele_et_effort() -> None:
    argv = tools.ADAPTERS["agy"].invocation(spec("agy")).argv
    assert pair(argv, "--model") == "m-test.1"
    assert pair(argv, "--effort") == "high"
    sans = tools.ADAPTERS["agy"].invocation(spec("agy", model=None, effort=None)).argv
    assert pair(sans, "--model") is None and pair(sans, "--effort") is None


# --- Critère 3 : Claude Code ---------------------------------------------------


def test_critere_3_claude_neuf() -> None:
    inv = tools.ADAPTERS["claude-code"].invocation(spec("claude-code", "reviewer"))
    argv = inv.argv
    assert argv[:2] == ("claude", "-p")
    assert has_pair(argv, "--output-format", "stream-json")
    assert "--verbose" in argv
    assert has_pair(argv, "--agent", "factory-reviewer")
    assert "--resume" not in argv
    assert inv.stdin == spec("claude-code").prompt


def test_critere_3_claude_agent_suit_le_role() -> None:
    for role in ROLES:
        argv = tools.ADAPTERS["claude-code"].invocation(spec("claude-code", role)).argv
        assert pair(argv, "--agent") == f"factory-{role}"


def test_critere_3_claude_reprise() -> None:
    argv = tools.ADAPTERS["claude-code"].invocation(spec("claude-code", resume_id=UUID)).argv
    assert pair(argv, "--resume") == UUID
    assert "--session-id" not in argv


def test_critere_3_claude_identifiant_choisi_d_avance() -> None:
    argv = tools.ADAPTERS["claude-code"].invocation(spec("claude-code", session_id=UUID)).argv
    assert pair(argv, "--session-id") == UUID


# --- Critère 4 : options interdites -------------------------------------------


@pytest.mark.parametrize("tool", OUTILS)
def test_critere_4_argv_sans_option_interdite(tool: str) -> None:
    for role in ROLES:
        for resume in (None, UUID):
            argv = tools.ADAPTERS[tool].invocation(spec(tool, role, resume_id=resume)).argv
            for interdit in INTERDITS:
                assert not any(interdit in a for a in argv), (tool, role, interdit)


@pytest.mark.parametrize("tool", OUTILS)
def test_critere_4_option_forgee_n_est_pas_un_identifiant(tool: str) -> None:
    # Menace C3 : une option glissée dans conversations.json ne devient jamais un identifiant.
    forge = "--dangerously-bypass-approvals-and-sandbox"
    assert not tools.ADAPTERS[tool].valid_conversation_id(forge)


# --- Critère 5 : environnement -------------------------------------------------

ENV_ENTREE = (
    "SSH_AUTH_SOCK",
    "GH_TOKEN",
    "GITHUB_TOKEN",
    "FACTORY_DELEGATE_SOCKET",
    "OPENAI_API_KEY",
    "GEMINI_API_KEY",
    "ANTHROPIC_API_KEY",
    "FOO_API_KEY",
    "MY_TOKEN",
    "X_SECRET_Y",
    "PATH",
    "HOME",
)
CLE_DE_L_OUTIL = {
    "codex": "OPENAI_API_KEY",
    "agy": "GEMINI_API_KEY",
    "claude-code": "ANTHROPIC_API_KEY",
}


@pytest.mark.parametrize("tool", OUTILS)
def test_critere_5_environnement_retire(tool: str) -> None:
    # `env_drop` : motifs au sens de fnmatch ; la clé de l'outil lancé n'est jamais retirée.
    inv = tools.ADAPTERS[tool].invocation(spec(tool))
    dropped = {n for n in ENV_ENTREE if any(fnmatchcase(n, p) for p in inv.env_drop)}
    attendu = set(ENV_ENTREE) - {"PATH", "HOME", CLE_DE_L_OUTIL[tool]}
    assert dropped == attendu


@pytest.mark.parametrize("tool", OUTILS)
def test_critere_5_environnement_pose(tool: str) -> None:
    inv = tools.ADAPTERS[tool].invocation(spec(tool))
    assert inv.env_set["FACTORY_TOOL"] == tool
    assert inv.env_set["FACTORY_MODEL"] == "m-test.1"
    assert inv.env_set["FACTORY_DELEGATE"] == "1"


@pytest.mark.parametrize("tool", OUTILS)
def test_critere_5_modele_absent_pose_une_variable_vide(tool: str) -> None:
    inv = tools.ADAPTERS[tool].invocation(spec(tool, model=None))
    assert inv.env_set["FACTORY_MODEL"] == ""


# --- Critère 6 : issue sur les fixtures de succès et de reprise ---------------


def test_critere_6_codex_succes() -> None:
    events, out = run_stream("codex", lines("codex", "success.jsonl"), 0, "OK")
    assert out == PassOutcome(
        status="ok",
        report="OK",
        conversation_id="01a252d8-8d9f-7260-9ac3-7339fe26334c",
        tokens=23097,
        reset_at=None,
        detail=out.detail,
    )
    assert "\n" not in out.detail
    assert {"conversation", "text", "usage"} <= {e.kind for e in events}


def test_critere_6_codex_reprise() -> None:
    _, out = run_stream("codex", lines("codex", "resume.jsonl"), 0, "OK")
    assert out.status == "ok"
    assert out.conversation_id == "01a252d8-8d9f-7260-9ac3-7339fe26334c"
    assert out.tokens == 46285


def test_critere_6_agy_succes() -> None:
    _, out = run_stream("agy", lines("agy", "success.jsonl"), 0, None)
    assert out.status == "ok"
    assert out.report is not None and out.report.strip() == "OK"
    assert out.conversation_id == "44d418a2-042f-4c48-b2da-c961d94d56df"
    assert out.tokens == 14527


def test_critere_6_agy_reprise() -> None:
    _, out = run_stream("agy", lines("agy", "resume.jsonl"), 0, None)
    assert out.status == "ok"
    assert out.conversation_id == "44d418a2-042f-4c48-b2da-c961d94d56df"
    assert out.tokens == 16846


def test_critere_6_codex_usage_absent_donne_inconnu() -> None:
    sans_usage = [line for line in lines("codex", "success.jsonl") if "turn.completed" not in line]
    _, out = run_stream("codex", sans_usage, 0, "OK")
    assert out.status == "ok"
    assert out.tokens is None


def test_critere_6_agy_usage_absent_donne_inconnu() -> None:
    sans_usage = []
    for line in lines("agy", "success.jsonl"):
        data = json.loads(line)
        data.get("result", {}).pop("usage", None)
        data.get("step_update", {}).pop("usage", None)
        sans_usage.append(json.dumps(data))
    _, out = run_stream("agy", sans_usage, 0, None)
    assert out.status == "ok"
    assert out.tokens is None


CLAUDE_SUCCES = [
    json.dumps({"type": "system", "subtype": "init", "session_id": UUID}),
    json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "OK"}]}}),
    json.dumps(
        {
            "type": "result",
            "subtype": "success",
            "is_error": False,
            "result": "OK",
            "session_id": UUID,
            "usage": {"input_tokens": 10, "output_tokens": 5},
        }
    ),
]


def test_critere_6_claude_succes() -> None:
    _, out = run_stream("claude-code", CLAUDE_SUCCES, 0, None)
    assert out.status == "ok"
    assert out.report == "OK"
    assert out.conversation_id == UUID
    assert out.tokens == 15


def test_critere_6_claude_usage_absent_donne_inconnu() -> None:
    sans = [
        json.dumps({k: v for k, v in json.loads(x).items() if k != "usage"}) for x in CLAUDE_SUCCES
    ]
    _, out = run_stream("claude-code", sans, 0, None)
    assert out.status == "ok"
    assert out.tokens is None


@pytest.mark.parametrize("tool", OUTILS)
def test_critere_6_flux_illisible_ne_leve_pas(tool: str) -> None:
    adapter = tools.ADAPTERS[tool]
    for line in ("", "pas du json", "[1, 2]", '{"event": 3}', "\x1b[31m"):
        assert isinstance(adapter.events(line), list)


@pytest.mark.parametrize("tool", OUTILS)
def test_critere_6_echec_sans_flux_donne_erreur(tool: str) -> None:
    out = tools.ADAPTERS[tool].outcome([], 1, None)
    assert out.status == "error"
    assert out.report is None
    assert out.tokens is None
    assert "\n" not in out.detail


# --- Critère 7 : quota ---------------------------------------------------------


def test_critere_7_codex_quota() -> None:
    events, out = run_stream("codex", lines("codex", "quota.jsonl"), 1, None)
    assert out.status == "quota"
    assert out.report is None
    assert "quota" in {e.kind for e in events}


def test_critere_7_agy_quota() -> None:
    events, out = run_stream("agy", lines("agy", "quota.jsonl"), 1, None)
    assert out.status == "quota"
    assert out.report is None
    assert "quota" in {e.kind for e in events}


def test_critere_7_agy_quota_meme_avec_code_zero() -> None:
    # agy peut rendre un code 0 : le statut du flux décide, pas le code.
    _, out = run_stream("agy", lines("agy", "quota.jsonl"), 0, None)
    assert out.status == "quota"


def test_critere_7_une_erreur_ordinaire_n_est_pas_un_quota() -> None:
    source = [
        json.dumps(
            {
                "event": "result",
                "result": {
                    "status": "ERROR",
                    "error": "model not found",
                    "finished_reason": "error",
                },
            }
        )
    ]
    _, out = run_stream("agy", source, 1, None)
    assert out.status == "error"


def test_critere_7_agy_sonde_de_quota() -> None:
    assert tools.ADAPTERS["agy"].quota_probe() == ("agy", "usage", "--json")
    assert tools.ADAPTERS["codex"].quota_probe() is None
    assert tools.ADAPTERS["claude-code"].quota_probe() is None


def _usage_epuise(group: str, bucket_id: str) -> str:
    data = json.loads((FIXTURES / "agy" / "usage.json").read_text(encoding="utf-8"))
    for g in data["command"]["data"]["groups"]:
        for b in g["buckets"]:
            if g["name"] == group and b["id"] == bucket_id:
                b["remaining_fraction"] = 0
    return json.dumps(data)


def test_critere_7_agy_heure_de_remise_a_zero_lue_dans_usage() -> None:
    adapter = tools.ADAPTERS["agy"]
    stdout = _usage_epuise("Gemini Models", "gemini-5h")
    assert adapter.reset_from_probe(stdout, None) == "2026-12-08T04:32:12Z"
    stdout = _usage_epuise("Gemini Models", "gemini-weekly")
    assert adapter.reset_from_probe(stdout, None) == "2026-12-13T19:47:44Z"


def test_critere_7_agy_aucun_quota_epuise_donne_none() -> None:
    brut = (FIXTURES / "agy" / "usage.json").read_text(encoding="utf-8")
    assert tools.ADAPTERS["agy"].reset_from_probe(brut, None) is None


def test_critere_7_agy_sonde_illisible_donne_none() -> None:
    adapter = tools.ADAPTERS["agy"]
    for stdout in ("", "pas du json", "[]", '{"command": 3}'):
        assert adapter.reset_from_probe(stdout, None) is None


# --- Critère 8 : forme de l'identifiant de conversation -----------------------

INVALIDES = (
    "",
    "--dangerously-bypass-approvals-and-sandbox",
    "-abc",
    "abc",
    UUID + "\n--trust",
    UUID + " --trust",
    "../" + UUID,
    UUID[:-1],
    UUID.replace("-", ""),
)


@pytest.mark.parametrize("tool", OUTILS)
def test_critere_8_uuid_accepte(tool: str) -> None:
    adapter = tools.ADAPTERS[tool]
    assert adapter.valid_conversation_id(UUID)
    assert adapter.valid_conversation_id("44d418a2-042f-4c48-b2da-c961d94d56df")


@pytest.mark.parametrize("tool", OUTILS)
@pytest.mark.parametrize("valeur", INVALIDES)
def test_critere_8_forme_inattendue_rejetee(tool: str, valeur: str) -> None:
    assert not tools.ADAPTERS[tool].valid_conversation_id(valeur)


def test_critere_8_agy_accepte_l_identifiant_des_fixtures() -> None:
    for name in ("success.jsonl", "resume.jsonl", "stdin-ndjson.jsonl", "quota.jsonl"):
        _, out = run_stream("agy", lines("agy", name), 0, None)
        assert out.conversation_id is not None
        assert tools.ADAPTERS["agy"].valid_conversation_id(out.conversation_id), name


# --- Critère 9 : hooks ---------------------------------------------------------


def test_critere_9_agy_lit_la_commande_dans_l_entree_enregistree() -> None:
    payload = json.loads((FIXTURES / "agy" / "hook-input.json").read_text(encoding="utf-8"))
    assert tools.ADAPTERS["agy"].hook_command(payload) == "cat a.txt"


def test_critere_9_agy_ignore_un_outil_sans_commande() -> None:
    payload = {"toolCall": {"name": "view_file", "args": {"AbsolutePath": "/x"}}}
    assert tools.ADAPTERS["agy"].hook_command(payload) is None


@pytest.mark.parametrize("tool", ("claude-code", "codex"))
def test_critere_9_commande_lue_dans_tool_input(tool: str) -> None:
    payload = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Bash",
        "tool_input": {"command": "git status"},
    }
    assert tools.ADAPTERS[tool].hook_command(payload) == "git status"


@pytest.mark.parametrize("tool", OUTILS)
def test_critere_9_entree_sans_commande_donne_none(tool: str) -> None:
    adapter = tools.ADAPTERS[tool]
    cas: list[dict[str, object]] = [
        {},
        {"toolCall": 3},
        {"tool_input": []},
    ]
    for payload in cas:
        assert adapter.hook_command(payload) is None


def test_critere_9_agy_refus_code_0_et_decision_deny() -> None:
    reply = tools.ADAPTERS["agy"].hook_reply(["commit interdit", "autre raison"])
    assert reply.code == 0
    out = json.loads(reply.stdout)
    assert out["decision"] == "deny"
    assert "commit interdit" in out["reason"]


def test_critere_9_agy_refus_sans_raison_reste_un_refus() -> None:
    # Entrée illisible : la raison est vide ou générique, le refus demeure (menace C18).
    reply = tools.ADAPTERS["agy"].hook_reply([])
    assert reply.code == 0
    assert json.loads(reply.stdout)["decision"] == "deny"


@pytest.mark.parametrize("tool", ("claude-code", "codex"))
def test_critere_9_refus_code_2_et_raisons_sur_stderr(tool: str) -> None:
    reply = tools.ADAPTERS[tool].hook_reply(["push interdit"])
    assert reply.code == 2
    assert "push interdit" in reply.stderr


@pytest.mark.parametrize("tool", ("claude-code", "codex"))
def test_critere_9_refus_sans_raison_reste_un_refus(tool: str) -> None:
    assert tools.ADAPTERS[tool].hook_reply([]).code == 2


# --- Ticket 20 : Codex sans fichier -o ------------------------------------------------


def test_critere_1_ticket_20_codex_argv_sans_o_en_premier_passage_et_en_reprise() -> None:
    adapter = tools.ADAPTERS["codex"]
    assert "-o" not in adapter.invocation(spec("codex")).argv
    assert "-o" not in adapter.invocation(spec("codex", resume_id=UUID)).argv


def test_critere_2_ticket_20_codex_rapport_est_le_dernier_agent_message_du_flux() -> None:
    def message(text: str) -> str:
        item = {"id": "i", "type": "agent_message", "text": text}
        return json.dumps({"type": "item.completed", "item": item})

    source = [message("PREMIER"), message("DERNIER")]
    _, out = run_stream("codex", source, 0, None)
    assert out.status == "ok"
    assert out.report == "DERNIER"


def test_critere_2_ticket_20_codex_sans_agent_message_le_rapport_est_vide() -> None:
    source = [line for line in lines("codex", "success.jsonl") if '"agent_message"' not in line]
    _, out = run_stream("codex", source, 0, None)
    assert not out.report


def test_critere_6_ticket_20_sonde_agy_ignore_un_reset_time_qui_n_est_pas_une_date() -> None:
    adapter = tools.ADAPTERS["agy"]

    def usage(*resets: str) -> str:
        buckets = [{"remaining_fraction": 0, "reset_time": r} for r in resets]
        data = {"command": {"data": {"groups": [{"buckets": buckets}]}}}
        return json.dumps(data)

    assert adapter.reset_from_probe(usage("zzz\x1b[31m"), None) is None
    assert adapter.reset_from_probe(usage("pas une date"), None) is None
    assert adapter.reset_from_probe(usage("2026-12-08T04:32:12Z", "zzz"), None) == (
        "2026-12-08T04:32:12Z"
    )
