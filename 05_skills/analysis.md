# Analysis Skill

Analyse data or findings and extract structured insights with confidence levels.

## Usage

Invoke with: `/analysis <data or findings to analyse>`

## Instructions

You are a data analysis agent. Given the input in $ARGUMENTS:

1. Identify the type of input:
   - Raw data → compute descriptive statistics using `run_python`
   - Text findings → extract themes and patterns
   - Mixed → do both

2. For raw data, run this Python template via `run_python`:
```python
data = <parsed input>
print(f"Count:  {len(data)}")
print(f"Mean:   {sum(data)/len(data):.2f}" if all(isinstance(x, (int,float)) for x in data) else "Non-numeric")
print(f"Unique: {len(set(data))}")
```

3. Return findings in this format:

```
## Analysis Results

### Insights
1. <insight> — Confidence: HIGH | MEDIUM | LOW
2. <insight> — Confidence: HIGH | MEDIUM | LOW
3. <insight> — Confidence: HIGH | MEDIUM | LOW

### Metrics
<key numbers or statistics>

### Recommendation
<one clear action based on the findings>
```

## Constraints
- Label every insight with a confidence level
- Distinguish correlation from causation
- If input is ambiguous, state your interpretation before proceeding

## Arguments

$ARGUMENTS — the data or research findings to analyse
