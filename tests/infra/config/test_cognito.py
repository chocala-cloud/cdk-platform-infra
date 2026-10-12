import dataclasses
import re

import pytest

from infra.config.cognito import COGNITO_PREFIX_MAX_LENGTH
from tests.support.factory.config import TEST_PREFIX_DOMAIN, create_cognito

pytestmark = pytest.mark.infra


def test_cognito_is_immutable() -> None:
    cognito = create_cognito()

    with pytest.raises(dataclasses.FrozenInstanceError):
        cognito.prefix_domain = "other-prefix"  # type: ignore[misc]  # asserting frozen


def test_cognito_keeps_its_values() -> None:
    cognito = create_cognito(ses_email_enabled=True, email_otp_enabled=True)

    assert cognito.prefix_domain == TEST_PREFIX_DOMAIN
    assert (cognito.ses_email_enabled, cognito.email_otp_enabled) == (True, True)


def test_prefix_domain_accepts_the_maximum_length() -> None:
    prefix = "a" * COGNITO_PREFIX_MAX_LENGTH

    assert create_cognito(prefix_domain=prefix).prefix_domain == prefix


def test_prefix_domain_rejects_one_more_than_the_maximum_length() -> None:
    prefix = "a" * (COGNITO_PREFIX_MAX_LENGTH + 1)

    with pytest.raises(
        ValueError,
        match=rf"^Cognito prefix domain '{prefix}' is longer than 63 characters$",
    ):
        create_cognito(prefix_domain=prefix)


@pytest.mark.parametrize(
    "prefix",
    ["", "Chocala-dev", "chocala_dev", "-chocala", "chocala-", "chocala.dev"],
    ids=["empty", "uppercase", "underscore", "leading-hyphen", "trailing-hyphen", "dot"],
)
def test_prefix_domain_rejects_what_is_not_a_lowercase_dns_label(prefix: str) -> None:
    with pytest.raises(
        ValueError,
        match=rf"^Cognito prefix domain {re.escape(repr(prefix))} is not a lowercase DNS label$",
    ):
        create_cognito(prefix_domain=prefix)


@pytest.mark.parametrize("prefix", ["my-aws-login", "amazon-shop", "cognito-dev"])
def test_prefix_domain_rejects_reserved_words(prefix: str) -> None:
    with pytest.raises(
        ValueError,
        match=rf"^Cognito prefix domain '{prefix}' contains aws, amazon or cognito$",
    ):
        create_cognito(prefix_domain=prefix)


def test_email_otp_needs_ses_email() -> None:
    with pytest.raises(
        ValueError,
        match=r"^email_otp_enabled needs ses_email_enabled: Cognito sends OTP only through SES$",
    ):
        create_cognito(ses_email_enabled=False, email_otp_enabled=True)


def test_ses_email_can_be_enabled_without_email_otp() -> None:
    cognito = create_cognito(ses_email_enabled=True, email_otp_enabled=False)

    assert (cognito.ses_email_enabled, cognito.email_otp_enabled) == (True, False)


def test_cognito_keeps_its_custom_domain_values() -> None:
    cognito = create_cognito(custom_domain_enabled=True, auth_subdomain="login")

    assert (cognito.custom_domain_enabled, cognito.auth_subdomain) == (True, "login")


@pytest.mark.parametrize(
    "subdomain",
    ["", "Auth", "auth.login", "-auth", "auth_login"],
    ids=["empty", "uppercase", "two-labels", "leading-hyphen", "underscore"],
)
def test_auth_subdomain_rejects_what_is_not_a_lowercase_dns_label(subdomain: str) -> None:
    with pytest.raises(
        ValueError,
        match=rf"^auth subdomain {re.escape(repr(subdomain))} is not a lowercase DNS label$",
    ):
        create_cognito(custom_domain_enabled=True, auth_subdomain=subdomain)
