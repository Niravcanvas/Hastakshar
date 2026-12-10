from __future__ import annotations


class ServiceError(Exception):
    """Base error for external service integrations."""


class LLMUnavailable(ServiceError):
    """Raised when the LLM provider is unconfigured, timed out, or failed."""


class LLMInvalidOutput(ServiceError):
    """Raised when the LLM output is invalid JSON or fails schema validation."""


class SpeechUnavailable(ServiceError):
    """Raised when an STT or TTS provider is unconfigured or unavailable."""


class StorageError(ServiceError):
    """Raised when storage validation or S3 operations fail."""


class OTPUnavailable(ServiceError):
    """Raised when the OTP provider cannot operate or is forbidden."""


class PaymentUnavailable(ServiceError):
    """Raised when the payment gateway is unconfigured or unavailable."""


class PaymentConfigError(ServiceError):
    """Raised when payment configuration violates test-mode-only guardrails."""


class WhatsAppUnavailable(ServiceError):
    """Raised when WhatsApp Cloud API is unconfigured or unavailable."""


class WhatsAppMediaError(ServiceError):
    """Raised when WhatsApp media validation or download fails."""
