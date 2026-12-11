from __future__ import annotations

import base64
import hashlib
import hmac
from dataclasses import dataclass
from typing import Any

import httpx

from app.config import Settings
from app.services._http import post_with_retries
from app.services.errors import PaymentConfigError, PaymentUnavailable

_RAZORPAY_API_BASE = "https://api.razorpay.com"
_TEST_KEY_PREFIX = "rzp_test_"


@dataclass(frozen=True, slots=True)
class RazorpayOrder:
    """Test-mode Razorpay order returned by POST /v1/orders."""

    id: str
    amount_paise: int
    currency: str
    key_id: str


@dataclass(frozen=True, slots=True)
class RazorpayRefund:
    """Test-mode Razorpay refund returned by POST /v1/payments/{id}/refund."""

    id: str
    payment_id: str
    amount_paise: int
    currency: str
    status: str


def validate_razorpay_keys(
    settings: Settings,
    *,
    require_checkout_keys: bool = True,
    require_webhook_secret: bool = False,
) -> tuple[str, str, str]:
    """Validate Razorpay test-mode keys and return (key_id, key_secret, webhook_secret)."""
    key_id = str(getattr(settings, "razorpay_key_id", "") or "").strip()
    key_secret = str(getattr(settings, "razorpay_key_secret", "") or "").strip()
    webhook_secret = str(getattr(settings, "razorpay_webhook_secret", "") or "").strip()

    if key_id and not key_id.startswith(_TEST_KEY_PREFIX):
        raise PaymentConfigError(
            "Only Razorpay test-mode keys (rzp_test_) are permitted; live keys are refused"
        )

    if require_checkout_keys and (not key_id or not key_secret):
        raise PaymentUnavailable("Payments are not set up")

    if require_webhook_secret and not webhook_secret:
        raise PaymentUnavailable("Payments are not set up")

    return key_id, key_secret, webhook_secret


def verify_checkout_signature(
    *,
    order_id: str,
    payment_id: str,
    signature: str,
    key_secret: str,
) -> bool:
    """Constant-time verification of Razorpay checkout HMAC-SHA256(order_id|payment_id)."""
    clean_order = order_id.strip()
    clean_payment = payment_id.strip()
    clean_sig = signature.strip()
    clean_secret = key_secret.strip()
    if not clean_order or not clean_payment or not clean_sig or not clean_secret:
        return False
    message = f"{clean_order}|{clean_payment}".encode()
    expected = hmac.new(clean_secret.encode("utf-8"), message, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode("utf-8"), clean_sig.encode("utf-8"))


def verify_webhook_signature(
    *,
    raw_body: bytes,
    signature: str,
    webhook_secret: str,
) -> bool:
    """Constant-time verification of Razorpay webhook HMAC-SHA256(raw_body)."""
    clean_sig = signature.strip()
    clean_secret = webhook_secret.strip()
    if not raw_body or not clean_sig or not clean_secret:
        return False
    expected = hmac.new(clean_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode("utf-8"), clean_sig.encode("utf-8"))


class RazorpayClient:
    """Async Razorpay test-mode Orders client over httpx."""

    def __init__(
        self,
        settings: Settings,
        *,
        client: httpx.AsyncClient | None = None,
        base_url: str = _RAZORPAY_API_BASE,
    ) -> None:
        key_id, key_secret, _ = validate_razorpay_keys(settings, require_checkout_keys=True)
        self._key_id = key_id
        self._key_secret = key_secret
        self._client = client
        self._base_url = base_url.rstrip("/")

    @property
    def key_id(self) -> str:
        """Public test-mode Razorpay key identifier (rzp_test_*)."""
        return self._key_id

    async def create_order(
        self,
        *,
        amount_paise: int,
        currency: str = "INR",
        receipt: str,
        notes: dict[str, str] | None = None,
    ) -> RazorpayOrder:
        """Create a Razorpay order for the exact server-computed paise amount."""
        if isinstance(amount_paise, bool) or not isinstance(amount_paise, int) or amount_paise <= 0:
            raise ValueError("amount_paise must be a positive integer")
        if currency != "INR":
            raise ValueError("Only INR currency is supported")

        token = base64.b64encode(f"{self._key_id}:{self._key_secret}".encode()).decode(
            "ascii"
        )
        payload: dict[str, Any] = {
            "amount": amount_paise,
            "currency": currency,
            "receipt": receipt[:40],
        }
        if notes:
            payload["notes"] = notes

        response = await post_with_retries(
            url=f"{self._base_url}/v1/orders",
            provider="razorpay",
            step="razorpay.orders.create",
            error_cls=PaymentUnavailable,
            client=self._client,
            headers={
                "Authorization": f"Basic {token}",
                "Content-Type": "application/json",
            },
            json_body=payload,
        )
        try:
            data = response.json()
        except Exception as exc:
            raise PaymentUnavailable("Razorpay returned invalid JSON") from exc

        if not isinstance(data, dict):
            raise PaymentUnavailable("Razorpay returned unexpected order payload")

        order_id = str(data.get("id") or "").strip()
        resp_amount = data.get("amount")
        resp_currency = str(data.get("currency") or "").strip().upper()
        if (
            not order_id
            or isinstance(resp_amount, bool)
            or resp_amount != amount_paise
            or resp_currency != currency
        ):
            raise PaymentUnavailable("Razorpay order response did not match requested terms")

        return RazorpayOrder(
            id=order_id,
            amount_paise=amount_paise,
            currency=currency,
            key_id=self._key_id,
        )

    async def refund_payment(
        self,
        *,
        payment_id: str,
        amount_paise: int,
        notes: dict[str, str] | None = None,
    ) -> RazorpayRefund:
        """Issue a full refund for a captured Razorpay payment."""
        clean_payment_id = payment_id.strip()
        if not clean_payment_id:
            raise ValueError("payment_id must be non-empty")
        if isinstance(amount_paise, bool) or not isinstance(amount_paise, int) or amount_paise <= 0:
            raise ValueError("amount_paise must be a positive integer")

        token = base64.b64encode(f"{self._key_id}:{self._key_secret}".encode()).decode(
            "ascii"
        )
        payload: dict[str, Any] = {"amount": amount_paise}
        if notes:
            payload["notes"] = notes

        response = await post_with_retries(
            url=f"{self._base_url}/v1/payments/{clean_payment_id}/refund",
            provider="razorpay",
            step="razorpay.payments.refund",
            error_cls=PaymentUnavailable,
            client=self._client,
            headers={
                "Authorization": f"Basic {token}",
                "Content-Type": "application/json",
            },
            json_body=payload,
        )
        try:
            data = response.json()
        except Exception as exc:
            raise PaymentUnavailable("Razorpay returned invalid refund JSON") from exc

        if not isinstance(data, dict):
            raise PaymentUnavailable("Razorpay returned unexpected refund payload")

        refund_id = str(data.get("id") or "").strip()
        resp_amount = data.get("amount")
        resp_currency = str(data.get("currency") or "INR").strip().upper()
        resp_status = str(data.get("status") or "processed").strip()
        if (
            not refund_id
            or isinstance(resp_amount, bool)
            or resp_amount != amount_paise
        ):
            raise PaymentUnavailable("Razorpay refund response did not match requested terms")

        return RazorpayRefund(
            id=refund_id,
            payment_id=clean_payment_id,
            amount_paise=amount_paise,
            currency=resp_currency,
            status=resp_status,
        )
