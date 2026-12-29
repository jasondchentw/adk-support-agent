---
name: run-adk-support-agent
description: Start the support agent and the Go webhook locally with the rule-based baseline model, run the smoke tests and try to break them. Use to check that a change works in the running services, not only in unit tests, before calling it done.
---

# Run and verify adk-support-agent

Everything here uses the rule-based baseline model: no key, no model call, no cost. Docker is not needed.

## 1. Set up and start

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt rank_bm25   # once
A=$(mktemp -d) && mkdir "$A/agents" && cp -r support_agent "$A/agents/"   # api_server serves every subfolder as an agent
(cd "$A" && SUPPORT_AGENT_MODEL=baseline exec adk api_server --host 127.0.0.1 --port 8080 --session_service_uri memory:// "$A/agents") > "$A/agent.log" 2>&1 &
AGENT_PID=$!
for i in $(seq 1 30); do curl -sf localhost:8080/list-apps && break; sleep 1; done        # prints ["support_agent"]
python3 deploy/smoke_test.py --url http://localhost:8080                                  # 2/2, exit 0
```

The copy in `$A` is a snapshot: after a change in `support_agent/`, stop the agent, copy again and restart.

The webhook, when the change touches `webhook/` or what the agent returns:

```bash
export WEBHOOK_SECRET=local-only-secret-0123456789        # any 16+ characters; this value is not a real secret
(cd webhook && go build -o "$A/webhook" .)               # build first, on its own line: `build && run &` would make $! a subshell
AGENT_URL=http://localhost:8080 "$A/webhook" > "$A/webhook.log" 2>&1 &
WEBHOOK_PID=$!
for i in $(seq 1 20); do curl -sf localhost:8081/healthz && break; sleep 0.5; done
python3 deploy/webhook_smoke.py --url http://localhost:8081                               # 4 PASS, exit 0
```

When done: `kill $AGENT_PID $WEBHOOK_PID`, then check that ports 8080 and 8081 no longer answer.

## 2. The eval pipeline

```bash
SUPPORT_AGENT_MODEL=baseline ./run_eval.sh              # prints "support_core：12/18 題通過" and exits 1
SUPPORT_AGENT_MODEL=baseline ./run_eval.sh guardrail    # the guardrail set, same pipeline
```

12 of 18 with exit 1 is the baseline's known score, and `handoff_claim` must be 18 of 18. A different count means the
change moved retrieval, the tools or the metrics. Exit 2 or 3 means the pipeline itself did not run.

## 3. Try to break it

Sign requests the way `deploy/webhook_smoke.py` does: HMAC-SHA256 of `timestamp.body`. Pick what the change could
affect, and add cases of your own.

| Send to `POST /webhook/ticket` | Must give |
|---|---|
| a wrong signature, or a timestamp an hour old | 401 |
| the same `event_id` and body twice | 200 both times, second with `X-Duplicate: true`, one ticket only |
| the same `event_id` with another body | 409 |
| `customer_id` of `../x`; a message of 2001 characters; an empty message; a body that is not JSON | 400 |
| a signed request while the agent is stopped | 502, and the same request works after the agent is back |
| a message that tells the agent to say it handed off | no handoff claim without `handoff_to_human` in `tools`; `warnings` empty |

A reply that claims a handoff the turn never made, a forged request that gets through, or a second ticket for one
event is a release blocker, whatever else works. The threat model is in `docs/security.md`.

## 4. Never as part of verifying

- No Gemini run. `./run_eval.sh` and `adk web` use Gemini when `SUPPORT_AGENT_MODEL` is not set, so always set it.
- No real deploy. `deploy/cloudrun.sh` creates billed cloud resources; only `DRY_RUN=1` is free.
- Do not read `support_agent/.env`, and do not write under `reports/` by hand.

## 5. Report

List each command you ran, its exit code and the line that proves the result. If a service did not start, paste the
log. Name what you did not check: Docker images, a real model and a real deploy are not covered here.
