# Migrating to the Restructured Registry and OpenCode V2

OpenCode V2 continues to support supported V1 configuration and file-based definitions. This registry's current prompts target V2 tools and its catalog separates knowledge skills from independent execution subagents.

## Before switching registry catalogs

Preview uninstall from the registry catalog that installed the current files:

```bash
opencode-config uninstall --all --dry-run
```

Review every listed path. Then run `opencode-config uninstall --all` from that same registry if the preview contains only registry-managed files you intend to replace. The installer removes files represented by its registry source; it does not require deleting the entire OpenCode `agents/`, `skills/`, or `commands/` directories. Preserve custom components, configuration, credentials, and unrelated files.

Do not use blanket `rm -rf` commands against OpenCode directories. If the old registry source is no longer available, inspect and back up exact paths before manual cleanup.

## Install the restructured catalog

```bash
cd installer
python -m pip install -e .
cd ..

# Tier-based install remains the default
opencode-config install --group advanced

# Or explicitly make all installed agents and commands inherit the active session model
opencode-config install --group advanced --inherit-model
```

The `--inherit-model` flag is per invocation. It removes top-level `model`, `model_tier`, and `variant` from installed agent and command frontmatter, even when tier models are configured. It leaves source metadata, prompt bodies, and skill entrypoints unchanged. Update runs only when it detects missing components, changed source fingerprints, or version changes; when triggered, it recopies the full registry package, and the flag applies to all copied agent/command files. The choice is not saved as a persistent setting.

Without `--inherit-model`, configured model tiers are resolved as before. Unconfigured tiers remain optional and allow the component to inherit its caller's model.

## Local edits are protected

The installer records a fingerprint of every file it writes in `opencode-registry-installed.json` (`fileFingerprints`). On `install`, `update`, and `uninstall`:

- Files matching their recorded fingerprint are replaced or removed as before.
- Files modified since install are skipped with a warning. Pass `--force` to proceed; a `<file>.<timestamp>.bak` backup is created next to the file first.
- `uninstall` refuses to delete a locally modified file without `--force`.

Agent frontmatter in this registry is V2-only: `permissions` rules (`action`, `resource`, `effect`), `description`, `mode`, `model_tier`, and `hidden` for shared files. V1 `temperature`, `tools`, and `permission` keys were removed — a file containing any V2 field is read entirely as V2 and every V1 field in it is dropped, so partial migration silently breaks agents. `python3 test_structure.py` guards against their reintroduction.

## Upgrading an existing install (v1.0.0 → v1.1.0)

Installs made before v1.1.0 have no per-file fingerprints and still contain V1 frontmatter, so the first recopy is treated as "locally modified" and skipped unless you pass `--force`:

```bash
cd <registry checkout> && git pull

# Reinstall the CLI — the installer code changed
uv tool install --force ./installer
# or: pip install -e ./installer

# First recopy. --force backs up every replaced file to <file>.<timestamp>.bak
opencode-config install --group advanced --force

# Verify, then drop the backups once satisfied
opencode-config status
grep -rl "temperature:" ~/.config/opencode/agents/   # expect no output
find ~/.config/opencode -name "*.bak" -delete        # optional
```

After this run, fingerprints are recorded and later `update` calls only skip files you actually edited. OpenCode reloads agents live; use `/reload` if the TUI does not pick up the changes.

## What changed in the registry

| Area | Current layout/use |
|---|---|
| Primary agents | Five: `ask-me-anything`, `plan`, `build`, `debug`, `review` |
| Execution subagents | Ten flat files under `opencode/agents/subagents/` |
| V2 subagent IDs | Include path prefix, such as `subagents/infrastructure-engineer` |
| Skills | 40+ knowledge workflows under `opencode/skills/<id>/SKILL.md` |
| Commands | Three custom commands under `opencode/commands/` |

Domain expertise such as Python, Kubernetes, or AWS patterns belongs in skills and loads through V2 `skill` with an exact skill ID. Use V2 `subagent` with an exact path-derived ID only when independent execution or context is useful. Review agent supports both primary and subagent modes.

## Verify

```bash
opencode --version
opencode-config status
```

In a project, ask `build` for a read-only recommendation that loads a skill and invokes one retained execution subagent. V2 JSON output should show separate `skill` and `subagent` tool events.

## OpenCode V2 references

- [Migration from V1](https://opencode.ai/v2/docs/migrate-v1)
- [Agents](https://opencode.ai/v2/docs/agents)
- [Skills](https://opencode.ai/v2/docs/skills)
- [Permissions](https://opencode.ai/v2/docs/permissions)
