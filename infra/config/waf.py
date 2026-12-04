import ipaddress
from dataclasses import dataclass
from typing import Literal, get_args

OriginVerifyMode = Literal["off", "insert", "enforce"]
RulesAction = Literal["count", "block"]
WAF_MIN_RATE_LIMIT = 10
WAF_RATE_WINDOWS = (60, 120, 300, 600)


def _require_cidrs(cidrs: tuple[str, ...], version: int) -> None:
    for cidr in cidrs:
        if "/" not in cidr:
            raise ValueError(f"{cidr!r}: WAF needs CIDR notation, e.g. 203.0.113.7/32")
        if ipaddress.ip_network(cidr, strict=True).version != version:
            raise ValueError(f"{cidr!r} is not IPv{version}")


@dataclass(frozen=True)
class WafConfig:
    enabled: bool
    origin_verify: OriginVerifyMode
    rules_action: RulesAction
    rate_limit: int
    rate_window_sec: int
    blocked_ipv4: tuple[str, ...] = ()
    blocked_ipv6: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.origin_verify not in get_args(OriginVerifyMode):
            raise ValueError(f"invalid origin_verify mode {self.origin_verify!r}")

        if self.rules_action not in get_args(RulesAction):
            raise ValueError(f"invalid rules_action {self.rules_action!r}")

        if self.origin_verify != "off" and not self.enabled:
            raise ValueError("origin_verify needs the web ACL: set enabled=True")

        if self.rate_limit < WAF_MIN_RATE_LIMIT:
            raise ValueError(f"WAF rate limit must be at least {WAF_MIN_RATE_LIMIT}")

        if self.rate_window_sec not in WAF_RATE_WINDOWS:
            raise ValueError(f"WAF rate window must be one of {WAF_RATE_WINDOWS} seconds")

        _require_cidrs(self.blocked_ipv4, 4)
        _require_cidrs(self.blocked_ipv6, 6)
