#!/usr/bin/env python3
"""Validate skills (.claude/skills/*/SKILL.md) and agents (.claude/agents/*.md).

Run from the repo root:  python3 .claude/skills/authoring-skills/scripts/validate.py
Exit code 0 = clean, 1 = errors. Warnings never fail the run. Standard library only.
"""
import re
import sys
from pathlib import Path

ROOT = Path.cwd()
SKILLS = ROOT / ".claude" / "skills"
AGENTS = ROOT / ".claude" / "agents"

NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
MAX_NAME, MAX_DESC, MAX_SKILL_LINES = 64, 1024, 500
KNOWN_MODELS = {"haiku", "sonnet", "opus", "inherit"}
FIRST_PERSON = re.compile(r"^\s*(I|I'm|I'll|You|You can)\b")

errors, warnings = [], []


def parse_frontmatter(path):
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        errors.append(f"{path}: missing frontmatter (file must start with '---')")
        return None, text
    end = text.find("\n---", 4)
    if end == -1:
        errors.append(f"{path}: frontmatter is not closed with '---'")
        return None, text
    # Minimal YAML subset: top-level `key: value`, block scalars (`>`, `>-`, `|`, `|-`)
    # joined into one string, and `- item` lists joined with ", ". Deeper nested
    # mappings (e.g. `hooks:`) are kept raw and never validated.
    fields, last_key, block = {}, None, None
    for line in text[4:end].splitlines():
        indented = line[:1] in (" ", "\t")
        if not line.strip() or (not indented and line.startswith("#")):
            continue
        if indented and last_key:
            stripped = line.strip()
            if block is None and stripped.startswith("- ") and ":" not in stripped:
                item = stripped[2:].strip()
                fields[last_key] = f"{fields[last_key]}, {item}" if fields[last_key] else item
            else:
                fields[last_key] = f"{fields[last_key]} {stripped}".strip()
            continue
        if ":" not in line or indented:
            errors.append(f"{path}: unparseable frontmatter line: {line!r}")
            continue
        key, value = line.split(":", 1)
        last_key, value = key.strip(), value.strip()
        block = value if value in (">", ">-", "|", "|-") else None
        fields[last_key] = "" if block else value.strip('"').strip("'")
    return fields, text[end + 4 :]


def check_common(path, fields, expected_name):
    name = fields.get("name", "")
    desc = fields.get("description", "")
    if not name:
        errors.append(f"{path}: 'name' is required")
    else:
        if not NAME_RE.match(name) or len(name) > MAX_NAME:
            errors.append(f"{path}: name {name!r} must be lowercase-hyphen, at most {MAX_NAME} chars")
        if "anthropic" in name or "claude" in name:
            errors.append(f"{path}: name {name!r} must not contain 'anthropic' or 'claude'")
        if name != expected_name:
            errors.append(f"{path}: name {name!r} must equal {expected_name!r}")
    if not desc:
        errors.append(f"{path}: 'description' is required")
    else:
        if len(desc) > MAX_DESC:
            errors.append(f"{path}: description is {len(desc)} chars (max {MAX_DESC})")
        if re.search(r"<[a-zA-Z/][^>]*>", desc) and "<slug>" not in desc:
            errors.append(f"{path}: description must not contain XML tags")
        if FIRST_PERSON.match(desc):
            warnings.append(f"{path}: description should be third person")
    return name, desc


def check_links(path, body):
    for target in re.findall(r"\]\(([^)#\s]+)\)", body):
        if "://" in target:
            continue
        if not (path.parent / target).exists():
            errors.append(f"{path}: broken link -> {target}")


def check_skills():
    if not SKILLS.is_dir():
        return
    for skill_md in sorted(SKILLS.glob("*/SKILL.md")):
        fields, body = parse_frontmatter(skill_md)
        if fields is None:
            continue
        _, desc = check_common(skill_md, fields, skill_md.parent.name)
        user_invoked = fields.get("disable-model-invocation", "").lower() == "true"
        if not user_invoked and desc and not re.search(r"\buse\b.*\bwhen", desc, re.I):
            warnings.append(f"{skill_md}: model-invoked description should say when to use it ('Use when ...')")
        lines = body.count("\n")
        if lines > MAX_SKILL_LINES:
            errors.append(f"{skill_md}: body is {lines} lines (max {MAX_SKILL_LINES}); disclose reference into sibling files")
        check_links(skill_md, body)
        for ref in skill_md.parent.glob("*.md"):
            if ref.name != "SKILL.md" and ref.read_text(encoding="utf-8").count("\n") > 100:
                if "## contents" not in ref.read_text(encoding="utf-8").lower():
                    warnings.append(f"{ref}: over 100 lines, add a '## Contents' section")


def check_agents():
    if not AGENTS.is_dir():
        return
    skill_names = {p.parent.name for p in SKILLS.glob("*/SKILL.md")} if SKILLS.is_dir() else set()
    for agent_md in sorted(AGENTS.glob("*.md")):
        fields, body = parse_frontmatter(agent_md)
        if fields is None:
            continue
        check_common(agent_md, fields, agent_md.stem)
        model = fields.get("model")
        if model and model not in KNOWN_MODELS and not model.startswith("claude-"):
            errors.append(f"{agent_md}: unknown model {model!r}")
        if "tools" not in fields:
            warnings.append(f"{agent_md}: no 'tools' allowlist, agent inherits every tool")
        for skill in filter(None, (s.strip() for s in fields.get("skills", "").split(","))):
            if skill not in skill_names:
                errors.append(f"{agent_md}: preloads unknown skill {skill!r}")
        if len(body.strip()) < 200:
            warnings.append(f"{agent_md}: system prompt looks too thin")


check_skills()
check_agents()
for w in warnings:
    print(f"WARN  {w}")
for e in errors:
    print(f"ERROR {e}")
print(f"\n{len(errors)} error(s), {len(warnings)} warning(s)")
sys.exit(1 if errors else 0)
