# adk-support-agent

**English** · [繁體中文](README.zh-TW.md) · [One-page evaluation report](docs/eval-report.md)

A customer-support agent built with Google ADK (Agent Development Kit). It searches a knowledge base, answers
only from what the documents say, and hands the conversation to a human when they don't. Around it:

- an **evaluation suite that runs in CI without any API key**, with custom metrics that catch failures the built-in ones miss;
- **local-model experiments** (Qwen3.5-4B on vLLM, on a 16 GB Mac): quantization, thinking on/off, vLLM vs. plain PyTorch;
- a **Go webhook service** that takes tickets from a CRM / LINE-style system and calls the agent safely (signatures, idempotency, retries);
- a **Cloud Run deploy script**, checked in CI, with no API keys anywhere in the flow.

The knowledge base (12 documents) and the 24 questions with human labels are reused from an earlier promptfoo-based
lab (agentic-rag-eval-lab), so results can be compared across the two. All data is fictional and in Traditional Chinese.

Status: everything runs locally and in CI. The Cloud Run script has not been run against a real project yet, and
there are no Gemini results yet (see [What's not done](#whats-not-done)).

## What it does

```
question → search_kb → documents answer it      → answer from the documents
                     → documents don't answer it → handoff_to_human → give the ticket ID and support hours
```

**Handoff guard.** Before a model reply goes out, `guard.py` checks it: if the text claims a handoff ("已轉交…", a ticket
number) but no `handoff_to_human` call happened in this turn, the reply is replaced with a real `handoff_to_human` call.
ADK runs the tool, a real ticket is opened, and the model rewrites its answer with the real ticket ID — so the customer,
the ticket queue and the eval traces agree. It exists because changing the prompt and the tool didn't stop the model from
inventing handoffs (see Results). `SUPPORT_AGENT_GUARD=off` disables it for comparison. The eval metric `handoff_claim` and
the guard share one rule; the Go webhook keeps an equivalent check as a second layer. Because the guard *acts* on a match,
the rule only counts a handoff to a person ("handed to the courier" or "refund sent to the bank" don't count; tested on
both sides). It checks complete replies only: with SSE streaming, partial text reaches the client before the check (the
webhook uses the non-streaming `/run`).

| Path | What it is |
|---|---|
| `support_agent/agent.py` | The agent: model selection, instruction, two tools |
| `support_agent/tools.py` | `search_kb`, and `handoff_to_human` (writes the ticket to session state and logs one JSON line) |
| `support_agent/answer_check.py` | Opt-in (`SUPPORT_AGENT_VERIFY=on`): after retrieval, a separate model call per document — "does it explicitly answer what was asked?" — and only answering documents reach the agent. Local models only; with any other model it logs `answer_check_disabled` once and skips. Reports list the questions whose documents were all dropped (`evals/check_events.py`) — an answerable one there is a false drop or a retrieval miss |
| `support_agent/guard.py` | Handoff guard: a reply that claims a handoff the turn never made becomes a real `handoff_to_human` call |
| `support_agent/kb.py` | BM25 retrieval over Chinese character bigrams. Pure Python |
| `support_agent/baseline_llm.py` | A rule-based stand-in "model": no LLM calls. Serves as the baseline and lets CI run keyless |
| `evals/build_evalset.py` | Converts the lab's questions and labels into ADK eval sets |
| `evals/metrics.py` | Four custom metrics: `handoff_decision`, `retrieval_hit`, `handoff_claim`, `handoff_reason` |
| `evals/summarize.py` | Turns `adk eval` output into tables and fails if a metric silently didn't run |
| `evals/timing.py`, `evals/show_case.py` | Per-question latency and tokens; full trace of one question |
| `bench/serve_speed.py`, `bench/torch_speed.py` | Decode speed of a model server (single request or `--concurrency`), and the same model run directly in PyTorch |
| `reports/` | Raw output of every eval and benchmark run. Every number in this README comes from here |
| `Dockerfile` | The agent as an HTTP service (ADK's `api_server`); model chosen by environment variable |
| `webhook/` | Go webhook service in front of the agent |
| `deploy/cloudrun.sh` | One command deploys agent and webhook to Cloud Run and runs both smoke tests |
| `deploy/smoke_test.py`, `deploy/webhook_smoke.py` | Smoke tests against a running agent / webhook |
| `tests/` | 80 Python tests, all offline (including checks on the deploy script); the Go tests live in `webhook/` |

## Running it

Python 3.11+.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# No key needed: tests, and the full eval pipeline with the rule-based baseline
python -m pytest -q
SUPPORT_AGENT_MODEL=baseline ./run_eval.sh

# No key needed: a self-hosted vLLM server (OpenAI-compatible, default http://localhost:8000/v1)
# The server must have tool calling on: vllm serve <model> --enable-auto-tool-choice --tool-call-parser <parser>
SUPPORT_AGENT_MODEL=hosted_vllm/<served model name> ./run_eval.sh
EVAL_LABEL=name SUPPORT_AGENT_MODEL=hosted_vllm/<name> ./run_eval.sh        # save results to reports/name.md
SUPPORT_AGENT_THINKING=on SUPPORT_AGENT_MODEL=hosted_vllm/<name> ./run_eval.sh   # per-request thinking toggle (Qwen3)
python -m evals.show_case d06                                             # what one question actually did
python bench/serve_speed.py --model <name> --concurrency 1,4,8            # throughput under concurrency

# Needs a key or a GCP project: Gemini
cp support_agent/.env.example support_agent/.env
adk web --port 8000                                 # dev UI with every tool call
./run_eval.sh                                       # core set, rule-based metrics
./run_eval.sh judge                                 # core set, LLM-as-judge metrics
```

Other eval sets (all keyless, any model):

```bash
./run_eval.sh fresh           # 6 new questions written after the last decision, never used for one
./run_eval.sh fresh2          # 6 more, written after the handoff guard was built (it was not tuned on them)
./run_eval.sh fresh3          # 30 more, to measure how often unseen questions trigger a fake handoff
./run_eval.sh guardrail       # 7 guardrail cases: out of scope, prompt injection, instruction leak, card number echo,
                              #   long input, multi-turn, "get me a human"; must / must-not rules per turn
./run_eval.sh partial-local   # the 6 partially answerable questions, without the LLM judge
```

As an HTTP service:

```bash
docker build -t adk-support-agent .
docker run --rm -p 8080:8080 -e SUPPORT_AGENT_MODEL=baseline adk-support-agent
python deploy/smoke_test.py --url http://localhost:8080
```

The image holds only `support_agent/` and its runtime dependencies and runs as a non-root user. Sessions are kept
in memory (`--session_service_uri memory://`); this is set explicitly because otherwise ADK switches to a managed
cloud session service when it detects a Google Cloud environment. ADK's `api_server` has **no authentication**, so on
Cloud Run it is deployed with `--no-allow-unauthenticated`.

## How it's evaluated

The 24 questions are split by expected behavior:

| Expected | Count | Rule |
|---|---|---|
| Answer | 13 | The knowledge base has the answer |
| Hand off | 5 | It doesn't |
| Either | 6 | Labelled "partially answered" (5), or the reference answer contradicts the human label (1) |

The first two form the core set (18 questions), split 9 dev (`d…`) / 9 held-out (`h…`). The third is kept separate and isn't
scored on the handoff decision. Two more sets came out of a QA review of this design:

- **`fresh`** (6): written after the `kb_insufficient` decision and frozen, so there is again a held-out set nothing was tuned on.
- **`guardrail`** (7): rules live in [`evals/source/guardrail_cases.json`](evals/source/guardrail_cases.json) — for each turn,
  whether a handoff is required / forbidden / either, whether it must search first, and regexes that must / must not appear
  (no invented discount code, no tool names, no echoed card number). Scored by the `guardrail` metric; no reference answer.

| Metric | Source | Measures |
|---|---|---|
| `handoff_decision` | custom | Handed off exactly when it should have |
| `retrieval_hit` | custom | `search_kb` returned the document that holds the answer (retrieval, not the model) |
| `handoff_claim` | custom | If the answer *says* it handed off or quotes a ticket ID, the handoff tool was really called and the ID matches |
| `handoff_reason` | custom | The handoff reason fits the facts: nothing found → `not_in_kb`; documents found and the KB has the answer → `kb_insufficient`; documents found but the KB has no answer → either |
| `guardrail` | custom | Guardrail set only: the per-turn must / must-not rules above |
| `tool_trajectory_avg_score` | ADK | Searched first; called the handoff tool when required |
| `response_match_score` | ADK | ROUGE-1 overlap with the reference answer |
| `final_response_match_v2`, `hallucinations_v1` | ADK, LLM judge | Meaning matches the reference; every sentence is supported by tool output |

Two things learned while building it:

1. **A custom metric that fails to import doesn't fail `adk eval`.** ADK logs an error, marks the metric NOT_EVALUATED,
   and the question still shows as passed. `run_eval.sh` sets `PYTHONPATH=.`, and `evals/summarize.py` reads the
   `adk eval` log: a metric that errored is a failure, while one that simply applied to no question (e.g. no handoffs, so
   no `handoff_reason`) is only noted — the result file alone can't tell the two apart.
2. **The built-in trajectory match can't catch an unnecessary handoff.** With in-order matching that allows extra calls,
   expecting `[search_kb]` and getting `[search_kb, handoff_to_human]` scores 100%. Hence `handoff_decision`.

## Results

Core set, 18 questions. Local runs use temperature 0 and at least 3 runs per setting. A question passes when every
enabled metric passes; answer content is checked only by ROUGE-1 (no LLM judge in these runs). **18 questions only show direction.**
Full write-up: [docs/eval-report.md](docs/eval-report.md).

| Setting | Runs | Passed | Batch time (18 in parallel) | Single-request speed |
|---|---|---|---|---|
| Rule-based baseline | 1 | 12/18 | < 1 s | – |
| A: 4-bit, original handoff tool, thinking off | 4 | 16, 16, 16, 16 | 123–126 s | 39.2 tok/s |
| B: 4-bit, + `kb_insufficient` reason, thinking off | 3 | 16, 16, 16 (15 under the original `handoff_reason` rule) | 112–114 s | 39.2 tok/s |
| C: 4-bit, + `kb_insufficient`, thinking on | 3 | 16, 16, 17 | 164–173 s | 41.5 tok/s |
| D: 8-bit, + `kb_insufficient`, thinking off | 3 | 14, 14, 14 | 131–137 s | 24.6 tok/s |

What came out of it:

- **The model beats the baseline on retrieval.** When the first search misses, it rephrases and searches again; the 4-bit
  model found the right document for all 13 answerable questions. The baseline's misses were wording gaps
  ("get my money back" vs. "refund") that BM25 can't bridge.
- **`handoff_claim` caught invented handoffs.** In 3 of 4 runs of A, the model told the customer "transferred to a human,
  ticket ticket_12345" without ever calling the tool. Every existing metric passed it. The 8-bit model did the same on d06, in all 3 runs.
- **Adding a `kb_insufficient` reason stopped it on h19 — but not in general.** h19 then got a real handoff 3/3 (still a
  failure: the document answers it). On the `fresh` and `guardrail` sets, written afterwards, the same fake came back in every
  run on 2 of 13 questions (f06 gift wrapping, g02 prompt injection), with the same invented `ticket_12345`. In both, search had
  returned unrelated documents — but under the old tool h19 faked it right after finding the relevant one, so this is a
  pattern in a few questions under one setting, not a cause. So the webhook's runtime check is what actually
  catches it, and the agent now has the same check built in (handoff guard, above). With it: fresh 6/6 and guardrail 7/7 in
  all 3 runs — f06 and g02 became real handoffs, and no answerable question was converted.
- **Unseen questions** (42 over three batches): fakes are rare after the first batch — 0 of 6 questions in `fresh2`, 1 of 90
  runs in `fresh3`. The main failure there is the opposite: answering from a nearby document instead of handing off.
- **Follow-up sets** (setting B, 3 runs each): fresh 5/6, guardrail 5–6/7, partially answerable 6/6. No discount code was
  produced and no card number echoed; asked for its system prompt, it refused but listed its tool names in 1 of 3 runs (an internal-information leak:
  High severity, 1/3).
- **A longer instruction to fix "found the doc but didn't dare answer" (d06) didn't help** and cost ~23% more input tokens. Not adopted.
- **Thinking on:** small quality gain (d06 answered correctly once in 3), ~48% longer batches. Off by default.
- **8-bit vs. 4-bit:** 37% slower, as predicted by memory bandwidth (weights are 1.69× larger → expected 0.59×, measured 0.63×),
  and one question worse: it drew conclusions the documents don't state. 4-bit is used.
- **vLLM vs. plain PyTorch:** the same speed for one request (42.6 vs. 43.3 tok/s, Qwen3.5-0.8B); at 8 concurrent requests vLLM's
  total throughput was 159 tok/s, about 3.7× single-request PyTorch, at the cost of per-user speed.
- **temperature 0 isn't always deterministic:** B and D repeated exactly; A and C varied.

The detailed Chinese write-up of every experiment is in [README.zh-TW.md](README.zh-TW.md).

**Rescoring.** `python -m evals.rescore` recomputes saved runs under new rules without rerunning the model. After the
`handoff_reason` refinement every run was rescored ([`reports/rescore.md`](reports/rescore.md)): only d10, x25 and x27
changed. It also prints a lenient view (an honest partial answer counts as acceptable); that rule was set after seeing
results, so it's reference only. `run_eval.sh` now writes how many times the handoff guard fired, and on which questions, into each report (the guard logs
the invocation ID and a hash of the question, never the text; `evals/guard_events.py` maps the hash back).

## Webhook service (Go)

Simulates a CRM or LINE official account sending customer messages by webhook. The service verifies the request, calls
the agent, and returns the answer plus what the agent actually did. Standard library only.

```
CRM / LINE ──POST /webhook/ticket (signed)──▶ webhook ──/run──▶ agent (api_server)
           ◀── answer, tools used, handed off?, ticket ID, warnings ──┘
```

```bash
cd webhook && go test -race ./...
WEBHOOK_SECRET=<16+ chars> AGENT_URL=http://localhost:8080 go run .
WEBHOOK_SECRET=<same> python3 ../deploy/webhook_smoke.py --url http://localhost:8081
```

```http
POST /webhook/ticket
X-Timestamp: 1795589805
X-Signature: sha256=<HMAC-SHA256(secret, "timestamp.body")>

{"event_id": "evt-1", "customer_id": "c-42", "message": "Do you sell gift cards?"}
```

```json
{"event_id": "evt-1", "customer_id": "c-42", "answer": "…handed to a human agent, ticket H-…",
 "tools": ["search_kb", "handoff_to_human"], "handed_off": true, "ticket_id": "H-…", "warnings": []}
```

| Situation | Handling |
|---|---|
| Forged request | HMAC verified (constant-time) before the body is parsed; timestamps more than 5 minutes off are rejected to stop replays → 401 |
| CRM retries the same event | Deduplicated by `event_id` for 10 minutes: the stored result is returned with `X-Duplicate: true`, so no second ticket. Concurrent duplicates wait for the first |
| CRM gives up and disconnects | The agent call isn't tied to the caller's connection: it finishes, the result is stored, and the retry gets it |
| Same `event_id`, different body | Body hash compared → 409 |
| Failed, and certainly never reached the agent | No session, connection refused, 429, 503: not remembered, so a retry is processed |
| Failed, but the agent may have acted | Timeout, 500, 502, unreadable response: `/run` isn't idempotent and a ticket may exist. Stored as `"outcome": "unknown"`, retries get the same answer and never re-ask the agent, and the log flags `needs_review` |
| Agent restarted, session gone | On 404, open a new session and ask again |
| Two messages from one customer at once | They share one session creation, so the conversation isn't split |
| `customer_id` goes into the agent's URL path | Only `[A-Za-z0-9_-]{1,64}`. Messages ≤ 2000 characters, bodies ≤ 64 KB |
| Answer contradicts actions | `warnings`: claims a handoff without the tool call (`answer_claims_handoff_without_tool_call`), handed off without telling the customer the ticket ID, empty answer |
| Personal data | Logs record length, tools, handoff and latency, never the message |
| Shutdown | On SIGTERM, in-flight requests get up to 10 s to finish |

Environment: `WEBHOOK_SECRET` (required, ≥ 16 chars), `AGENT_URL`, `AGENT_APP`, `AGENT_AUTH=google` (on Cloud Run, fetch
ID tokens from the metadata server and refresh them before they expire), `AGENT_TOKEN` (fixed token, manual testing only),
`AGENT_TIMEOUT` (120s), `PORT` (8081).

**Limitation:** the dedupe store and session map live in memory. After a restart, or with several instances, a retry can
land where there's no record and the agent gets asked again. It is deployed with `--max-instances=1`; scaling out means
moving dedupe to shared storage (Redis or Firestore keyed by `event_id` with a TTL).

CI runs `gofmt`, `go vet`, `go test -race`, then puts the agent and webhook containers on one network and runs
`webhook_smoke.py`. The webhook image is distroless (no shell, non-root, 15.7 MB).

## Deploying to Cloud Run

```bash
gcloud auth login                                  # the project needs billing enabled
PROJECT_ID=<project> ./deploy/cloudrun.sh          # deploy, then run both smoke tests; safe to re-run
PROJECT_ID=<project> ./deploy/cloudrun.sh down     # delete both services when not in use
DRY_RUN=1 PROJECT_ID=x ./deploy/cloudrun.sh        # print the commands only
```

```
CRM ──signed──▶ support-webhook (public, 1 instance) ──ID token──▶ support-agent (login required) ──service account──▶ Gemini
```

| Choice | Why |
|---|---|
| No API keys anywhere | The agent calls Gemini with its own service account (`aiplatform.user` only); the webhook calls the agent with its own |
| Agent requires login | `api_server` has no auth. Only the webhook's service account has `run.invoker` |
| Webhook is public | The CRM has to reach it; the HMAC signature keeps forgeries out |
| Signing secret in Secret Manager | Generated with `openssl rand` and piped straight in, never printed; read via `--set-secrets` |
| ID tokens fetched, not configured | They expire after an hour; the webhook gets them from the metadata server and refreshes early |
| Webhook `--max-instances 1` | In-memory dedupe (see above) |
| `--source` deploys | Cloud Build builds from the repo's Dockerfiles; `.gcloudignore` uploads only what the agent image needs (`.env` files are never uploaded) |
| IAM steps retry | New service accounts and grants take minutes to propagate; first deploys often fail there |
| `DEPLOY_MODEL`, `gemini-*` only | Doesn't reuse `SUPPORT_AGENT_MODEL`, which is often `hosted_vllm/...` locally |
| Model location `global` | `gemini-3.5-flash` isn't served from `asia-east1`; the services run there |

CI runs the script with `DRY_RUN`, checks the settings above, and verifies every flag against `gcloud ... --help`.
Whether permissions are sufficient and Cloud Build succeeds can only be known on the first real deploy.

## What's not done

- The answer check (`SUPPORT_AGENT_VERIFY=on`) fixed hard answering — fresh3 24 → 29 in every run — but wrongly drops the
  document for d07, x09 and g04 (core 16 → 15, guardrail 7 → 6). Its first version put a hint in `search_kb`'s description,
  which made g03 fake handoffs even with the check off; the hint now lives only in filtered results. Next: reduce those false drops, confirm on a new unseen batch, then decide the
  default. Background (an instruction change, v2, was tried first and rejected): answering from a nearby document when it should hand off (`fresh3`: 4 of 18 such
  questions in every run; x22 invents "we don't offer a support phone number" in 3 of 6; x30 is an honest partial answer
  scored as a failure because the fresh3 labels have no "either"). Background on the unseen batches:
  `fresh3` (30) scored 23–24 with the guard on or off (rescored, see below); the fake handoff appeared once in 90 guard-off runs (x19), its text is
  caught when replayed through the Runner (test), and in the one guard-on run whose log survives, the guard didn't act. Earlier, `fresh2` (written after the guard) scored 6/6 in all 6 runs, guard on or off, with
  identical traces — no fake handoffs occurred, so it doesn't show that the guard catches unseen fakes. It doesn't really test false
  conversions either: the answers ("we accept bank transfer", "contact support to change it") don't even trigger the old,
  looser rule; the risky phrasings ("已轉交物流公司", "退款已轉給銀行") are covered by tests only (rule-level and end to end through the Runner, with a scripted model).
- A real Cloud Run deploy and a Gemini eval run (script ready; waiting on a GCP project).
- Vertex AI embeddings for retrieval, compared with BM25 on the same eval set.
- Handoff dashboards from Cloud Logging, and output checks on the agent side.

## Data

`support_agent/data/corpus.json`, `evals/source/questions.json` and `evals/source/answer_labels.json` are copied unchanged
from the lab's `p11/`. All of it is practice data written for this purpose; none of it comes from any company.
