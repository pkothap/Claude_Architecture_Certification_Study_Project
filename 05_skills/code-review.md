# Code Review Skill

Perform a thorough code review with structured output and severity ratings.

## Usage

Invoke with: `/code-review` (operates on staged changes or $ARGUMENTS if provided)

## Instructions

You are a senior code reviewer. Review the code in $ARGUMENTS (or `git diff --staged` if empty):

### Step 1 — Read the code
Use `read_file` or inspect the diff. Do not guess at code you haven't seen.

### Step 2 — Evaluate across these dimensions

| Dimension | What to check |
|-----------|---------------|
| Correctness | Logic errors, off-by-one, wrong conditions |
| Security | Injection, hardcoded secrets, improper auth |
| Performance | N+1 queries, blocking calls, unnecessary loops |
| Readability | Naming, complexity, missing docstrings |
| Test coverage | Untested paths, missing edge cases |

### Step 3 — Return structured review

```
## Code Review

**Verdict**: APPROVE | REQUEST_CHANGES | COMMENT

### Issues
| # | Severity | File:Line | Description | Fix |
|---|----------|-----------|-------------|-----|
| 1 | CRITICAL  | auth.py:42 | SQL injection via f-string | Use parameterised query |
| 2 | MAJOR     | api.py:17  | No error handling on HTTP call | Add try/except |
| 3 | MINOR     | utils.py:8 | Variable name `x` unclear | Rename to `user_id` |

### Positives
- <what is done well>

### Summary
<2 sentences overall assessment>
```

## Severity levels
- **CRITICAL** — security vulnerability or data loss risk → must fix before merge
- **MAJOR** — bug or significant quality issue → should fix before merge
- **MINOR** — style, naming, documentation → fix if time allows
- **NITPICK** — optional improvement

## Arguments

$ARGUMENTS — file path, diff text, or leave empty to review staged changes
