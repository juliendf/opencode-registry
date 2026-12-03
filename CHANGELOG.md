# Changelog

## v1.1.0 — OpenCode V2 agent frontmatter + local-edit protection

### Changed — agents migrated to V2-only frontmatter

All 15 agent files under `opencode/agents/` (5 primary, 10 subagents) now use
V2 `permissions` rules instead of V1 `permission` maps and `tools` blocks:

- `permission: {bash: {pattern: effect}}` → `permissions: [{action, resource, effect}]`
- Action mapping: `bash` → `shell`, `write`/`patch` → `edit`, `task` → `subagent`
- `tools: {x: true}` dropped (allow is the V2 default); `tools: {x: false}`
  converted to `{action, resource: "*", effect: deny}`
- `todoread`/`todowrite` dropped: no such V2 tool (`todowrite` is gated behind
  the experimental `todo` feature, off by default)
- Deny rules stay at the end of each `permissions` array, in V1 object order —
  agent rules are appended after global rules and the last match wins

Behavior preserved: `ask-me-anything`, `plan` and `review` still deny `edit`
(`plan` also denies `shell`); `build` and `debug` keep their shell allow/ask
lists. `model_tier` values and the model injection logic are untouched.

**Temperature removed from all agents.** V2 preserves `request.body` but does
not send it with model requests (per the V2 agents docs), so `temperature:`
in frontmatter was a no-op pretending to work. Per-agent tuning would require
`providers.<id>.models.<m>.variants[].body.temperature` model variants, which
reference user-specific provider IDs that this registry does not ship.
Configure variants in `~/.config/opencode/opencode.json` if needed.

**`opencode/agents/_shared/` kept as agent files** with minimal V2 frontmatter
(`description`, `mode`, `hidden: true`) instead of being stripped to plain
fragments: OpenCode discovers every `.md` under `agents/` recursively, and a
frontmatter-less file would register as a visible `primary` agent. `name` and
`type` were dropped (V1 metadata); `hidden: true` keeps them out of agent
listings while their bodies remain readable as shared prompt fragments via
`_shared/<file>.md` references.

### Added — install no longer clobbers local edits

`install`, `update` and `uninstall` now protect files modified since install:

- The installer records a per-file fingerprint (`fileFingerprints` in
  `opencode-registry-installed.json`) at install time.
- `install`/`update` skip locally modified files with a warning; pass
  `--force` to overwrite them (a `<file>.<timestamp>.bak` backup is created
  first). Files matching the recorded fingerprint are overwritten silently.
- `uninstall` refuses to delete locally modified files; `--force` deletes
  with a backup first.
- Databases from earlier versions have no per-file fingerprints; the installer
  falls back to comparing targets against freshly rendered source content and
  treats any unknown file as modified (fail safe). One `--force` run after
  upgrading re-establishes fingerprints.

### Upgrade from v1.0.0

Existing installs still contain V1 frontmatter and have no per-file
fingerprints, so the first recopy is treated as "locally modified" and skipped
without `--force`:

```bash
# 1. Pull the merged registry
cd <registry checkout> && git pull

# 2. Reinstall the CLI (installer code changed) — uv tool or pip, as you installed it
uv tool install --force ./installer
# or: pip install -e ./installer

# 3. First recopy: --force backs up every replaced file to <file>.<timestamp>.bak
opencode-config install --group advanced --force

# 4. Verify, then remove the backups once satisfied
opencode-config status
grep -rl "temperature:" ~/.config/opencode/agents/   # expect no output
find ~/.config/opencode -name "*.bak" -delete        # optional
```

Subsequent `update` runs need no `--force` unless you edited an installed file
yourself. Backups use the `.bak` extension, so OpenCode (which only loads
`.md`) never picks them up.

## v1.0.0 — Major Reorganization

### Breaking Changes

**Agent restructuring:**
- `plan-design` + `plan-architecture` → merged into `plan`
- `build-code` → renamed to `build`
- `build-infrastructure` → replaced by `infrastructure-engineer` subagent

**Subagent consolidation:**
- 43 subagents → 10 subagents (flat structure, no category folders)
- 30+ former subagents converted to skills (language expertise, infrastructure patterns)
- Domain expertise now loaded via `skill()` instead of `task()`

**Removed fields:**
- `version:` removed from all agent/subagent frontmatter (caused API errors on some providers)

**Model tiers now optional:**
- Install no longer aborts when tiers are not configured
- Unconfigured tiers: `model_tier` line removed on install, components inherit caller model

### Added
- 40+ skills covering languages, architecture patterns, infrastructure, quality, and workflows
- New delegation model: `skill()` for knowledge, `task()` for autonomous execution
- `_shared/delegation-rules.md` rewritten for new architecture

### Changed
- Subagent path flattened: `subagents/01-core/` → `subagents/`
- `_shared/` files simplified (delegation-rules slimmed from 333 to 60 lines)
- Updated all documentation (README, AGENT-GUIDE, GETTING-STARTED, QUICKREF, FAQ)

### Token Optimization
- **5,103 lines → 2,961 lines (-42%)** across 33 agent/subagent/skill files
- Removed redundant persona lines, service catalogs, ASCII diagrams, tutorial-style examples
- Condensed code examples from 50-line tutorials to 10-line pattern gists
- Preserved all functional elements: permissions, tools, workflows, delegation rules, safety protocols

### Migration Required
See [MIGRATION.md](docs/MIGRATION.md) for upgrade steps.
