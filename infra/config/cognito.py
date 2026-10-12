import re
from dataclasses import dataclass

COGNITO_PREFIX_MAX_LENGTH = 63

_EXPRESSION_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?")
_COGNITO_RESERVED_WORDS = ("aws", "amazon", "cognito")


@dataclass(frozen=True)
class CognitoConfig:
    prefix_domain: str
    custom_domain_enabled: bool
    ses_email_enabled: bool
    email_otp_enabled: bool
    auth_subdomain: str = "auth"

    def __post_init__(self) -> None:
        if len(self.prefix_domain) > COGNITO_PREFIX_MAX_LENGTH:
            raise ValueError(
                f"Cognito prefix domain {self.prefix_domain!r} is longer than "
                f"{COGNITO_PREFIX_MAX_LENGTH} characters"
            )
        if not _EXPRESSION_LABEL.fullmatch(self.prefix_domain):
            raise ValueError(
                f"Cognito prefix domain {self.prefix_domain!r} is not a lowercase DNS label"
            )
        if any(word in self.prefix_domain for word in _COGNITO_RESERVED_WORDS):
            raise ValueError(
                f"Cognito prefix domain {self.prefix_domain!r} contains aws, amazon or cognito"
            )
        if self.email_otp_enabled and not self.ses_email_enabled:
            raise ValueError(
                "email_otp_enabled needs ses_email_enabled: Cognito sends OTP only through SES"
            )
        if not _EXPRESSION_LABEL.fullmatch(self.auth_subdomain):
            raise ValueError(f"auth subdomain {self.auth_subdomain!r} is not a lowercase DNS label")
