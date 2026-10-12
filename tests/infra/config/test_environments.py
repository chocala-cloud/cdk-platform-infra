import dataclasses

import pytest

from infra.config.environments import (
    Delegation,
    OriginVerifyMode,
    WafConfig,
    ZoneConfig,
    environments,
)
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


def test_slug_must_be_the_lowercase_name() -> None:
    with pytest.raises(ValueError, match="env_slug 'development' must be 'production'"):
        create_config(env="PRODUCTION", env_slug="development")


def test_termination_protection_is_derived_from_the_name() -> None:
    assert (
        create_config(
            env="PRODUCTION", env_slug="production", zone_name="example.com"
        ).termination_protection
        is True
    )
    assert (
        create_config(
            env="DEVELOPMENT", env_slug="development", zone_name="example.com"
        ).termination_protection
        is False
    )


# --- environments (the real values) ---


def test_environments_are_keyed_by_name_with_their_slug() -> None:
    assert set(environments) == {"DEVELOPMENT", "PRODUCTION"}
    for key, config in environments.items():
        assert config.env == key
        assert config.env_slug == key.lower()


def test_accounts_and_regions() -> None:
    assert environments["DEVELOPMENT"].account == "068889454979"
    assert environments["PRODUCTION"].account == "792289066708"
    assert {config.region for config in environments.values()} == {"eu-west-1"}


def test_zones() -> None:
    assert environments["DEVELOPMENT"].zone.zone_name == "dev.chocala.cloud"
    assert environments["PRODUCTION"].zone.zone_name == "chocala.cloud"


def test_prod_delegates_exactly_the_dev_zone() -> None:
    delegations = environments["PRODUCTION"].zone.delegations
    assert [d.zone_name for d in delegations] == [environments["DEVELOPMENT"].zone.zone_name]


def test_dev_delegates_nothing() -> None:
    assert environments["DEVELOPMENT"].zone.delegations == ()


# --- WafConfig ---


def test_waf_rejects_rate_limit_below_aws_minimum() -> None:
    with pytest.raises(ValueError, match="rate limit"):
        WafConfig(enabled=True, origin_verify="off", rate_limit=9, rate_window_sec=300)


def test_waf_rejects_an_unsupported_rate_window() -> None:
    with pytest.raises(ValueError, match="rate window must be one of"):
        WafConfig(enabled=True, origin_verify="off", rate_limit=1000, rate_window_sec=90)


@pytest.mark.parametrize(
    ("ipv4", "ipv6", "message"),
    [
        (("203.0.113.7",), (), "CIDR notation"),
        (("203.0.113.7/24",), (), "host bits"),
        (("2001:db8::/32",), (), "not IPv4"),
        ((), ("203.0.113.0/24",), "not IPv6"),
        (("not-an-ip/32",), (), "does not appear"),
    ],
)
def test_waf_rejects_invalid_cidrs(
    ipv4: tuple[str, ...], ipv6: tuple[str, ...], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        WafConfig(
            enabled=True,
            origin_verify="off",
            rate_limit=300,
            rate_window_sec=60,
            blocked_ipv4=ipv4,
            blocked_ipv6=ipv6,
        )


def test_waf_accepts_valid_cidrs() -> None:
    waf = WafConfig(
        enabled=True,
        origin_verify="insert",
        rate_limit=300,
        rate_window_sec=60,
        blocked_ipv4=("203.0.113.0/24", "198.51.100.7/32"),
        blocked_ipv6=("2001:db8::/32",),
    )
    assert waf.blocked_ipv4 == ("203.0.113.0/24", "198.51.100.7/32")


@pytest.mark.parametrize("mode", ["insert", "enforce"])
def test_origin_verify_needs_the_web_acl(mode: OriginVerifyMode) -> None:
    with pytest.raises(ValueError, match="needs the web ACL"):
        WafConfig(enabled=False, origin_verify=mode, rate_limit=300, rate_window_sec=60)


def test_waf_rejects_an_unknown_origin_verify_mode() -> None:
    with pytest.raises(ValueError, match="origin_verify mode"):
        WafConfig(
            enabled=True,
            origin_verify="on",  # type: ignore[arg-type]  # asserting the runtime check
            rate_limit=300,
            rate_window_sec=60,
        )


def test_waf_starts_disabled_everywhere() -> None:
    for config in environments.values():
        assert (config.waf.enabled, config.waf.origin_verify) == (False, "off")


def test_waf_rate_limits() -> None:
    development = environments["DEVELOPMENT"].waf
    production = environments["PRODUCTION"].waf
    assert (development.rate_limit, development.rate_window_sec) == (300, 60)
    assert (production.rate_limit, production.rate_window_sec) == (600, 60)
