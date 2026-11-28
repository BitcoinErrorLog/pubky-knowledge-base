---
title: "Jeb: Pubky AI Bot"
aliases:
  - "Jeb---Pubky-AI-Bot"
---

**Jeb** is an AI answer bot for the [[Explore/PubkyApp/Introduction|Pubky]] decentralized social network, implemented in `pubky-ai-bot` alongside **Pubchi**, a user-owned personal bot runtime that shares the same `bot-kit` core. Jeb answers public mentions with grounded explanations, thread summaries, Pubky graph queries, and cited web research while keeping key material isolated to a dedicated publishing process.

## Overview

Jeb operates as an autonomous agent on Pubky, polling [[PubkyNexus|Pubky Nexus]] for mentions and replying as an ordinary public account on its [[Homeservers|homeserver]]. Jeb reads only public Pubky data. The public text of the posts it is asked about, along with tool results from Nexus Scout, the knowledge corpus, and (when used) web search, is sent to a third-party model API, currently Moonshot AI (`kimi-k3.1-pro`), to generate the answer. No private messages or private data are read. Replies and tags live as public Pubky objects authored under Jeb's key.

### Key Characteristics

- **Postgres-Only Runtime**: Uses PostgreSQL with `pgvector` (384-dim `Xenova/bge-small-en-v1.5` embeddings), full-text search, and trigram matching for queues, mention claims, evidence, kill switches, and knowledge retrieval. Redis is not used.
- **Process-Isolated Signing Boundary**: Splits ingestion, reasoning, and publishing into three OS processes (`ingest`, `reason`, `publish`) so model prompts and tool execution never have access to bot signing keys.
- **Model and Brain Support**: Uses Moonshot AI (`kimi-k3.1-pro`) by default through the `moonshot` inference adapter, with optional same-provider fallback (`JEB_MODEL_FALLBACK`) and operator self-hosting support via `openai-compatible` or loopback `ollama`.
- **Extraction Resistance and Secret Scrubbing**: Enforces a pre-model extraction guard, tool-result secret scrubbing, and a final signing-boundary scrubber before any homeserver PUT.
- **Observability and Controls**: Structured JSON logging via Pino, Prometheus metrics on `/metrics`, loopback `/healthz` health checks, and Postgres-backed kill switches controlled via an authenticated loopback admin endpoint.
- **Open Source**: MIT licensed implementation in `pubky-ai-bot`.

## Capabilities

### Intent Routing and Answers

Jeb classifies mentions across a defined set of intents: `answer` (default), `summarize`, `explain_pubky`, `research_pubky`, `research_web`, `evidence_map`, `find`, `compare`, `decline`, and `ignore`.

- **Pubky Knowledge Retrieval**: Queries the local `knowledge_chunks` table in PostgreSQL (`pgvector` + FTS + trigram) populated from curated documentation via `--role ingest-knowledge`.
- **Thread Summaries**: Fetches public ancestor context from Nexus and produces concise summaries within configured token budgets.
- **Graph Queries (Nexus Scout)**: Executes guarded, schema-validated read queries against Nexus Scout with profiling and muted-visibility denylists enforced before execution.
- **Web Research (`search_web`)**: Looks up current events for `research_web` and `evidence_map` requests using Kimi Search (`JEB_WEB_PROVIDER=kimi`, default) or Brave Search (`JEB_WEB_PROVIDER=brave`), returning cited source URLs without fabricating citations.
- **Image Understanding**: Inspects public images attached to mentions, ancestor threads, and cited evidence posts under strict per-image/total byte limits, decoded-dimension visual token budgets, and SSRF-hardened DNS/IP pinning.
- **Open Tagging**: Tags its own replies and directly addressed public posts under Jeb's key using an open-tag policy enforced by style rules, slur/person/pubky denylists, and secret scrubbing at the signing boundary.

## Architecture

### Process Isolation

Three OS processes run from one TypeScript/Node.js 20+ codebase:

| Role | Command | Keys | Responsibility |
| --- | --- | --- | --- |
| `ingest` | `node dist/main.js --role ingest` | None (`JEB_BOT_PK` only) | Poll Nexus (`JEB_POLL_MS=3000`), claim `handled_mentions`, enqueue `work_queue` |
| `reason` | `node dist/main.js --role reason` | None (fails if key env is set) | Policy, intent routing, knowledge/Scout/web tools, evidence, enqueue `publish_requests` |
| `publish` | `node dist/main.js --role publish` | `PUBKY_BOT_SECRET_KEY_HEX` (or file / mnemonic) | Final scrub and validation, `@synonymdev/pubky` PUT, readback, idempotent reconciliation |
| `ingest-knowledge` | `node dist/main.js --role ingest-knowledge [--full]` | None | One-shot corpus ingestion into `knowledge_chunks` |
| `requeue` | `node dist/main.js --role requeue --mention <uri>` | None (`JEB_BOT_PK` only) | Operator one-shot to reopen skipped or failed mentions |
| `pubchi` | `node dist/main.js --role pubchi` | None (Phase 0 read-only) | Hosted Pubchi read-only gateway and NLQ/feed proposal API |
| `pubchi-migrate` | `node dist/main.js --role pubchi-migrate` | None | Dedicated one-shot Pubchi database migration runner |

Running `--role all` spawns `ingest`, `reason`, and `publish` as child OS processes (not threads) with explicit environment allowlists (`ingestChildEnv` and `reasonChildEnv`). Neither `ingest` nor `reason` receives `PUBKY_BOT_*`, `JEB_SIGNUP_TOKEN`, `ADMIN_TOKEN`, or `JEB_ADMIN_PORT`.

### Data Flow

1. **Mention Ingestion (`ingest`)**: Polls Nexus for mentions and replies to Jeb, records an idempotent claim in `handled_mentions`, and inserts a job into `work_queue`.
2. **Pre-Model Guard and Reasoning (`reason`)**: Runs the deterministic extraction guard, enforces per-user and global UTC-day token budgets and thread/hourly quotas, retrieves grounded chunks from PostgreSQL (`pgvector` + FTS), invokes bounded Scout or web tools as needed, scrubs tool results, records an evidence bundle, and inserts a row into `publish_requests`.
3. **Signing and Publication (`publish`)**: Re-validates reply text and outbound tags against the signing-boundary secret scrubber and open-tag denylist, publishes to the homeserver via `@synonymdev/pubky` with `pubky-app-specs` schema validation, reads back the published object, and reconciles state idempotently.

### Technology Stack

- **Language and Runtime**: TypeScript, Node.js 20.9+ (ESM)
- **Database and Embeddings**: PostgreSQL (`pg`) with `pgvector`, full-text search (`tsvector`), trigram indexes, and local `Xenova/bge-small-en-v1.5` embeddings (`@huggingface/transformers`)
- **AI Provider**: Moonshot AI (`kimi-k3.1-pro`) via `@ai-sdk/openai` / `ai`; optional `openai-compatible` or loopback `ollama` adapters for self-hosting
- **Web Search**: Kimi Search (`JEB_WEB_PROVIDER=kimi`, default), Brave Search API (`JEB_WEB_PROVIDER=brave`), or `off`
- **Image Processing**: `sharp` for decoded-dimension validation and visual budget enforcement
- **Pubky Integration**: `@synonymdev/pubky` SDK and `pubky-app-specs` schema validation
- **Observability**: Pino structured JSON logging (`pino`), Prometheus metrics (`prom-client`), loopback `/healthz` and admin kill-switch listeners

## Pubchi (User-Owned Personal Bot Runtime)

`pubky-ai-bot` also hosts **Pubchi**, a user-owned, graph-aware personal bot built on the shared `packages/bot-kit` and `packages/pubchi` modules.

- **Sovereign Identity and Bindings**: Each Pubchi bot holds its own Pubky identity generated and recoverable in [[Explore/Technologies/PubkyRing|Pubky Ring]], a standard profile at `pubky://<bot>/pub/pubky.app/profile.json`, a reciprocal owner binding at `pubky://<owner>/pub/app.pubchi/v1/bots/<bot>.json`, and portable versioned configuration under `pubky://<bot>/pub/app.pubchi/v1/`. The user's root key never leaves Ring.
- **Hosted Phase 0 Service (`--role pubchi`)**: Runs two read-only trust domains (Gateway/API and Reason/NLQ) with no scheduler, no publisher, and no bot signing key. It exposes `GET /healthz`, `POST /v1/query` (`who-tagged-me` and graph `ask`), and `POST /v1/feed` (`FeedProposalV1` and opt-in `FeedProposalV2` validated against `pubky-app-specs`). The feed brain is pinned to `kimi-k3.1-pro` with `PUBCHI_WEB_PROVIDER` configured independently of Jeb.
- **BYOB and Self-Hosting**: Because bot identity, owner binding, and configuration live on Pubky homeservers, operators can run their own self-hosted Pubchi or Jeb instance against a custom `openai-compatible` or loopback `ollama` endpoint without surrendering the bot's identity or public history.

## Deployment and Configuration

### Key Material (Publish Process Only)

- **`PUBKY_BOT_SECRET_KEY_HEX`** (preferred): 32-byte hex secret key.
- **`PUBKY_BOT_SECRET_KEY_FILE`**: Path to a mode-`0600` file containing the 64-character hex secret (generated via `npm run keygen -- --out <path>`).
- **`PUBKY_BOT_MNEMONIC`** (fallback): Derives the secret from the first 32 bytes of the BIP39 seed.

### Core Environment Variables

```bash
# Database (PostgreSQL with pgvector)
DATABASE_URL=postgres://user@127.0.0.1:5432/jeb

# Pubky Network
JEB_NEXUS_URL=https://nexus.staging.pubky.app
JEB_SCOUT_URL=https://nexus-scout.pubky.app
JEB_BOT_PK=

# Model and Brain Adapter
JEB_BRAIN=moonshot
JEB_MODEL=kimi-k3.1-pro
JEB_MODEL_BASE_URL=https://api.moonshot.ai/v1
JEB_MODEL_API_KEY=
JEB_MODEL_TEMPERATURE=1
JEB_MODEL_MAX_OUTPUT_TOKENS=4096
JEB_MODEL_FALLBACK=

# Web Search (kimi | brave | off)
JEB_WEB_PROVIDER=kimi
JEB_BRAVE_API_KEY=

# Quotas and Polling
JEB_POLL_MS=3000
JEB_DAILY_TOKEN_BUDGET=5000000
JEB_USER_DAILY_TOKEN_BUDGET=600000
JEB_MAX_REPLIES_PER_THREAD=12
JEB_MAX_PER_USER_PER_HOUR=5

# Observability and Admin Kill Switches (loopback by default)
JEB_BIND=127.0.0.1
JEB_PORT=3000
JEB_ADMIN_PORT=3001
ADMIN_TOKEN=
JEB_LOG_LEVEL=info
```

### Local Run and Corpus Load

```bash
npm install
npm run build
export DATABASE_URL=postgres://user@127.0.0.1:5432/jeb
node dist/main.js --role ingest-knowledge --full
node dist/main.js --role all
```

To run the read-only hosted Pubchi service:

```bash
node dist/main.js --role pubchi-migrate
node dist/main.js --role pubchi
```

## Safety, Quotas, and Kill Switches

### Extraction Resistance

1. **Pre-Model Extraction Guard** (`src/extraction-guard.ts`): Detects credential, environment, system-prompt, and persona-override extraction attempts before any model call and returns a fixed decline at zero token spend.
2. **Tool-Result Scrubber** (`src/tool-screen.ts` + `src/secret-scrub.ts`): Redacts secret-shaped spans (64-hex keys, BIP39 phrases, API tokens, credentialed database URLs, and literal configured secret env values compared in constant time) before tool output enters the model prompt.
3. **Signing-Boundary Scrubber** (`src/publish.ts`): Checks every outbound reply and tag before PUT. Caught replies are replaced with the fixed decline, self-tagged `declined`, and recorded in logs, evidence, and Prometheus metrics.

### Kill Switches and Audits

Postgres-backed switches (`switches` table plus `JEB_SWITCH_*` env overrides) allow immediate operational throttling or shutdown across `global`, `consumption`, `generation`, `replies`, `scout`, and `web` via loopback `POST /admin/switch/{name}` (`Authorization: Bearer $ADMIN_TOKEN`). Operational verification uses `npm run drill:killswitch` and `npm run dashboard -- --since 24h`.

Staff corrections are append-only (`npm run correct`): they record rows in `corrections` without rewriting published history and can export evaluation fixtures.

## Development and Testing

`npm test` creates and migrates a dedicated `jeb_vitest` PostgreSQL database and runs the Vitest suite plus Docker assertions.

```bash
npm run typecheck
npm test
npm run build && npm run build:contract
npm run eval:redteam
npm run eval:voice
```

## Privacy and Limitations

- **Public Data Only**: Jeb reads only public Pubky posts, profiles, and tags; private messages and private homeserver paths are never read.
- **Third-Party Model Processing**: Public mention text, thread context, Scout tool results, and web search snippets are sent to the configured model API (`api.moonshot.ai` by default) to generate answers.
- **Model Limits**: Responses remain subject to model errors, context limits, and rate caps; answers cite retrieved sources and surface quota boundaries explicitly.

## Resources

- **Repository**: [https://github.com/BitcoinErrorLog/pubky-ai-bot](https://github.com/BitcoinErrorLog/pubky-ai-bot) (and [https://github.com/pubky/pubky-ai-bot](https://github.com/pubky/pubky-ai-bot))
- **Pubky App**: [[Explore/PubkyApp/Introduction|Pubky App]]
- **Pubky Nexus**: [[PubkyNexus|Pubky Nexus]]
- **Pubky SDK**: [[Explore/PubkyCore/SDK|Pubky SDK]]
- **Homeserver**: [[Homeserver]]
- **Pubky Ring**: [[Explore/Technologies/PubkyRing|Pubky Ring]]
