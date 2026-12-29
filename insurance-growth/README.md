# 飓风AI保险获客·内容创作（insurance-growth）

Version 1.0.0 · MIT License

This is a standalone Codex/Agent Skills package. It contains its own `SKILL.md`,
references, contracts, compliance rules, deterministic scripts, shared Python
helpers, and fictional examples.

## Install

Copy this directory into your project's `.agents/skills/` directory:

```bash
mkdir -p .agents/skills
cp -R insurance-growth .agents/skills/
```

Or unzip the release archive into `.agents/skills/`.

## Use

Open the skill through your Agent Skills-compatible client and ask for a task
that matches `SKILL.md`. The skill is not a fourth "router"; all cross-skill
handoffs use `references/contracts/handoff.schema.json`.

## Verify

```bash
python3 scripts/content_quality.py examples/family-cover-content.json --format text
```

Tests live in the source repository, not in the runtime package.

## Limits

Markdown and JSON are supported. HTML is optional; PDF/PPTX export is not
claimed. All calculations are scenario models, not insurer quotes, statutory
determinations, or guarantees. Examples are fictional.
