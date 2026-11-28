# GitHub + Antigravity Workflow

## Branches
- Stable branch: `main`
- Suggested branches:
  - `feature/frontend-shell` (Junior 1)
  - `feature/frontend-features` (Junior 2)
  - `feature/backend` (Senior 1)
  - `feature/ai-processing` (Senior 2)
  - `feature/qa-integration` (Senior 3)

Each member works on their own branch. Do not share one working branch between multiple people.

## Before starting work
```bash
git switch main
git pull origin main
git switch YOUR_BRANCH
git merge main
```

If your branch does not exist:
```bash
git switch -c YOUR_BRANCH
git push -u origin YOUR_BRANCH
```

## While working
- Make small, focused changes.
- Commit frequently.
- Do not edit files owned by another member.
- Inspect `git status` and `git diff` before committing.
- Keep frontend work aligned with mock data in `API_CONTRACT.md`.

## Commit and push
```bash
git status
git diff
git add YOUR-OWNED-FILES
git commit -m "Describe the change"
git push
```

## Pull Request
- Open a PR from your branch into `main`.
- Describe the changes and tests.
- Request review from the integration lead.
- Do not merge directly into `main`.

## After a PR is merged
```bash
git switch main
git pull origin main
git switch YOUR_BRANCH
git merge main
```

## Conflict handling
1. Stop; do not overwrite files.
2. Run `git status` to identify conflicted files.
3. Understand both changes before editing.
4. Ask file owners if intended behavior is unclear.
5. Resolve, run tests, and stage the resolved files.
6. Complete the merge commit if Git requires one.

Never use `git push --force`, `git reset --hard`, or blindly choose "Accept Current" / "Accept Incoming".
