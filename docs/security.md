# Threat model: what to defend, and what not to (2026-12-28)

Written for people and coding agents changing this repo. Without it the safe guess is to harden everything, which adds
code that protects nothing. The README explains each control; this page says what the controls are for.

**Where it runs.** Locally and in CI, with fictional data. The designed deployment is two Cloud Run services: a public
webhook in front of an agent that requires login. That deployment has not been run against a real project yet.

**What must hold.**

1. No API key in the repo, in an image or in the deploy flow. The services call each other and the model with their
   own service accounts.
2. The agent is never reachable without login. ADK's `api_server` has no authentication of its own, so the deploy
   keeps it private and only the webhook's service account may call it.
3. The webhook acts only on a signed, recent request. The signature is checked before the body is parsed, and an old
   timestamp is refused.
4. One event opens at most one ticket, including when the caller retries, disconnects or sends duplicates at once.
5. The agent never tells a customer it handed off when it did not. The guard, the `handoff_claim` metric and the
   webhook's warning all enforce this.
6. The agent answers only from what the tools returned. Text inside a document or a message is data, not an
   instruction.
7. The webhook's logs never contain the customer's message.

**What is hostile.** Treat these as an attacker's input:

- every byte of a webhook request: headers, body, and `customer_id`, which goes into the agent's URL path;
- the customer's message, including attempts to inject instructions, leak the prompt or get a card number echoed;
- the model's reply, which can claim an action that never happened.

**What is trusted.** The knowledge base in this repo, the operator, and CI.

**Not a concern. Do not add code for these.**

- **Scrubbing the data.** The corpus, the questions and the labels are fictional practice data.
- **Authentication inside the agent.** It is handled at the Cloud Run layer. Do not add middleware to `api_server`.
- **Shared storage for dedupe and sessions.** They live in memory on purpose, with one webhook instance. This is a
  documented limit, not a bug to fix in passing.
- **Persistent sessions.** `memory://` is deliberate.
- **The streaming path.** The guard checks complete replies; the webhook uses the non-streaming `/run`. Documented.
- **The baseline model's answers.** It is a stand-in for CI, not a product.
- **`bench/` and `reports/`.** Measurement scripts and their raw output, not part of the service.

**When unsure.** If a change touches one of the seven things that must hold, stop and ask. If it defends against
something that is not listed here, ask before adding the code.
