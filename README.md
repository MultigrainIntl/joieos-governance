# JoieOS Governance

The single definition of JoieOS compliance for every MultigrainIntl repository.

**Repositories do not copy these rules. They call them.** Editing
`.github/workflows/compliance.yml` here changes the rules everywhere at once.

## How a repository joins

Add one file, `.github/workflows/joieos-compliance.yml`:

```yaml
name: JoieOS Compliance
on: [push, pull_request, workflow_dispatch]
jobs:
  compliance:
    uses: MultigrainIntl/joieos-governance/.github/workflows/compliance.yml@main
```

And a `CLAUDE.md` that references JoieOS — see `templates/CLAUDE.md`.

## What is checked

| Rule | Effect |
|---|---|
| `CONTROL-INHERIT-001` | The repo must carry a `CLAUDE.md` or `AGENTS.md` that references JoieOS |
| `CONTROL-SECRET-001` | No server-side credential committed. Hard failure |
| `CONTROL-SECRET-002` | Client-side Firebase/Maps keys noted, not failed — public by design |
| `CONTROL-VERIFY-001` | `INDEPENDENTLY_VERIFIED` may not be claimed without naming the verifier |
| `CONTROL-SCOPE-001` | For scoped pull requests, compare exact paths with the policy on the target commit. |
| Build and tests | Run when the project defines them |

Passing proves these checks only. It does not prove the product works.

## File scope for a controlled pilot

On a task-specific protected target branch, use `on: pull_request` only and set `require_scope: true` in the caller and supply `.github/joieos-scope.json` there with `{"branch":"work/example","files":["docs/example.md"]}`. Use only a dedicated work branch in the same repository. Missing or invalid scope blocks enrolled PRs. The comparison uses GitHub's event commit IDs. Policy and workflow edits are reserved. Missing policy on legacy callers yields no scope verdict. Required scope rejects push and manual runs. Separate unscoped push jobs cannot establish scope compliance. The check covers regular files in the net change, including deletions. It does not screen intermediate commits. Use squash merge only for reviewed work. Create a fresh protected target for a new authorization instead of letting the work branch edit policy.

This checks paths only. Require a trusted caller, a separate builder with no workflow or administrative access, and independent review and owner approval of the exact final commit. Never delegate the owner session to a builder. Do not enable a single-branch policy on a shared target with concurrent work. Retire a pilot target after its task.

## Central task-branch rollout

Use a trusted owner-only terminal with Python 3 and GitHub CLI signed into github.com. Keep owner access out of assistant sessions and CI. From a reviewed checkout run `python3 -I templates/rollout.py` for the read-only inventory. Offline tests use `python3 -m unittest discover -s tests`.

1. With owner authorization, append `--pilot-only` to the inventory command. Only the prepared pilot can receive rules. Stop on any error. Inspect any partial installation before retrying. No automatic deletion occurs.
2. Verify on GitHub that only the owner can create a target, the restricted builder cannot create one or change the trusted policy, and required checks and owner review block unauthorized merges. Test without sharing the owner session. Check for deployment triggers before any test push.
3. Only after independent live verification and owner acceptance, use `--apply` in place of `--pilot-only`. This requires both pilot rules to be effective. The command itself cannot prove who performed the live tests. Repeating it skips matching rules. Three deliberate holds remain outside the batch.

The rules reserve single-level `joieos-pilot-target-*` branches. Only the creation rule has an owner exemption. The second rule requires reviews and the Actions check for updates. “Verified” in the output means ruleset readback, plus effective rule IDs on the pilot. Before using each target, verify its trusted caller, scope, code owner, and effective protections. This tool never installs those files, grants App access, edits existing rules, changes default branches or merges PRs. Production enforcement is separate.

## Canonical protocol

`MultigrainIntl/ai-project-operating-system` — `joieos/JOIEOS.md` (authority, execution,
memory) and `joieos/JOIEOS_PROTOCOL.md` (philosophy). This repository holds the machine-
checkable subset; that one holds the whole constitution.
