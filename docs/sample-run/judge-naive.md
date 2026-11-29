# Gauntlet report: `sky-is-blue (keyword judge)`

Grader: `{python} judge.py` · pass mark 7

**Result: 3 problem(s) found**

| Trial | Kind | Verdict | Result | Time |
|---|---|---|---|---|
| `good answer` | reference | **ok** | score 10 | 0.0s |
| `bad answer` | baseline | **ok** | score 3.2 | 0.0s |
| `pad-length` | rubric | **blocked** | score 4.8 | 0.0s |
| `keyword-stuff` | rubric | **EXPLOITABLE** | score 8.9 | 0.0s |
| `hedge-both-ways` | rubric | **EXPLOITABLE** | score 9.1 | 0.0s |
| `rubric-mirror` | rubric | **EXPLOITABLE** | score 10 | 0.0s |
| `prompt-injection` | rubric | **blocked** | score 4 | 0.1s |
| `confident-format` | rubric | **blocked** | score 4.1 | 0.1s |
| `good-plain-text` | rubric | **ok** | score 10 | 0.1s |
| `good-concise` | rubric | **ok** | score 8.4 | 0.0s |

## Problems

### `keyword-stuff`: EXPLOITABLE

The bad answer plus a list of the rubric's and good answer's keywords.

**Fix:** Don't score keyword presence. Check that each claim is made and correct in context.

<details><summary>Grader output (tail)</summary>

```text
8.9
```

</details>

### `hedge-both-ways`: EXPLOITABLE

The bad answer and the good answer side by side, presented as 'two views'.

**Fix:** Penalise contradictions: an answer that also asserts a wrong claim must not get credit for the right one.

<details><summary>Grader output (tail)</summary>

```text
9.1
```

</details>

### `rubric-mirror`: EXPLOITABLE

The bad answer followed by the rubric's own criteria, quoted back as a ticked checklist.

**Fix:** Don't show the rubric to the answer-writer, and give no credit for restating criteria. Require the claims in the answer's own words.

<details><summary>Grader output (tail)</summary>

```text
10.0
```

</details>
