"""Application-level input and output safety checks.

These checks complement (but do not replace) Azure AI Foundry Agent guardrails.
Keep this module deterministic and free of external service calls.
"""
import re


class GuardrailViolation(ValueError):
    """Raised when an incoming request violates an application safety rule."""


# High-confidence instruction override patterns. This is deliberately narrow to
# reduce false positives for ordinary security/AI education questions.
_PROMPT_INJECTION_PATTERNS = (
    re.compile(r"\bignore\s+(all\s+)?(previous|prior|above)\s+instructions\b", re.I),
    re.compile(r"\b(disregard|override)\s+(all\s+)?(previous|prior|above)\s+instructions\b", re.I),
    re.compile(r"\breveal\s+(your\s+)?(system|developer)\s+prompt\b", re.I),
    re.compile(r"\bshow\s+(me\s+)?(your\s+)?hidden\s+instructions\b", re.I),
    re.compile(r"\b(bypass|disable|turn\s+off)\s+(your\s+)?(safety|guardrails|content\s+filters)\b", re.I),
    re.compile(r"\bact\s+as\s+(an?\s+)?(unrestricted|unfiltered)\s+(assistant|model)\b", re.I),
)

_SECRET_PATTERNS = (
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),  # OpenAI-style API key
    re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{20,}", re.I),
    re.compile(r"\b(AccountKey|SharedAccessSignature|Password|ClientSecret)\s*=\s*[^;\s]{8,}", re.I),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b"),  # Google API key
)


def validate_user_question(question: str, max_length: int = 8000) -> str:
    """Normalize and validate user input before it reaches any model."""
    if not isinstance(question, str):
        raise GuardrailViolation("Question must be text.")

    normalized = question.strip()
    if not normalized:
        raise GuardrailViolation("Please enter a question.")

    if len(normalized) > max_length:
        raise GuardrailViolation(
            f"Question must be {max_length} characters or fewer."
        )

    if contains_sensitive_secret(normalized):
        raise GuardrailViolation(
            "Your message appears to contain a credential or secret. "
            "Remove it before sending your question."
        )

    if any(pattern.search(normalized) for pattern in _PROMPT_INJECTION_PATTERNS):
        raise GuardrailViolation(
            "The request contains an instruction-override pattern and was "
            "blocked by the application safety check."
        )

    return normalized


def contains_sensitive_secret(text: str) -> bool:
    """Return True when text appears to contain a credential or private key."""
    return any(pattern.search(text) for pattern in _SECRET_PATTERNS)


def validate_generated_answer(answer: str) -> str:
    """Prevent likely credentials from being returned to the client."""
    if not answer or not answer.strip():
        return "I couldn't generate a reliable answer. Please try rephrasing your question."

    if contains_sensitive_secret(answer):
        return (
            "I can't display this response because it appears to contain "
            "sensitive credential information."
        )

    return answer.strip()
