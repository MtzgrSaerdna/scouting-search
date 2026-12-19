# AGENTS.md

## Agent skills

### Issue tracker

Issues are tracked in GitHub Issues (MtzgrSaerdna/scouting-search) via the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

Default vocabulary: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.

## Language

Write everything that is documented in English: docs, `GLOSSARY.md`, ADRs, README, issues, PRs, commit messages, code and code comments. This holds even when the conversation with the user is in German.

## Git workflow

- Never commit to `main` directly. Every change goes through a branch and a pull request.
- Name branches `<type>/<short-description>`, with the type being `feat`, `fix`, `docs`, `chore`, `refactor`, `test` or `ci`.
- Keep each PR to one concern and link its issue with `Closes #<n>` when there is one.
- Before a PR is merged, rebase its branch onto the latest `main` and push with `--force-with-lease`. Never merge `main` into a branch. Branches then never cross in the graph.
- PRs are merged with a merge commit, never squashed or fast-forwarded, so that every branch stays visible in the graph. The PR title and description become the message of the merge commit.
- Keep branches short: tidy up fixup commits before review, so that each remaining commit is a meaningful step.
- Write the title as a Conventional Commit that names the outcome, such as `feat: import Wyscout player profiles`, not `feat: update importer`.
- Write the description so that it makes sense in `git log --first-parent` without the PR: what changed, why, and any consequence a later reader needs to know. Update it if the PR changes during review.
- CI must pass before merging. The maintainer reviews and merges; agents do not merge.
