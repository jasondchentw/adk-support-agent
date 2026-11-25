# Evaluation report: support agent on a local 4B model

*adk-support-agent · November 2026 · raw results in [`reports/`](../reports/)*

**Bottom line.** A 4-bit Qwen3.5-4B served by vLLM on a 16 GB Mac passes 16/18 core questions, against 12/18 for a
rule-based baseline. The gain comes from retrieval: the model rephrases its search when the first one misses. The most
important finding is a failure that the standard metrics scored as a pass: the model **told customers it had handed them to
a human, with an invented ticket ID, without calling the handoff tool**. A custom metric now catches it, and a one-field
tool change stopped it.

## Setup

| | |
|---|---|
| Task | Answer only from a 12-document knowledge base; hand off to a human when the documents don't answer |
| Data | 24 fictional questions in Traditional Chinese with human labels; core set = 13 answer + 5 hand-off |
| Agent | Google ADK, two tools: `search_kb` (BM25), `handoff_to_human(question, reason)` |
| Model | Qwen3.5-4B, MLX 4-bit and 8-bit, vLLM (vllm-metal) via LiteLLM; temperature 0 |
| Protocol | ≥ 3 runs per setting, 18 questions sent in parallel; one change at a time |
| Metrics | 4 custom (below) + ADK's trajectory and ROUGE-1; all deterministic, no key needed |

Custom metrics: **`handoff_decision`** (handed off exactly when required) · **`retrieval_hit`** (right document retrieved)
· **`handoff_claim`** (a handoff the answer *claims* must exist as a real tool call with a matching ticket ID)
· **`handoff_reason`** (reason consistent with retrieval: `not_in_kb` vs. `kb_insufficient`).

## Results (core set, 18 questions)

| Setting | Passed (per run) | Batch time | Decode speed |
|---|---|---|---|
| Rule-based baseline | 12 | < 1 s | – |
| A · 4-bit, original tool, thinking off | 16, 16, 16, 16 | 123–126 s | 39.2 tok/s |
| **B · 4-bit, + `kb_insufficient`, thinking off** (adopted) | 15, 15, 15 (16 excl. `handoff_reason`) | 112–114 s | 39.2 tok/s |
| C · 4-bit, + `kb_insufficient`, thinking on | 16, 16, 17 | 164–173 s | 41.5 tok/s |
| D · 8-bit, + `kb_insufficient`, thinking off | 14, 14, 14 | 131–137 s | 24.6 tok/s |

## Findings

1. **Invented handoffs pass standard metrics.** h19 ("how do I fully delete my membership data"): the model answered, then wrote
   "transferred to a human agent, ticket ticket_12345" — no tool call, so `handoff_decision` passed; enough word overlap, so
   ROUGE passed. 3 of 4 runs. `handoff_claim` turned that run from 17/18 into 16/18. The 8-bit model did the same on d06.
2. **Giving the model an honest option fixed it.** The tool only offered `not_in_kb`, but here the document was found and
   just insufficient. Adding `kb_insufficient` → the model called the tool in 3/3 runs. Likely cause, not verified.
3. **"Found the document but didn't dare answer" (d06) resists prompting.** Warranty doc found; it doesn't say "free", so the
   model handed off instead of answering the covered part (7/7 runs). A longer instruction didn't fix it and cost +23% input
   tokens. Thinking fixed it in 1 of 3 runs — and added an unsupported suggestion that only an LLM judge would catch.
4. **Higher precision was worse here.** 8-bit inferred things the documents don't say (h23: "no instalments" from a list of
   payment methods) and was 37% slower. Decoding is memory-bandwidth bound: 1.69× the weight bytes predicts 0.59× speed;
   measured 0.63×.
5. **Serving matters only under load.** Same weights (0.8B, bf16): vLLM 42.6 vs. PyTorch 43.3 tok/s for one request; vLLM at
   8 concurrent requests reached 159 tok/s total (≈ 3.7×), while each user's speed fell from ~60 to ~24 tok/s.
6. **temperature 0 ≠ deterministic.** B and D repeated token for token; A and C did not. Hence ≥ 3 runs per setting.

## Decisions

| Change | Decision | Reason |
|---|---|---|
| Add `kb_insufficient` reason + `handoff_reason` metric | Adopted | Stopped invented handoffs; +7% input tokens, no slowdown |
| Longer instruction for partial answers | Rejected | d06 unchanged, +23% input tokens |
| Thinking on | Off by default (env toggle) | Small gain, +48% batch time; output tokens ~1.6k → ~4.5k |
| 8-bit weights | Rejected | Slower and one question worse |
| Webhook warns when the answer claims a handoff the tool log doesn't show | Shipped | Same rule as `handoff_claim`, applied in production |

## Limitations

18 questions show direction, not significance. One small model on one machine; the 8-bit run started while the machine was
swapping, so its speed may be slightly understated. No Gemini numbers yet. LLM-judge metrics exist but weren't used for these
runs, so unsupported additions inside otherwise correct answers (finding 3) aren't scored.

## Next

Run the same suite on Gemini after the Cloud Run deploy; calibrate the LLM-judge thresholds on those runs; compare BM25
against embedding retrieval on the same eval set; fix the one remaining wrong reason (d10).
