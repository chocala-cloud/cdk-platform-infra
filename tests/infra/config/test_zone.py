import dataclasses
import re

import pytest

from tests.support.factory.config import (
    TEST_GOOGLE_SITE_VERIFICATION,
    TEST_PARENT_ZONE_NAME,
    TEST_ZONE_ID,
    TEST_ZONE_NAME,
    create_delegation,
    create_zone,
)

pytestmark = pytest.mark.infra


def test_zone_is_immutable() -> None:
    zone = create_zone()

    with pytest.raises(dataclasses.FrozenInstanceError):
        zone.zone_id = "Z0OTHERZONE0001"  # type: ignore[misc]  # asserting frozen


def test_zone_keeps_its_values() -> None:
    zone = create_zone()

    assert zone.zone_id == TEST_ZONE_ID
    assert zone.zone_name == TEST_ZONE_NAME


@pytest.mark.parametrize("zone_id", ["", "PLACEHOLDER", "z0lowercase", "/hostedzone/Z0TESTZONE00001"])
def test_zone_rejects_invalid_ids(zone_id: str) -> None:
    with pytest.raises(ValueError, match="hosted zone id"):
        create_zone(zone_id=zone_id)


def test_zone_rejects_an_invalid_name() -> None:
    with pytest.raises(ValueError, match=re.escape("domain name 'Example.com'")):
        create_zone(zone_name="Example.com")


def test_zone_has_no_delegations_by_default() -> None:
    assert create_zone().delegations == ()


@pytest.mark.parametrize("delegated", ["dev.other.com", "devexample.com", "example.com"])
def test_delegation_must_be_a_strict_subdomain(delegated: str) -> None:
    with pytest.raises(ValueError, match="not a subdomain"):
        create_zone(
            zone_name=TEST_PARENT_ZONE_NAME,
            delegations=(create_delegation(zone_name=delegated),),
        )


def test_zone_has_no_google_site_verification_by_default() -> None:
    assert create_zone().google_site_verification is None


def test_zone_keeps_its_google_site_verification() -> None:
    zone = create_zone(google_site_verification=TEST_GOOGLE_SITE_VERIFICATION)

    assert zone.google_site_verification == "google-site-verification=Test_token-0123456789"


@pytest.mark.parametrize(
    "value",
    [
        "",
        "Test_token-0123456789",
        "google-site-verification=",
        "Google-site-verification=Test_token-0123456789",
        '"google-site-verification=Test_token-0123456789"',
        "google-site-verification=Test token",
        "google-site-verification=Test_token-0123456789\n",
        "v=spf1 -all",
    ],
    ids=["empty", "token-only", "prefix-only", "capitalised", "quoted", "space", "trailing-newline", "other-txt"],
)
def test_zone_rejects_an_invalid_google_site_verification(value: str) -> None:
    with pytest.raises(ValueError, match="invalid Google site verification"):
        create_zone(google_site_verification=value)
