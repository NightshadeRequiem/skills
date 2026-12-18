---
name: weekly-report
description: Generate an English weekly report from Git/SVN commit history, detect missed commits from last week, and maintain a persistent annual work ledger. Use when the user asks to create a weekly report, summarize their weekly work, or review commits from this week or a specified week (写周报、生成周报、总结本周工作、补写上周周报、汇总提交记录).
---

# Weekly Report Generator

Generate a structured English weekly report from the user's Git/SVN commits (Monday–Sunday) and keep an annual persistent work ledger (`work-log-YYYY.md`) so the intent behind work survives across weeks.

> **Interaction convention**: Whenever a step asks the user for input, use the interactive question tool if available in the current environment; otherwise ask concisely in plain text.

## Step 1: Load Configuration (Repositories, Ledger & Identities)

Look for `weekly-report.config.json` in the current working directory (next to `weekly-report-YYYY-wXX.md`).

Supported schema:

```json
{
  "ledger_dir": "/abs/path/to/worklog",
  "repos": [
    "/abs/path/to/repo-a",
    "/abs/path/to/repo-b"
  ],
  "extra_emails": [],
  "svn_user": ""
}
```

1. **If `weekly-report.config.json` exists**:
   - Read `ledger_dir`, `repos`, optional `extra_emails`, and optional `svn_user`. Resolve relative paths against the current working directory.
   - If the user passed repo paths in their prompt, use those (and offer to save them); otherwise reuse `repos` directly without prompting—simply inform the user which repositories are being scanned so they can mention any additions/removals if needed.
   - Only ask if `repos` or `ledger_dir` is missing/empty.
2. **If `weekly-report.config.json` does not exist**:
   - Ask the user once for both values:
     ```
     1. Which repositories should I include? (paths, comma-separated or one per line)
     2. Where should I store the persistent work ledger (work-log-YYYY.md)? (default: ./worklog)
     ```
   - Resolve all paths to absolute paths and save `weekly-report.config.json` so subsequent runs skip this step.
3. **Validate repositories**: if a path does not exist or is neither Git nor SVN, warn and skip it.
4. **Ledger path**: `<ledger_dir>/work-log-YYYY.md` (create `<ledger_dir>` when writing if it does not exist).

## Step 2: Determine the Date Range

Default to the current ISO week (Monday 00:00:00 through Sunday 23:59:59, local time). If the user specifies another week or date (e.g., "last week", "2026-W50", or `2026-12-10`), set `base_date` to any date inside that target week.

Use deterministic `%u` (1=Mon..7=Sun) offset math and ISO week-year `%G` / ISO week `%V` so Mondays, Sundays, and year boundaries are always exact:

```bash
# Linux / WSL (GNU date)
base_date=$(date +%Y-%m-%d) # replace with YYYY-MM-DD if targeting another week
dow=$(date -d "$base_date" +%u)
monday=$(date -d "$base_date - $((dow - 1)) days" +%Y-%m-%d)
sunday=$(date -d "$monday + 6 days" +%Y-%m-%d)
next_monday=$(date -d "$monday + 7 days" +%Y-%m-%d)
iso_year=$(date -d "$monday" +%G)
week_num=$(date -d "$monday" +%V)
last_monday=$(date -d "$monday - 7 days" +%Y-%m-%d)
last_sunday=$(date -d "$monday - 1 day" +%Y-%m-%d)
last_iso_year=$(date -d "$last_monday" +%G)
last_week_num=$(date -d "$last_monday" +%V)
```

If GNU `date -d` is unavailable (e.g. macOS/BSD), use Python:

```bash
python3 -c '
import datetime, sys
base = datetime.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else datetime.date.today()
mon = base - datetime.timedelta(days=base.weekday())
sun = mon + datetime.timedelta(days=6)
next_mon = mon + datetime.timedelta(days=7)
last_mon = mon - datetime.timedelta(days=7)
last_sun = mon - datetime.timedelta(days=1)
iy, iw, _ = mon.isocalendar()
ly, lw, _ = last_mon.isocalendar()
print(f"monday={mon}\nsunday={sun}\nnext_monday={next_mon}\niso_year={iy}\nweek_num={iw:02d}\nlast_monday={last_mon}\nlast_sunday={last_sun}\nlast_iso_year={ly}\nlast_week_num={lw:02d}")
'
```

## Step 3: Collect Commits (This Week & Missed Commits from Last Week)

### Repository Detection Order

Check in priority order (first match wins):
1. **Git**: `.git` directory or file exists → Git repository
2. **SVN**: `.svn` directory exists → SVN repository
3. Otherwise: warn and skip

### Shared Collection Commands

Use the exact same commands for both this week (`start=<monday>`, `end=<sunday>`, `end_exclusive=<next_monday>`) and last week's missed-commit check (`start=<last_monday>`, `end=<last_sunday>`, `end_exclusive=<monday>`).

#### Git Repositories

Identify commits by **author email** (`%ae`), not author name. Only collect commits reachable from the **current branch**; never add `--all`, `--branches`, or `--remotes`, and never check out or switch branches on the user's behalf.

1. **Detect current branch**:
   ```bash
   cd "<repo_path>"
   git rev-parse --abbrev-ref HEAD
   ```
   - Normal branch → use as `<current-branch>`.
   - Detached HEAD (`HEAD`) → use literal `HEAD` and inform the user.
2. **Detect author email(s)**:
   ```bash
   git config user.email
   ```
   - Combine with any `extra_emails` from `weekly-report.config.json`. If no email is available, warn and skip this repo.
3. **Collect commits** using ASCII Record/Unit Separators (`%x1e` / `%x1f`) so `|` or `END` inside commit bodies never breaks parsing:
   ```bash
   git log <current-branch> \
     --since="<start> 00:00:00" \
     --until="<end> 23:59:59" \
     --pretty=format:"%x1e%H%x1f%h%x1f%s%x1f%ai%x1f%an%x1f%ae%x1f%B" \
     --no-merges
   ```
   - Keep only commits whose `%ae` matches any detected email (case-insensitive).
   - `%H` is the full hash (ledger & dedup key); `%h` is the short hash displayed in the report; `%s` is the subject; `%ai` is the author timestamp; `%B` is the full message body.
4. **Repo name**: `basename "$(git rev-parse --show-toplevel)"`.

#### SVN Repositories

1. **Resolve author username**:
   - Read `svn_user` from `weekly-report.config.json` (never use `svn info --show-item last-changed-author`, which returns whoever committed last in the repo).
   - If `svn_user` is empty, ask the user once for their SVN username and persist it to `weekly-report.config.json`.
2. **Collect commits** using XML and an exclusive next-day upper bound so Sunday commits are included and multi-line messages (including `Why:`) stay intact:
   ```bash
   cd "<repo_path>"
   svn log --xml -r "{<start>}:{<end_exclusive>}" --search "<svn_user>" .
   ```
   - Parse each `<logentry revision="...">`:
     - Keep only entries whose `<author>` equals `<svn_user>` exactly (avoids `--search` false positives when another author mentions `<svn_user>` in a message).
     - Convert `<date>` (UTC ISO 8601) to local time and keep only entries within `[<start> 00:00:00, <end> 23:59:59]` (drops SVN's extra pre-range boundary revision and any `<end_exclusive>` commits).
     - Key/display each revision as `r<revision>` and preserve full `<msg>` text.
3. **Repo name**: `basename "$(svn info --show-item repos-root-url)"`.

### Missed Commits from Last Week

Before finalizing the commit list, check whether last week's report exists in the current working directory:

1. Look for `weekly-report-<last_iso_year>-w<last_week_num>.md` first; if not found, check the legacy filename `weekly-report-w<last_week_num>.md`.
2. **If no previous report exists**, skip silently.
3. **If last week's report exists**:
   - Extract **every** reported hash inside bracketed hash lists (e.g., all `` `[0-9a-f]{7,40}` `` and `` `r[0-9]+` `` tokens inside `[...]`, supporting merged entries like ``[`a1b2c3d`, `e4f5g6h`]``).
   - Run the Git and SVN collection commands above for `[<last_monday>, <last_sunday>]` across all selected repositories.
   - Exclude any commit already present in last week's report (for Git, match reported short hash as a prefix of `%H`; for SVN, exact `r<revision>` match).
   - If missed commits remain, inform the user:
     ```
     Found N commit(s) from last week (<last_iso_year>-W<last_week_num>) not included in the previous report.
     They will appear under "## Late Additions from Last Week".
     ```
   - Note: last week's report determines whether a commit is a **late addition**; the work ledger (Step 5) determines whether its `What/Why/Impact` is already known (so re-running this week's report never drops late additions and never re-asks already-answered reasons).

## Step 4: Categorize Commits

Classify each commit using two-tier matching:

### Tier 1: Conventional Commits Prefix (Primary)

Match `^<type>(\([^)]+\))?!?:` at the start of the subject line (case-insensitive):

| Conventional Type | Category |
|---|---|
| `feat` | **New Features** |
| `fix`, `revert` | **Bug Fixes** |
| `perf`, `refactor`, `style` | **Refactoring** |
| `docs` | **Documentation** |
| `test` | **Testing** |
| `ci`, `build`, `chore` | **Infrastructure** |
| `i18n` | **Other** |

### Tier 2: Keyword Fallback (Non-Conventional Commits Only)

Only when the subject line does **not** have a Conventional Commits prefix, match case-insensitive whole-word keywords on the **subject line only** (never scan the commit body). First match wins:

| Category | Subject Keywords |
|---|---|
| **New Features** | `feat`, `add`, `implement`, `introduce`, `new`, `feature`, `support` |
| **Bug Fixes** | `fix`, `bugfix`, `patch`, `resolve`, `correct`, `repair`, `hotfix`, `revert` |
| **Refactoring** | `refactor`, `restructure`, `reorganize`, `clean`, `optimize`, `perf`, `simplify`, `extract`, `rename`, `move` |
| **Documentation** | `doc`, `docs`, `readme`, `comment`, `changelog` |
| **Testing** | `test`, `spec`, `coverage`, `assert`, `mock` |
| **Infrastructure** | `ci`, `cd`, `build`, `deploy`, `docker`, `config`, `setup`, `chore`, `deps` |
| **Other** | Everything else |

## Step 5: Fill Intent Gaps & Update the Work Ledger

The report must capture *why* work was done, not just *what* changed. Build or update this week's ledger entries before rendering the report.

### Ledger Schema

One Markdown file per year at `<ledger_dir>/work-log-YYYY.md`:

```markdown
# Work Log — 2026

## 2026-12-15 | <repo> | <Short outcome-oriented title>
- Commits: `<full-hash>`, `<full-hash>`
- Category: <Category 4 Step from>
- What: <what changed>
- Why: <why it was done> (source: commit-body | user)
- Impact: <effect or delivered value; write 未说明 when unknown>
```

- Entries are keyed by **full commit hashes** (Git `%H`; SVN `r<revision>`). Significant manual work from Step 6 uses `- Commits: none (manual)`.
- Merge related commits sharing the same intent into one entry rather than one entry per commit.
- When an entry merges commits across multiple dates, use the **latest commit date** (`YYYY-MM-DD`) in the heading.

### Procedure

1. **Load existing ledger**: read `work-log-YYYY.md` for the relevant year(s) (including the previous year when the week spans a year boundary). Map every existing full hash to its entry.
2. **Handle already-recorded commits**:
   - If a commit's hash is already in the ledger and its `Why` is populated (not `未说明`, `待确认`, or empty), reuse the existing entry without asking (unless the user explicitly asks to revise it).
   - If a commit's hash is already in the ledger with `Why: 未说明` or `待确认` (or when re-running the same week with user edits), update that existing entry in place rather than appending a duplicate.
3. **Parse `Why:` from commit bodies** for uncovered commits:
   - Match a line starting with `Why:`, `Reason:`, or `Motivation:` (case-insensitive).
   - If the reason wraps across immediately following non-empty lines (stopping at the next blank line or a footer token such as `BREAKING CHANGE:`, `Fixes #`, `Co-authored-by:`), join those continuation lines into one reason string.
   - Mark parsed entries as `source: commit-body` — no follow-up question needed.
4. **Group remaining uncovered commits** by repo and theme (shared files, feature, or subject prefix).
5. **Draft `What / Why / Impact / Category`** for uncovered commits lacking a `Why:` line:
   - Inspect read-only evidence as needed (`git show --stat <hash>`, focused diff, file paths, repo docs, prior reports).
   - Never invent intent: if evidence does not show *why*, write `待确认` in the draft and let the user fill it in.
6. **Ask the user once** if any uncovered group lacks a `Why:` line: present the grouped drafts (title, hashes, What, Why, Impact, Category) and let the user confirm, edit, or skip. If skipped, record `Why: 未说明 (source: user)`.
7. **Persist to the ledger**: create `work-log-YYYY.md` with `# Work Log — YYYY` if absent, then append new entries or update matching entries in place. Preserve the user's original wording (Chinese or English) in the ledger; Step 7 renders it into English for the report.

## Step 6: Ask for Manual Additions & Next Week's TODO

Combine both questions into a single prompt:

```
Before I generate the report, two quick optional questions (reply "none" to skip either):
1. Manual additions: any work this week not captured in commits? (e.g., design reviews, hardware bring-up/debugging, cross-team alignment, docs outside git)
2. Next week TODO: any planned tasks, deadlines, or focus areas for next week?
```

- **Manual additions**: include them under the matching project (or a `## Other Work` section) in the report. For significant non-code work (design reviews, hardware bring-up, key docs, cross-team milestones), also append an entry to `work-log-YYYY.md` with `- Commits: none (manual)` and `(source: user)` so it is preserved for long-term reviews.
- **Next week TODO**: group by project when possible and render under `## Next Week TODO` (omit the section if none).

## Step 7: Generate the Report

Produce a structured English weekly report from this week's ledger entries plus any manual additions. Translate or refine ledger wording into clear, concise English while preserving technical accuracy. Never invent details.

```markdown
# Weekly Report — <iso_year>-W<week_num>, YYYY-MM-DD ~ YYYY-MM-DD

## Late Additions from Last Week (<last_iso_year>-W<last_week_num>)

> _Only include this section if missed commits were found in Step 3_

### Project: <repo-name>

#### <Category>
- [`<hash>`] <Outcome-oriented title> (YYYY-MM-DD) — carried over from last week
  - Why: <reason>
  - Impact: <impact>

---

## Project: <repo-name>

### <Category: / Bug Documentation Features Fixes Infrastructure New Other Refactoring Testing>

- [`<hash>`, `<hash>`] <Outcome-oriented title> (YYYY-MM-DD)
  - Why: <reason>
  - Impact: <impact>

_(omit empty categories; omit the Impact line when the ledger value is empty, `未说明`, `N/A`, or `none`, case-insensitive)_

---

## Project: <repo-name-2>
...

---

## Summary

### Project: <repo-name>
- N commits | Category1: X, Category2: Y
- Key accomplishment or progress made this week
- Notable changes, milestones, or blockers resolved

### Project: <repo-name-2>
- N commits | Category1: X, Category2: Y
- Key accomplishment or progress made this week
- Notable changes, milestones, or blockers resolved

---

**Total commits**: N across M repositories
_(if late additions exist: **Total commits**: N this week (+K late additions) across M repositories)_

---

## Next Week TODO

### Project: <repo-name>
- Planned task or goal for next week
- Another planned item
```

Summary requirements:
- Show per-project commit counts and category breakdown.
- Summarize key accomplishments and progress per project in 2–3 concise bullets.
- Highlight notable milestones, delivered outcomes, or blockers resolved.

## Step 8: Save & Output

1. Confirm `work-log-YYYY.md` has been updated (including any significant manual entries from Step 6).
2. Save the report to `weekly-report-<iso_year>-w<week_num>.md` in the current working directory (e.g., `weekly-report-2026-w51.md`).
3. Display the full report to the user.

## Notes

- Repositories with no commits from the user: include with `"No commits this week."`.
- Git commits are scoped strictly to the currently checked-out branch (`git log <current-branch>`); unmerged branches are excluded, and the skill never checks out or switches branches.
- `git log --since/--until` filters by **committer date**, which can differ from author date (`%ai`) after a rebase or cherry-pick.
- Git identity is matched by author email (`%ae`, plus optional `extra_emails`); SVN identity is matched by configured `svn_user`.
- Handle missing repos, invalid paths, or VCS errors gracefully—warn and continue.
- Never invent intent or impact; record `未说明` in the ledger when the user skips providing a reason.