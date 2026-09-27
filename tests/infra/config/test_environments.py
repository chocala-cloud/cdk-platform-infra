import dataclasses

import pytest

from infra.config.environments import Delegation, ZoneConfig, environments
from tests.support.factory.config import TEST_NAME_SERVERS, TEST_ZONE_ID, create_config

pytestmark = pytest.mark.infra

# --- Delegation


def test_delegation_keeps_its_values() -> None:
    delegation = Delegation(zone_name="dev.example.com", name_servers=TEST_NAME_SERVERS)
    assert delegation.zone_name == "dev.example.com"
    assert delegation.name_servers == TEST_NAME_SERVERS


def test_delegation_is_immutable() -> None:
    delegation = Delegation(zone_name="dev.example.com", name_servers=TEST_NAME_SERVERS)
    with pytest.raises(dataclasses.FrozenInstanceError):
        delegation.zone_name = "other.example.com"  # type: ignore[misc]  # asserting frozen


def test_delegation_requires_four_name_servers() -> None:
    with pytest.raises(ValueError, match="a Route 53 zone has exactly 4 name servers"):
        Delegation(zone_name="dev.example.com", name_servers=TEST_NAME_SERVERS[:3])


def test_delegation_accepts_name_servers_pasted_with_trailing_dot() -> None:
    pasted = tuple(f"{ns}." for ns in TEST_NAME_SERVERS)
    assert Delegation(zone_name="dev.example.com", name_servers=pasted).name_servers == pasted


def test_delegation_rejects_an_invalid_zone_name() -> None:
    with pytest.raises(ValueError, match="domain name"):
        Delegation(zone_name="Dev.Example.com", name_servers=TEST_NAME_SERVERS)


@pytest.mark.parametrize(
    "zone_id", ["", "PLACEHOLDER", "z0lowercase", "/hostedzone/Z0TESTZONE00001"]
)
def test_zone_rejects_invalid_ids(zone_id: str) -> None:
    with pytest.raises(ValueError, match="hosted zone id"):
        ZoneConfig(zone_id=zone_id, zone_name="example.com")


@pytest.mark.parametrize("zone_name", ["", "example", "Example.com", "example.com."])
def test_zone_rejects_invalid_names(zone_name: str) -> None:
    with pytest.raises(ValueError, match="domain name"):
        ZoneConfig(zone_id=TEST_ZONE_ID, zone_name=zone_name)


def test_zone_has_no_delegations_by_default() -> None:
    assert ZoneConfig(zone_id=TEST_ZONE_ID, zone_name="example.com").delegations == ()


@pytest.mark.parametrize("delegated", ["dev.other.com", "devexample.com", "example.com"])
def test_delegation_must_be_a_strict_subdomain(delegated: str) -> None:
    with pytest.raises(ValueError, match="not a subdomain"):
        ZoneConfig(
            zone_id=TEST_ZONE_ID,
            zone_name="example.com",
            delegations=(Delegation(zone_name=delegated, name_servers=TEST_NAME_SERVERS),),
        )


def test_termination_protection_is_derived_from_the_name() -> None:
    assert create_config(env_name="prod", zone_name="example.com").termination_protection is True
    assert create_config(env_name="dev").termination_protection is False


# --- environments (the real values) ---


def test_environments_are_dev_and_prod_keyed_by_name() -> None:
    assert set(environments) == {"dev", "prod"}
    for key, config in environments.items():
        assert config.env_name == key


def test_accounts_and_regions() -> None:
    assert environments["dev"].account == "068889454979"
    assert environments["prod"].account == "792289066708"
    assert {config.region for config in environments.values()} == {"eu-west-1"}


def test_zones() -> None:
    assert environments["dev"].zone.zone_name == "dev.chocala.cloud"
    assert environments["prod"].zone.zone_name == "chocala.cloud"


def test_prod_delegates_exactly_the_dev_zone() -> None:
    delegations = environments["prod"].zone.delegations
    assert [d.zone_name for d in delegations] == [environments["dev"].zone.zone_name]


def test_dev_delegates_nothing() -> None:
    assert environments["dev"].zone.delegations == ()
