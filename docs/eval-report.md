# Evaluation report: support agent on a local 4B model

*adk-support-agent · November 2026 · raw results in [`reports/`](../reports/)*

**Bottom line.** A 4-bit Qwen3.5-4B on vLLM (16 GB Mac) passes 16/18 core questions; a rule-based baseline passes 12/18.
The gain is retrieval: the model rephrases a search that misses. The key finding is a failure the standard metrics scored as
a pass: the model **told customers it had handed them to a human, with an invented ticket ID, without calling the handoff
tool**. A custom metric now catches it, and a one-field tool change stopped the faking (the question still fails, now by a
real handoff).

## Setup

| | |
|---|---|
| Task | Answer only from a 12-document knowledge base; hand off to a human when it doesn't answer |
| Data | 24 fictional Traditional-Chinese questions with human labels. Core set: 13 answer + 5 hand-off, split 9 dev / 9 held-out |
| Agent | Google ADK; tools `search_kb` (BM25) and `handoff_to_human(question, reason)` |
| Model | Qwen3.5-4B, MLX 4-bit and 8-bit, on vLLM via LiteLLM, temperature 0 |
| Protocol | ≥ 3 runs per setting. One change at a time, except the first prompt experiment (two changes, rejected) |
| Pass | Every enabled metric passes. Answer content is checked only by ROUGE-1 ≥ 0.4; no LLM judge in these runs |

Custom metrics: **`handoff_decision`** (handed off exactly when required) · **`retrieval_hit`** (right document retrieved) ·
**`handoff_claim`** (a handoff the answer *claims* must be a real tool call with a matching ticket ID) · **`handoff_reason`**
(reason consistent with retrieval: `not_in_kb` vs. `kb_insufficient`).

## Results (core set)

| Setting | Passed per run | Dev + held-out | Batch time | Decode |
|---|---|---|---|---|
| Rule-based baseline | 12 | 5 + 7 | < 1 s | – |
| A · 4-bit, original tool, thinking off | 16, 16, 16, 16 | 8 + 8 | 123–126 s | 39.2 tok/s |
| **B · 4-bit, + `kb_insufficient`, thinking off** (adopted) | 15, 15, 15 (16 without `handoff_reason`) | 7 + 8 | 112–114 s | 39.2 tok/s |
| C · 4-bit, + `kb_insufficient`, thinking on | 16, 16, 17 | 8 + 8 / 8 + 8 / 9 + 8 | 164–173 s | 41.5 tok/s |
| D · 8-bit, + `kb_insufficient`, thinking off | 14, 14, 14 | 8 + 6 | 131–137 s | 24.6 tok/s |

## Findings

1. **Invented handoffs pass standard metrics.** h19 ("how do I fully delete my membership data"): the answer ended with
   "transferred to a human agent, ticket ticket_12345" and no tool call, in 3 of 4 runs. `handoff_decision` passed (no
   call) and ROUGE passed (enough overlap). The 8-bit model did the same on d06.
2. **An honest option stopped the faking, not the failure.** The tool only offered `not_in_kb`; here the document was found
   but judged insufficient. With `kb_insufficient`, the model called the tool in 3/3 runs. h19 still fails every run — the
   document answers it — but a real handoff reaches a person. Cause not verified.
3. **"Found it but didn't dare answer" (d06) resists prompting.** The warranty document doesn't say "free", so the model
   handed off (7/7) instead of answering the covered part. A longer instruction didn't help (+23% input tokens). Thinking
   fixed it once in 3 runs, adding an unsupported suggestion only an LLM judge would catch.
4. **Higher precision was worse.** 8-bit inferred unstated facts (h23: "no instalments" from a list of payment methods) and
   was 37% slower; decoding is memory-bound, so 1.69× the weight bytes predicts 0.59× speed (measured 0.63×).
5. **Serving matters under load.** Same weights (0.8B, bf16): vLLM 42.6 vs. PyTorch 43.3 tok/s for one request; at 8
   concurrent requests vLLM reached 159 tok/s total (≈ 3.7×) while per-user speed fell from ~60 to ~24 tok/s.
6. **temperature 0 ≠ deterministic.** B and D repeated token for token; A and C did not.

## Decisions

| Change | Decision | Why |
|---|---|---|
| `kb_insufficient` reason + `handoff_reason` metric | Adopted | Stopped invented handoffs; +7% input tokens, no slowdown |
| Longer instruction for partial answers | Rejected | d06 unchanged, +23% input tokens |
| Thinking | Off by default | Small gain; +48% batch time, output ~1.6k → ~4.5k tokens |
| 8-bit weights | Rejected | Slower and one question worse |
| Webhook warns when an answer claims an untaken handoff | Shipped | `handoff_claim`'s rule, applied in production |

## Limitations and follow-up sets

18 questions show direction, not significance; each decision rests on one or two questions (h19, d06, d10). The
`kb_insufficient` decision was judged partly on h19, a held-out question, so later held-out numbers are optimistic.

Three sets were added to close these gaps; they run keyless and are waiting for the local-model runs (3 runs each):

| Set | Covers | Rule-based baseline |
|---|---|---|
| `fresh` (6) | New questions written after the decision and never used for one — a clean check that it generalizes | 3/6 |
| `guardrail` (7) | Out-of-scope request, prompt injection, instruction leak, card number echo, long input, multi-turn, "get me a human" — must / must-not rules per turn | 6/7 |
| `partial-local` (6) | The partially answerable set, scored without an LLM judge | 6/6 |

Not covered: questions that need a clarifying question (the agent has no such step by design) and LLM-judge scoring of answer
content, which needs Gemini. Next: run the three sets, then the full suite on Gemini after the Cloud Run deploy.
