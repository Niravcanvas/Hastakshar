# OTP delivery

Hastakshar generates its own 6-digit verification code (`app/services/otp/codes.py`), binds it to `challenge_id` via HMAC-SHA256 (`JWT_SECRET`), and delivers that code through an `OTPProvider` selected by `OTP_PROVIDER`.

## Providers

### Demo (`OTP_PROVIDER=""` or `demo`)
- Only allowed when `APP_ENV` is `development` or `test` and `DEMO_MODE=true` with a non-empty `DEMO_OTP`.
- Forbidden when `APP_ENV=production` (`DemoModeOTP` and `validate_settings` both reject it).
- Marks `mock: true` in `POST /api/v1/auth/otp/request`.

### Twilio (`OTP_PROVIDER=twilio`)
Uses Twilio's Programmable SMS Messages API (`POST https://api.twilio.com/2010-04-01/Accounts/{TWILIO_ACCOUNT_SID}/Messages.json`) with HTTP Basic Auth.

Required environment variables:
- `OTP_PROVIDER=twilio`
- `TWILIO_ACCOUNT_SID`
- `TWILIO_AUTH_TOKEN`
- `TWILIO_FROM_NUMBER` (E.164 sender number)

Missing any required variable raises `OTPUnavailable` (HTTP `503 upstream_unavailable`); it never falls back to `DemoModeOTP`.

### MSG91 (`OTP_PROVIDER=msg91`)
Uses MSG91's Flow v5 API (`POST https://control.msg91.com/api/v5/flow/`) with `authkey` header.

Required environment variables:
- `OTP_PROVIDER=msg91`
- `MSG91_AUTH_KEY`
- `MSG91_TEMPLATE_ID`

Optional:
- `MSG91_SENDER_ID` (if not bound on the template; unverified whether MSG91 requires `sender` in the Flow payload when already set on the DLT template)

Missing `MSG91_AUTH_KEY` or `MSG91_TEMPLATE_ID` raises `OTPUnavailable` (HTTP `503 upstream_unavailable`); it never falls back to `DemoModeOTP`.

> **Unverified provider detail:** `MSG91OTP` sends the code in recipient field `var1` (`##var1##` placeholder). If your DLT/MSG91 template uses a different variable name (such as `OTP`), update the recipient payload key to match your approved template.

## Indian SMS and DLT registration

Sending domestic transactional/OTP SMS to Indian (`+91`) numbers requires TRAI **DLT (Distributed Ledger Technology)** registration before carriers will deliver messages:
1. Register your **Entity (Principal Entity ID)** on an Indian telecom DLT portal (e.g., Jio, Airtel, Vodafone Idea, BSNL).
2. Register your **Sender ID / Header** (typically 6-character alphabetic header for transactional/service-implicit OTP traffic).
3. Register and get approval for the exact **OTP message template** (with variable placeholders for the code).
4. Map the approved Entity ID, Sender ID, and Template ID in your SMS provider (MSG91 or Twilio India DLT settings).

> **Note:** Exact DLT parameter names in Twilio's Messages API (if using Twilio for domestic Indian routes instead of international routes) are not wired here; verify Twilio's current India DLT requirements before using Twilio for `+91` domestic delivery.

## Privacy and logging

- `TwilioOTP`, `MSG91OTP`, and `DemoModeOTP` never log the OTP code or the full phone number.
- Structured service logs (`app.services._http.log_service_call`) record only `provider`, `step`, `latency_ms`, `ok`, `status_code`, and `attempt`.
