# Agents and services spec

Exact interfaces for `apps/api/app/services/` and `apps/api/app/agents/`. Code against these Protocols so jobs can be built in parallel. Pure checks and numbers live in `app/domain/` (already built); agents call them, they never recompute them. Python 3.11, `from __future__ import annotations`, async where I/O happens, pydantic models for data crossing a boundary, `Decimal` for money.

## 1. Services (`app/services/`)

Each service has a Protocol in `base.py` of its package, one real implementation, typed errors, and tests that use `httpx.MockTransport` (never the network). Real keys come from `Settings`; missing key means the service reports `Unavailable` (typed error), it never returns invented output.

### 1.1 `llm` (Groq)

```python
class LLM(Protocol):
    async def complete_json(self, *, system: str, user: str, schema: type[BaseModel],
                            temperature: float = 0.0, max_tokens: int = 600) -> BaseModel: ...
    async def complete_text(self, *, system: str, user: str, temperature: float = 0.3,
                            max_tokens: int = 200) -> str: ...
```

- Endpoint `POST https://api.groq.com/openai/v1/chat/completions`, `Authorization: Bearer $GROQ_API_KEY`, model from `GROQ_MODEL` (default `qwen/qwen3.8-27b`). JSON mode via `response_format={"type":"json_object"}`; the result is validated against `schema`; one retry on invalid JSON with the validation error appended; then raise `LLMInvalidOutput`.
- Retries: 2 on 429/5xx with jittered backoff honouring `Retry-After`; per-call timeout 8 s; raises `LLMUnavailable` after.
- Strips reasoning blocks (`<think>…</think>`) before parsing. Never logs prompts that contain phone numbers.

### 1.2 `speech`

```python
class STT(Protocol):
    async def transcribe(self, audio: bytes, *, content_type: str, lang_hint: str | None) -> Transcript: ...
class TTS(Protocol):
    async def synthesize(self, text: str, *, lang: str) -> Audio: ...     # Audio(bytes, content_type, duration_ms|None)
Transcript = {text, lang, confidence: float | None, provider}
```

- STT order: Sarvam (`POST https://api.sarvam.ai/speech-to-text`, header `api-subscription-key`, multipart `file`, `model` from `SARVAM_STT_MODEL`, `mode=transcribe`, language auto-detect unless `lang_hint`), then Groq Whisper (`POST https://api.groq.com/openai/v1/audio/transcriptions`, model from `GROQ_STT_MODEL`, `response_format=verbose_json`). Sarvam REST accepts roughly 30 s of audio, so the route rejects longer clips.
- TTS order: Sarvam (`POST https://api.sarvam.ai/text-to-speech`, JSON `{text, <language param>, model from SARVAM_TTS_MODEL, speaker from SARVAM_TTS_SPEAKER}`; response `audios[0]` is base64 audio). The language parameter name differs between doc pages (`language_code` vs `target_language_code`): make it one constant, `SARVAM_TTS_LANG_PARAM`, and cover both in tests. If Sarvam fails, return `TTSUnavailable`; the client then uses browser `speechSynthesis` (the API reports `degraded: ["tts_fallback"]`).
- Text over 2,500 characters is split at sentence boundaries. Confidence below `STT_MIN_CONFIDENCE` (default 0.5) lets the coordinator ask to repeat.
- **Unverified against the live Sarvam API until keys exist**; every Sarvam call site is isolated so a field rename is a one-line change. The report must say so.

### 1.3 `storage` (S3 API)

```python
class Storage(Protocol):
    def presign_put(self, key: str, *, content_type: str, max_bytes: int, expires: int = 300) -> PresignedPut: ...
    def presign_get(self, key: str, *, expires: int = 300) -> str: ...
    async def head(self, key: str) -> ObjectInfo | None: ...      # size, content_type, etag
    async def put_bytes(self, key: str, data: bytes, *, content_type: str) -> None: ...
    async def get_bytes(self, key: str) -> bytes: ...
```

Keys are namespaced `artisans/{artisan_id}/pieces/{piece_id}/{uuid}.{ext}` and `artisans/{artisan_id}/audio/{turn_id}.{ext}`; the service refuses keys not under the given artisan prefix (a helper `key_for(artisan_id, ...)` builds them). boto3 in a thread executor, or `aioboto3` if added deliberately.

### 1.4 `otp`

```python
class OTPProvider(Protocol):
    async def send(self, phone: str, code: str) -> None: ...
class DemoModeOTP:   # only when DEMO_MODE=true; code is DEMO_OTP (env), responses carry mock=true
```

Codes are random 6 digits, stored hashed with expiry in `otp_challenges`; the real provider is an open question (SMS or WhatsApp), so only the interface and `DemoModeOTP` exist now. In production (`APP_ENV=production`) `DEMO_MODE=true` is refused at startup.

### 1.5 Import paths (fixed so jobs can build in parallel)

| Package | Exports (in `__init__.py`) |
| --- | --- |
| `app.services.llm` | `LLM` (Protocol), `GroqLLM`, `LLMUnavailable`, `LLMInvalidOutput` |
| `app.services.speech` | `STT`, `TTS` (Protocols), `Transcript`, `Audio`, `FallbackSTT`, `SarvamSTT`, `GroqWhisperSTT`, `SarvamTTS`, `SpeechUnavailable` |
| `app.services.storage` | `Storage` (Protocol), `S3Storage`, `PresignedPut`, `ObjectInfo`, `key_for`, `StorageError` |
| `app.services.otp` | `OTPProvider` (Protocol), `DemoModeOTP`, `OTPUnavailable` |

Code that consumes a service imports its types only under `TYPE_CHECKING` (with `from __future__ import annotations`) and builds real instances in `app/deps.py` provider functions; tests replace providers with `app.dependency_overrides` and fakes from `tests/fakes.py`. This lets each package be built and landed independently.

## 2. Coordinator (`app/agents/coordinator.py`)

A deterministic state machine per piece (D-02). One public entry:

```python
async def handle_turn(deps: Deps, artisan: Artisan, turn: TurnInput) -> TurnResult
```

`Deps` bundles `conn` factory, `llm`, `stt`, `tts`, `storage`, `agents` registry, `clock`. Tests pass fakes defined in `tests/` only.

Steps, in order (each writes an `agent_events` row with agent, latency_ms, tokens):

1. **Input**: audio → `stt.transcribe` (low confidence or empty → `needs: "repeat"`); text → used as is. Button → decision supplied.
2. **Pending proposal?** `proposals.get_pending(conn, artisan_id)`. If yes: `approval.classify` (skip for buttons). HAAN → `approvals.append`, `proposals.mark_decided('approved')`, then **execute** via the agent that owns `kind` (`execute_proposal`), which must call `can_execute` with the stored payload and then perform exactly that write. NA → append NA, mark `rejected`, ask what to change. UNCLEAR → append UNCLEAR (not decided), re-read the stored `spoken_summary`. Stop; do not route this utterance elsewhere.
3. **Route**: `llm.complete_json` into `Intent` (`onboard`, `photos`, `story`, `price`, `listing`, `inquiry_status`, `smalltalk`, `unknown`) at temperature 0; the coordinator checks the intent is allowed in the piece's stage (table below). Disallowed → a short explanation reply, no write.
4. **Agent** handles the intent: extracts inputs with the LLM, calls domain functions for numbers and checks, writes through scoped repos, may create **one** proposal (`proposals.create_pending` with `payload_hash` from `approval.payload_hash`).
5. **Reply**: agent returns `text_native` (≤ 3 sentences, artisan's language, numbers spoken clearly) and `text_en`; `tts.synthesize` → store audio via `storage.put_bytes` → signed URL. TTS failure → `degraded`, text only.
6. **Persist**: `messages` rows (native and English), `agent_events`.

Stage permissions:

| Stage | Allowed intents |
| --- | --- |
| DRAFT | photos, story, smalltalk |
| PHOTOS_OK | photos, story, price |
| STORY_OK | story, price, listing |
| LISTING_OK | story, price, listing |
| PRICED | price, listing |
| APPROVED | listing |
| PUBLISHED / SOLD | inquiry_status, smalltalk |

`onboard` is allowed only when the artisan is not onboarded. Moves to APPROVED, PUBLISHED, SOLD happen only inside `execute_proposal` through `pieces.set_stage_from_approved_proposal`.

## 3. Agents (`app/agents/<name>.py`)

Each agent class implements `async def handle(ctx, intent, utterance) -> AgentResult` and, if it can propose, `async def execute_proposal(ctx, proposal) -> AgentResult`. `ctx` carries `conn`, `artisan`, `piece`, `llm`, `locale`. `AgentResult = {reply_native, reply_en, piece_updates: dict, proposal: ProposalDraft | None, needs: str | None}`.

| Agent | Job | Domain calls | May propose |
| --- | --- | --- | --- |
| **Darpan** photos | per photo: quality verdict (blur, distance, lighting; deterministic checks on image bytes first, LLM vision optional), retake prompt text, attribute extraction into claims with evidence | `truth_lock.check` | none |
| **Kahani** story | native-language story from claims and the artisan's words, plus English; craft terms preserved; no claim without evidence | `truth_lock.check` | none |
| **Mol** price | extract cost inputs from speech (asks for missing ones one at a time), compute floor, band from comparables, suggest | `pricing.*` | `price` |
| **Bazaar** listing | listing from the verified story and claims (no new product prose), ONDC catalog item (sandbox payload) | none | `publish` |
| **Saudā** bulk | capacity audit and counter-offer | `capacity.*`, `pricing.min_unit_price` | `counter_offer`, `deadline` |
| **Pehchaan** provenance | on publish, canonical record, sign, QR payload | `provenance.*` | none |

Rules the agents enforce (tests in `tests/agents/`):

- A claim from speech is kept only if the artisan's own words contain its value; a photo alone supports no claim. Known limit: this cannot detect negation ("this is not silk"), and words it does not know are dropped.
- Mol asks for the story before proposing a price (Kahani is not allowed after approval).
- Anything read aloud for approval (price, publish) must contain the exact amounts in digits and no other numbers (`agents/spoken.py`); two failed tries means no proposal.
- No publish without a stored cost floor.

`app/deps.py` registers Darpan, Kahani, Mol and Bazaar; Bazaar calls Pehchaan on publish.

The LLM never produces a number that ends up in a proposal, floor, band or capacity: it extracts inputs (hours, rupees, counts) as strings, the agent validates them into `Decimal`, and code computes.

## 4. Prompts

All prompts live in `app/agents/prompts/` as module constants with a header comment of the contract they implement. Replies always in the artisan's `locale`; never assume Hindi. Prompts instruct: ≤ 3 sentences, read-aloud friendly, amounts written in digits (so they can be checked), never promise anything the proposal does not contain.

## 5. Observability

Every service call and agent step logs `{turn_id, artisan_id, step, latency_ms, provider, ok}` as JSON (no transcripts, no phone numbers in logs). The admin console reads `agent_events`.

## 6. Test rules

Tests for services use `httpx.MockTransport`. Coordinator tests use fakes from `tests/fakes.py` (not importable from `app/`). Guardrail integration tests (hash mismatch, NA before HAAN, unclear re-read, stage moves without approval impossible) must exist before any agent is accepted.
