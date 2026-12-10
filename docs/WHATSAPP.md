# WhatsApp Cloud API setup and webhook behaviour

> **Test status:** Nothing in this integration has been run against live Meta servers. All tests use `httpx.MockTransport` against Meta Cloud API v21.0 payloads. Items marked `[UNVERIFIED]` reflect Meta Developer Console UI steps or live Graph API edge cases not verified against a live Meta Business account here.

## Environment variables

All four variables live in `.env` (empty by default in `.env.example`). If any variable is empty, both `GET /webhooks/whatsapp` and `POST /webhooks/whatsapp` return `503 upstream_unavailable`.

| Variable | Purpose |
| --- | --- |
| `WHATSAPP_VERIFY_TOKEN` | Secret string you choose; Meta sends it in `hub.verify_token` during the `GET /webhooks/whatsapp` webhook handshake. |
| `WHATSAPP_APP_SECRET` | Meta App Secret used to verify `X-Hub-Signature-256` (`HMAC-SHA256` over raw request bytes) on every `POST /webhooks/whatsapp`. |
| `WHATSAPP_ACCESS_TOKEN` | Bearer token for Meta Graph API calls (sending text replies and fetching media URLs/bytes). |
| `WHATSAPP_PHONE_NUMBER_ID` | Numeric Phone Number ID for the WhatsApp Business sender number (`POST /{phone_number_id}/messages`). |

## What the owner must create in Meta's console

1. **Meta App (`[UNVERIFIED]` exact current UI labels):**
   - In the Meta for Developers dashboard, create a **Business** app and add the **WhatsApp** product.
   - From **App Settings → Basic**, copy the **App Secret** into `WHATSAPP_APP_SECRET`.
2. **WhatsApp Phone Number & Permanent Token (`[UNVERIFIED]` exact Business Manager navigation):**
   - Under **WhatsApp → API Setup**, link/verify a business phone number (or use the sandbox test number during testing) and copy its **Phone Number ID** into `WHATSAPP_PHONE_NUMBER_ID`.
   - For anything beyond temporary 24-hour testing, create a **System User** in Meta Business Settings, assign the WhatsApp Business Account asset, and generate a permanent token with `whatsapp_business_messaging` (`[UNVERIFIED]` whether `whatsapp_business_management` is also needed for media reads) into `WHATSAPP_ACCESS_TOKEN`.
3. **Webhook registration (`[UNVERIFIED]` exact callback verification flow on live Meta):**
   - Generate a random string for `WHATSAPP_VERIFY_TOKEN` and deploy the API behind HTTPS at a public URL.
   - Under **WhatsApp → Configuration → Webhook**, set:
     - **Callback URL:** `https://<your-api-domain>/webhooks/whatsapp`
     - **Verify token:** the value of `WHATSAPP_VERIFY_TOKEN`
   - Click **Verify and Save** (triggers `GET /webhooks/whatsapp`), then subscribe to the **`messages`** webhook field.

## Runtime behaviour and guardrails

- **Onboarded artisans only:** Incoming sender phone numbers are normalized to E.164 (`+<digits>`) and matched against `artisans.phone`. Unknown or non-onboarded senders receive one rate-limited reply (`1` per `600s` per hashed phone) asking them to sign up on the web app; no artisan row is created and no LLM/STT/TTS model is called.
- **Idempotency under redelivery:** `whatsapp_inbound_messages` claims each `message_id` atomically (`INSERT ... ON CONFLICT DO NOTHING`) before processing, including concurrent webhook deliveries.
- **Voice media safety:** Audio attachments look up the media URL via Graph API `v21.0`, reject any non-HTTPS URL or non-Meta host (no IP literals, only `fbsbx.com`, `fbcdn.net`, `facebook.com`, `whatsapp.net`, `whatsapp.com` subdomains), and stream with a hard `MAX_AUDIO_BYTES` cap before passing audio to STT.
- **Unheard-proposal rule:** A `HAAN`/`NA` from WhatsApp can decide a pending proposal only when `(artisan_id, proposal_id, payload_hash)` already exists in `whatsapp_proposal_deliveries`. If a proposal was created in the web app (or failed to send earlier), WhatsApp sends the proposal summary and asks again without calling the approval classifier; delivery is recorded only after the Graph API `send_text` call succeeds. Approvals from WhatsApp record `channel = "whatsapp"`. The reply must also have been sent after the summary reached the chat (Meta's message `timestamp`); a reply typed earlier, or one with no timestamp, is asked again.
- **Privacy in logs:** Phone numbers, message text, and WhatsApp tokens/secrets are never logged.

## Known gaps

- A message is claimed before it is processed. If processing or sending then fails, Meta's retry is treated as a duplicate and the message is dropped, along with later messages in the same batch until that retry. Nothing is approved in that case; the artisan has to send it again.
- A summary counts as delivered once the Graph API accepts it. Delivery and read receipts are not checked.
