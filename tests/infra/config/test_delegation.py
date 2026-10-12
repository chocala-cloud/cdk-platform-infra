import dataclasses
import re

import pytest

from tests.support.factory.config import TEST_NAME_SERVERS, TEST_ZONE_NAME, create_delegation

pytestmark = pytest.mark.infra


def test_delegation_is_immutable() -> None:
    delegation = create_delegation()

    with pytest.raises(dataclasses.FrozenInstanceError):
        delegation.zone_name = "other.example.com"  # type: ignore[misc]  # asserting frozen


def test_delegation_keeps_its_values() -> None:
    delegation = create_delegation()

    assert delegation.zone_name == TEST_ZONE_NAME
    assert delegation.name_servers == TEST_NAME_SERVERS


@pytest.mark.parametrize(
    "name_servers",
    [TEST_NAME_SERVERS[:3], (*TEST_NAME_SERVERS, "ns-5.awsdns-05.org")],
    ids=["three", "five"],
)
def test_delegation_requires_exactly_four_name_servers(name_servers: tuple[str, ...]) -> None:
    with pytest.raises(ValueError, match="a Route 53 zone has exactly 4 name servers"):
        create_delegation(name_servers=name_servers)


def test_delegation_accepts_name_servers_pasted_with_trailing_dot() -> None:
    pasted = tuple(f"{ns}." for ns in TEST_NAME_SERVERS)

    assert create_delegation(name_servers=pasted).name_servers == pasted


def test_delegation_rejects_an_invalid_zone_name() -> None:
    with pytest.raises(ValueError, match=re.escape("domain name 'Dev.Example.com'")):
        create_delegation(zone_name="Dev.Example.com")


def test_delegation_rejects_an_invalid_name_server() -> None:
    with pytest.raises(ValueError, match=re.escape("domain name 'NS-4.awsdns-04.net'")):
        create_delegation(name_servers=(*TEST_NAME_SERVERS[:3], "NS-4.awsdns-04.net"))
