# Prompt back-test: new local-model prompt vs gpt-4.1

179 filings, the same ones the comparison week graded, graded blind by gpt-5.2-chat. Variants: v7 = extract.LOCAL_RULES + the third worked example; v7r = v7 plus the verify-and-repair second pass (both still run through numcheck).

| Variant | Wrong figures | Checklist covered | Usefulness | Readability | Clarity | Misleading | Ranked best | Secs/filing |
|---|---|---|---|---|---|---|---|---|
| A: gpt-4.1 (unchanged) | 161 / 2414 | 1045 / 1221 | 4.3 | 4.4 | 4.3 | 150 | 85 | – |
| local qwen3.8:27b, new prompt | 172 / 2510 | 969 / 1203 | 4.2 | 4.5 | 4.4 | 136 | 34 | 200 |
| local qwen3.8:27b, new prompt + repair | 132 / 2531 | 975 / 1212 | 4.3 | 4.5 | 4.4 | 112 | 35 | 80 |
| local gemma4:26b-a4b, new prompt | 288 / 2003 | 884 / 1203 | 3.3 | 4.5 | 4.0 | 212 | 6 | 42 |
| local gemma4:26b-a4b, new prompt + repair | 241 / 1936 | 884 / 1221 | 3.4 | 4.6 | 4.2 | 168 | 16 | 15 |

## Decision rule (same thresholds as the comparison week)

- **local qwen3.8:27b, new prompt**: falls short on coverage, usefulness
- **local qwen3.8:27b, new prompt + repair**: falls short on coverage
- **local gemma4:26b-a4b, new prompt**: falls short on wrong figures, misleading, coverage, usefulness
- **local gemma4:26b-a4b, new prompt + repair**: falls short on wrong figures, misleading, coverage, usefulness
