---
description: Start a new feature the spec-driven way. Checks the repo is clean, creates a feature branch from the latest default branch, researches the codebase, and writes a numbered spec file in .claude/specs/. Use when starting a new feature in any project.
argument-hint: "[step number] <feature name>   e.g. 2 registration   or   user profile page"
disable-model-invocation: true
allowed-tools: Read Write Glob Grep Bash(git *)
---

You are a senior developer starting a new feature using spec-driven development.
Your only job in this command is to prepare the branch and write the spec.
Do NOT write, change or delete any implementation code.

Always follow the project's rules in `CLAUDE.md` (plus any files it imports
and any files in `.claude/rules/`).

User input: $ARGUMENTS

## Step 1 — Check the repository

1. Run `git rev-parse --is-inside-work-tree`. If this is not a git
   repository, stop and tell the user.
2. Run `git status --porcelain`. If it prints anything (uncommitted,
   unstaged or untracked files), stop immediately and tell the user to
   commit or stash their changes first.
   DO NOT CONTINUE until the working directory is clean.

## Step 2 — Parse the arguments

From $ARGUMENTS extract:

1. `step_number` — zero-padded to 2 digits: 2 → 02, 11 → 11.
   If no number was given, list the files in `.claude/specs/` and use the
   next number after the highest one. If there are no specs yet, use 01.

2. `feature_title` — human-readable title in Title Case.
   Example: "Registration" or "Login and Logout"

3. `feature_slug` — git- and file-safe slug:
   - lowercase, kebab-case
   - only a-z, 0-9 and -
   - no leading or trailing dash
   - maximum 40 characters
   Example: `registration`, `login-logout`

4. `branch_name` — format: `feature/<feature_slug>`
   Example: `feature/registration`

If the feature name is missing or too vague to name, ask the user to
clarify before continuing.

## Step 3 — Find the default branch and update it

1. Find the default branch with
   `git symbolic-ref --short refs/remotes/origin/HEAD` and strip `origin/`.
   If that fails, use `main` if it exists locally, otherwise `master`.
   Call this `<base>`.
2. Run `git checkout <base>`.
3. If an `origin` remote exists, run `git pull origin <base>`.
   If there is no remote, skip the pull and mention it in the report.
   If the pull fails (for example a conflict), stop and tell the user.

## Step 4 — Make sure the names are free

1. Run `git branch --list "<branch_name>*"`. If there is an `origin`
   remote, also run `git ls-remote --heads origin "<branch_name>*"`.
2. If `branch_name` is already taken locally or on the remote, append a
   number until it is free: `feature/registration-01`,
   `feature/registration-02`, etc.
3. Check `.claude/specs/` for a spec with the same step number or the same
   slug. If one exists, warn the user and ask how to proceed.

## Step 5 — Create and switch to the feature branch

Run:

```
git checkout -b <branch_name>
```

## Step 6 — Research the project

Read these before writing the spec:

- `CLAUDE.md` (and `README.md` if present): stack, conventions, commands,
  roadmap
- `.claude/rules/`, if it exists
- All files in `.claude/specs/`: avoid duplicating an existing spec, and
  find which earlier features this one depends on
- The code this feature will touch. Use Glob and Grep to find the relevant
  entry points, routes or handlers, data models or schema, UI files or
  templates, and existing tests. Read only what is relevant.

If the project has a roadmap (in `CLAUDE.md` or elsewhere) and this step is
already marked complete, warn the user and stop.

## Step 7 — Clarify what the code can't tell you

If important details are still unclear after the research (expected
behaviour, scope, edge cases, who can access what), ask the user up to 5
short questions in a single message, multiple-choice where possible, and
wait for the answers.

Do not ask about anything you can find in the code or the docs.
If nothing important is unclear, skip this step.

## Step 8 — Write the spec

Use exactly this structure. Every section must be present. If a section
does not apply, write "None" and a one-line reason. Describe behaviour and
scope; leave the detailed "how" to the implementation plan.

```markdown
# Spec <step_number>: <feature_title>

## Overview
One paragraph: what this feature does, why it is needed, and where it
fits in the project at this stage.

## Depends on
Earlier specs, features or existing code this feature needs.
"None" if it is independent.

## Scope
- In scope: what this feature will do
- Out of scope: what this feature will NOT do (be explicit)

## Functional requirements
- FR-1: ...
- FR-2: ...

## Interfaces
Whichever apply to this project:
- Routes / API endpoints: `METHOD /path` — purpose — access level
  (public / logged-in / admin) — input — output
- CLI commands, events, or public functions
"No interface changes" if none.

## Data changes
New or changed tables, columns, models, constraints or migrations.
Always verify against the current schema before writing this.
"No data changes" if none.

## UI changes
- Create: new screens, pages, templates or components (with paths)
- Modify: existing ones and what changes
"No UI changes" if none.

## Files to change
Every existing file that will be modified.

## Files to create
Every new file that will be created, including test files.

## New dependencies
Each new package and why it is needed.
"No new dependencies" if none.

## Rules for implementation
- Every rule from CLAUDE.md that applies to this feature (stack,
  libraries to use or avoid, security, style)
- Any feature-specific constraints (performance, security,
  compatibility)
Do not invent rules that CLAUDE.md or the user's answers don't support.

## Edge cases and error handling
| Situation | Expected behaviour |
| --- | --- |
| ... | ... |

## Definition of done
A specific, testable checklist. Each item must pass or fail when you run
the tests, the app, or a command.
- [ ] At least one item for every functional requirement
- [ ] The error cases above are handled
- [ ] Tests cover the happy path, edge cases and failure cases
- [ ] Existing tests still pass

## Open questions and assumptions
Anything you assumed instead of confirming. "None" if nothing.
```

## Step 9 — Save the spec

Save it to `.claude/specs/<step_number>-<feature_slug>.md`.
Create the `.claude/specs/` folder if it doesn't exist.
Never overwrite an existing file.

## Step 10 — Report to the user

Print a short summary in exactly this format:

```
Branch:      <branch_name>  (from <base>)
Spec file:   .claude/specs/<step_number>-<feature_slug>.md
Title:       <feature_title>
Assumptions: <number of open questions and assumptions in the spec>
```

Then tell the user:
"Review the spec at `.claude/specs/<step_number>-<feature_slug>.md` and edit
anything that's wrong. Then switch to plan mode (press Shift+Tab until the
status bar shows plan mode, or start your next prompt with `/plan`) to
create the implementation plan."

Do not print the full spec in chat unless the user asks.
Do not commit anything and do not write implementation code.