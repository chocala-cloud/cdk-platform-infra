import re

import pytest

from infra.config.domain import validate_domain

pytestmark = pytest.mark.infra


@pytest.mark.parametrize(
    "name", ["example.com", "dev.example.com", "ns-2008.awsdns-59.co.uk", "a1-b2.example.org"]
)
def test_domain_accepts_lowercase_names_without_trailing_dot(name: str) -> None:
    validate_domain(name)  # raises ValueError on an invalid name


@pytest.mark.parametrize(
    "name",
    ["", "example", "Example.com", "example.com.", "-example.com", "example-.com", "example.c0m"],
    ids=[
        "empty",
        "no-tld",
        "uppercase",
        "trailing-dot",
        "leading-hyphen",
        "trailing-hyphen",
        "digit-tld",
    ],
)
def test_domain_rejects_names_that_are_not_lowercase_fqdns(name: str) -> None:
    with pytest.raises(ValueError, match=re.escape(f"invalid domain name {name!r}")):
        validate_domain(name)
