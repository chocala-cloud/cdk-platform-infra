import dataclasses

import pytest

from infra.config.waf import OriginVerifyMode, RulesAction
from tests.support.factory.config import create_waf

pytestmark = pytest.mark.infra


def test_waf_is_immutable() -> None:
    waf = create_waf()

    with pytest.raises(dataclasses.FrozenInstanceError):
        waf.enabled = True  # type: ignore[misc]  # asserting frozen


def test_waf_rejects_rate_limit_below_aws_minimum() -> None:
    with pytest.raises(ValueError, match="rate limit must be at least 10"):
        create_waf(rate_limit=9)


def test_waf_accepts_the_aws_minimum_rate_limit() -> None:
    assert create_waf(rate_limit=10).rate_limit == 10


def test_waf_rejects_an_unsupported_rate_window() -> None:
    with pytest.raises(ValueError, match="rate window must be one of"):
        create_waf(rate_window_sec=90)


@pytest.mark.parametrize("window", [60, 120, 300, 600])
def test_waf_accepts_every_aws_rate_window(window: int) -> None:
    assert create_waf(rate_window_sec=window).rate_window_sec == window


@pytest.mark.parametrize(
    ("ipv4", "ipv6", "message"),
    [
        (("203.0.113.7",), (), "CIDR notation"),
        (("203.0.113.7/24",), (), "host bits"),
        (("2001:db8::/32",), (), "not IPv4"),
        ((), ("203.0.113.0/24",), "not IPv6"),
        (("not-an-ip/32",), (), "does not appear"),
    ],
    ids=["no-prefix", "host-bits", "ipv6-as-ipv4", "ipv4-as-ipv6", "not-an-address"],
)
def test_waf_rejects_invalid_cidrs(ipv4: tuple[str, ...], ipv6: tuple[str, ...], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        create_waf(enabled=True, blocked_ipv4=ipv4, blocked_ipv6=ipv6)


def test_waf_accepts_valid_cidrs() -> None:
    waf = create_waf(
        enabled=True,
        blocked_ipv4=("203.0.113.0/24", "198.51.100.7/32"),
        blocked_ipv6=("2001:db8::/32",),
    )

    assert waf.blocked_ipv4 == ("203.0.113.0/24", "198.51.100.7/32")
    assert waf.blocked_ipv6 == ("2001:db8::/32",)


@pytest.mark.parametrize("mode", ["insert", "enforce"])
def test_origin_verify_needs_the_web_acl(mode: OriginVerifyMode) -> None:
    with pytest.raises(ValueError, match=r"^origin_verify needs the web ACL: set enabled=True$"):
        create_waf(enabled=False, origin_verify=mode)


def test_waf_rejects_an_unknown_origin_verify_mode() -> None:
    with pytest.raises(ValueError, match="origin_verify mode"):
        create_waf(
            enabled=True,
            origin_verify="on",  # type: ignore[arg-type]  # asserting the runtime check
        )


@pytest.mark.parametrize("action", ["count", "block"])
def test_waf_accepts_both_rules_actions(action: RulesAction) -> None:
    assert create_waf(rules_action=action).rules_action == action


def test_waf_rejects_an_unknown_rules_action() -> None:
    with pytest.raises(ValueError, match=r"^invalid rules_action 'allow'$"):
        create_waf(
            rules_action="allow",  # type: ignore[arg-type]  # asserting the runtime check
        )
