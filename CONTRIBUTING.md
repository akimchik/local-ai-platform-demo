# Contributing & Application Lifecycle Management (ALM)

This repository follows a zero-defect, Issue-to-PR lifecycle aligned with
GitHub Projects, SemVer releases, and automated verification gates.

## 1. Issue Triage & Planning
1. Open an issue using `.github/ISSUE_TEMPLATE/` (`[FEAT]` or `[BUG]`), tagged with
   the target `ROADMAP.md` phase (`phase:0-foundation` through `phase:3-enterprise-scaleout`).
2. Keep the issue body concise (problem statement + acceptance criteria).
3. Post the detailed, PR-ready engineering blueprint as a comment on that issue
   before branching.

## 2. Mandatory 4-Step Branching Sequence
Never commit directly to `main`. Always branch cleanly from `main` using double-quoted
versioned branch names (`zsh` safe):

```sh
git checkout main
git pull origin main
git branch "feat/<issue-slug>-(1)"
git push origin "feat/<issue-slug>-(1)"
git checkout "feat/<issue-slug>-(1)"
```

## 3. Implementation & Same-PR Documentation Sync
- Implement changes alongside tests in `tests/`.
- Update `CHANGELOG.md`, `ROADMAP.md`, and `README.md` (`## Repository Structure`)
  in the same branch so tracked files remain in 1:1 parity with `git ls-files`.
- Never commit `.env`, runtime logs, binary archives (`*.zip`, `*.tar.gz`), or
  hardcoded user home directory paths.

## 4. Local Verification Gate (Zero Errors Required)
Run both gates before pushing:

```sh
make check
make dry-run
```

## 5. Pull Request & Automated Pipelines
- Open a PR against `main` using `.github/PULL_REQUEST_TEMPLATE.md` (`Closes #<id>`).
- `.github/workflows/ci.yml` runs on every push and PR to verify `.env.example`,
  `docker compose config`, `make check`, and `make dry-run`.
- Leave PRs open for human review/merge (never force-merge).

## 6. Release Lifecycle (SemVer)
After merging to `main`:
1. Move `[Unreleased]` notes in `CHANGELOG.md` into the new SemVer header.
2. Create an annotated tag (`git tag -a vX.Y.Z -m "Release vX.Y.Z"`) and push it.
3. `.github/workflows/release.yml` re-runs `make check` and `make dry-run` before
   publishing the GitHub Release.
