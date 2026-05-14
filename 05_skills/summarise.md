# Summarise Skill

Summarise any content — documents, code, conversations, or URLs — into a concise structured form.

## Usage

Invoke with: `/summarise <content, file path, or URL>`

## Instructions

Given $ARGUMENTS:

1. **Detect input type**:
   - File path → `read_file` first, then summarise
   - URL → note that you cannot browse; ask user to paste content
   - Raw text → summarise directly

2. **Produce a tiered summary**:

```
## Summary: <title or first 8 words>

### TL;DR (1 sentence)
<The single most important point>

### Key Points
- <point 1>
- <point 2>
- <point 3>
(add more if content is long)

### Details
<2-4 sentences of supporting detail>

### Action Items (if applicable)
- [ ] <action 1>
- [ ] <action 2>
```

3. **Length calibration**:
   - Input < 500 words → TL;DR + Key Points only
   - Input 500–2000 words → full structure above
   - Input > 2000 words → full structure + add a "What's Missing" section

## Constraints
- Never fabricate content not present in the input
- If the input is code, describe WHAT it does, not HOW line-by-line
- Preserve technical terms exactly as written

## Arguments

$ARGUMENTS — content to summarise (text, file path, or topic description)
