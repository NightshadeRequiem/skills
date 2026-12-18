---
name: commit-message
description: Write or rewrite an English Git commit message with explicit What and Why sections based on staged diffs, an existing commit/draft, and task context. Use when the user asks to commit changes, draft or polish a commit message, or rewrite a vague commit message (写提交信息、生成 commit message、润色提交信息、提交代码).
---

# Commit Message Generator

Write a Conventional Commits 1.0.0 message that keeps intent reviewable weeks later. Base rules for types, scopes, breaking changes, direct dependencies, line length, and footers come from [guide-commit-message.md](../../../wiki/guides/commands/guide-commit-message.md), with two explicit additions/overrides:

- **Explicit `Why:` line**: read by [weekly-report](../weekly-report/SKILL.md) to populate the work ledger without re-asking.
- **Single-concern commits over multi-block messages**: unlike the guide's `Multiple Distinct Changes` fallback, always prefer splitting unrelated concerns into separate commits.

## Step 1: Gather Context (Read-Only)

1. **Check whether this is a rewrite or a new commit**:
   - **Rewrite mode**: if the user provides an existing commit hash (`git show --stat <hash>` / `git show <hash>`) or a draft message, read that directly and do not require a staged diff.
   - **New commit mode**: inspect status and diff stats first so large diffs or generated files do not flood context:
     ```bash
     git status --short
     git diff --staged --stat
     ```
     - If both staged and unstaged changes exist, write the message **strictly for the staged changes**.
     - If nothing is staged, inspect `git diff --stat` / `git diff` and do not stage files unless the user asked.
     - For normal-sized diffs, read `git diff --staged` (or `git diff`). For large diffs or diffs containing lockfiles, build artifacts, or binary files, inspect only the relevant source and package manifest files (`git diff --staged -- <paths>`).
2. **Match the repository style**:
   ```bash
   git log -n 10 --pretty=format:"%s"
   ```
3. **Collect the intent** from what is already known: the conversation, task/ticket description, bug symptom, customer or test requirement, review comment, branch name, or issue reference.
4. **Split mixed concerns**: if the diff contains multiple unrelated concerns, propose splitting it into separate commits (one logical change each) instead of writing one mixed message.

## Step 2: Confirm Intent Before Writing

- **Skip asking for trivial or self-explanatory changes**: for purely mechanical formatting (`style`), obvious typo fixes, or routine housekeeping (`chore`) where the subject already tells the whole story, omit `Why:` without asking.
- **Ask once for non-trivial changes with missing intent**: if the reason is not evident from the diff, task description, issue reference, or recent history, ask the user one short question (using the interactive question tool if available, otherwise directly in plain text):

  ```
  Why was this change made? What problem or requirement does it address?
  ```

- **Never invent a reason, motivation, or impact.** If the user does not provide one, omit the `Why:` line; the weekly report will ask for it later.

## Step 3: Write the Message

```text
<type>(<scope>): <imperative summary>

- <verifiable change 1>
- <verifiable change 2>

Why: <reason or problem being solved, from the user or task context>
```

Rules:

- **`<type>`**: one of `feat`, `fix`, `refactor`, `perf`, `test`, `docs`, `style`, `build`, `ci`, `chore`, `revert`, `i18n`. Omit `(<scope>)` when no single scope fits.
- **Breaking changes**: mark with `!` right before the colon (`<type>(<scope>)!: <summary>`) and/or include a `BREAKING CHANGE: <description>` footer.
- **Subject**: imperative mood, lowercase start, no trailing period, max 100 characters, English.
- **Body bullets (`-`)**: describe **what** changed using only facts verifiable from the diff, max 100 characters per line (wrap long lines without adding extra bullets). Avoid vague qualifiers such as "for clarity" unless the diff is purely formatting.
- **Dependency updates**: when both a package manifest (`package.json`, `Cargo.toml`, `pyproject.toml`, etc.) and a lockfile change, list **only** direct dependencies explicitly changed in the manifest (`pkg: old -> new`); omit transitive lockfile-only changes.
- **`Why:` line**: always emit the `Why:` prefix (never `Reason:` or `Motivation:`). Place it as its own paragraph after the `-` bullets (separated by one blank line) and before any standard footers. Prefer one line (max 100 characters) stating the problem or constraint rather than restating the diff.
- **Optional footers**: place after a blank line following `Why:` (or following the body if `Why:` is omitted), e.g. `BREAKING CHANGE: ...`, `Fixes #123`, `Co-authored-by: ...`.
- **Plain text only**: English only, no emoji, no Markdown fences or headings.
- **Minimal body**: omit the body entirely when the subject alone is fully self-explanatory and no `Why:` is known.

### Example

```text
feat(spatialfi): add loudness normalization stage

- add normalize_stage to the spatialfi pipeline
- expose target_lufs in the stage config

Why: reference playback loudness varies across devices and breaks A/B comparison
```

## Step 4: Output & Commit

- Return only the final commit message unless the user asks to discuss it.
- If the user asks you to commit, pass the message via a single-quoted heredoc so backticks, quotes, and `$variables` are never expanded by the shell:
  ```bash
  git commit -F - <<'EOF'
  <commit message>
  EOF
  ```
- **Adding a missing `Why:` later**:
  - If the commit is the local, **unpushed** `HEAD`, you may append `Why:` with `git commit --amend -F - <<'EOF' ... EOF`.
  - If the commit has already been **pushed/published**, do not rewrite history with `--amend`; record the reason later in the `weekly-report` work ledger instead.

## Paste-Ready Prompt (Non-Interactive Custom Prompt Slots)

Use this single-turn, non-interactive prompt when configuring an IDE's commit-message generator (Copilot custom instructions, Cursor rules, JetBrains prompt template, `CLAUDE.md`, `AGENTS.md`):

```text
You write Git commit messages in English from the staged diff, recent commit history, and task context.

Output ONLY the raw commit message—never explanations, questions, markdown fences, headings, or emoji.

Format:
<type>(<scope>): <imperative summary>

- <verifiable what: change>
- <verifiable what: change>

Why: <problem or requirement the change addresses>

Rules:
- type in feat, fix, refactor, perf, test, docs, style, build, ci, chore, revert, i18n; omit scope if unclear; append ! before : for breaking changes.
- Subject: imperative mood, lowercase start, no trailing period, max 100 chars.
- What bullets: only verifiable facts from the staged diff; max 100 chars per line; no vague wording.
- Dependency updates: list only direct dependencies changed in package manifests, never transitive lockfile-only changes.
- Why: one line starting with "Why:", max 100 chars. Use only a reason evident from the diff or task context; never invent one and never ask questions—omit the Why line if unknown or if the change is purely trivial.
- Place optional footers (BREAKING CHANGE:, Fixes #123, Co-authored-by:) after a blank line following Why.
- Omit the body if the subject is self-explanatory and no Why is known.
```

## Notes

- Output strictly uses `Why:` for consistency; `docs/skills/weekly-report/SKILL.md` accepts `Why:`, `Reason:`, and `Motivation:` (case-insensitive, including wrapped continuation lines) when parsing older commits.
- A commit message only records intent known at commit time. Missing reasons are filled in during the weekly report's ledger step rather than guessed here.