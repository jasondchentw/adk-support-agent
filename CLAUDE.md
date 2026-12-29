# adk-support-agent

A customer-support agent on Google ADK: it searches a knowledge base, answers only from the documents, and hands off
to a human when they do not answer. Around it: an evaluation suite that runs without any key, a Go webhook service in
front of the agent, and a Cloud Run deploy script. Python 3.11 or later; the webhook is Go, standard library only.

Read `README.md` for the design and results, and the threat model in `docs/security.md` before a change to the
webhook, the guard, the tools or the deploy script.

## Commands

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt rank_bm25
python -m pytest -q                                    # offline, about a minute
SUPPORT_AGENT_MODEL=baseline ./run_eval.sh             # keyless; 12/18 and exit 1 is the baseline's known score
(cd webhook && test -z "$(gofmt -l .)" && go vet ./... && go test -race -count=1 ./...)
```

## Done means

1. The checks above pass. The Stop hook runs pytest, and the Go checks when `webhook/` changed.
2. The change was exercised in the running services, following `.claude/skills/run-adk-support-agent/SKILL.md`,
   including a case that must be refused.
3. You say which commands you ran, what they showed, and what you did not check.

## Rules

- **Git.** Work on a branch. Push the branch and check that CI passes; CI runs on every push. Do not merge into main,
  tag or release unless the maintainer asks for it in this conversation.
- **Money and cloud.** `SUPPORT_AGENT_MODEL` defaults to Gemini. Always set it to `baseline` or `hosted_vllm/<name>`
  unless asked to use Gemini. Do not run `deploy/cloudrun.sh` without `DRY_RUN=1` unless asked.
- **Keys.** There is no API key anywhere in the repo, the images or the deploy flow. Keep it that way. Do not read or
  print `support_agent/.env`.
- **Held-out questions.** `fresh`, `fresh2`, `fresh3` and the `h…` half of the core set are held out. Do not change
  the instruction, a tool description, the guard or retrieval to fix one of their questions, and do not put their
  wording in a prompt. Tune on the `d…` questions; to confirm, write a new batch.
- **Prompts are behaviour.** The instruction in `agent.py` and the docstrings in `tools.py` are what the model sees.
  A change to either needs an eval run before and after on a real model. If you cannot run one, say so.
- **One handoff rule, three places.** `guard.py`, the `handoff_claim` metric in `evals/metrics.py` and the Go webhook
  use the same rule. Change them together, with tests on both sides.
- **Measured numbers.** Every number in the READMEs and `docs/eval-report.md` comes from a file in `reports/`. Never
  edit a report by hand. Change a number only with a new report, and keep `README.md` and `README.zh-TW.md` in step.
- **The baseline stays a baseline.** `baseline_llm.py` is a rule-based stand-in so that CI needs no key. Its score is
  pinned by a test. Do not make it smarter.
- **Copied data.** `support_agent/data/corpus.json`, `evals/source/questions.json` and
  `evals/source/answer_labels.json` are copied unchanged from the earlier lab so results stay comparable. Do not edit.
- **Tests.** Do not delete, skip or loosen a test to get a change through. If a test is wrong, say so and show why.
- **Language.** Code comments, logs and customer-facing text are in Traditional Chinese. `README.md` is in English.

## Ask first

- A new dependency. The webhook uses the standard library only; the agent image holds ADK and LiteLLM only.
- Any change to who can call the agent or the webhook, to the service accounts, or to where a secret is kept.
- Changing a default: the model, the instruction version, the guard, or the answer check.
- Anything on the machine outside this repo: starting, stopping or changing a VM, touching a container you did not
  start, any `sudo` command, or a system setting such as a `sysctl`. Say what you would run, why the check needs it,
  and what you will put back afterwards. Without an answer, do the check another way and say what was not checked.
