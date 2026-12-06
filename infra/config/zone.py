import re
from dataclasses import dataclass

from infra.config.delegation import Delegation
from infra.config.domain import validate_domain

_EXPRESSION_ZONE_ID = re.compile(r"Z[A-Z0-9]+")
_EXPRESSION_GOOGLE_SITE_VERIFICATION = re.compile(r"google-site-verification=[A-Za-z0-9_-]+")


@dataclass(frozen=True)
class ZoneConfig:
    zone_id: str
    zone_name: str
    delegations: tuple[Delegation, ...] = ()
    google_site_verification: str | None = None

    def __post_init__(self) -> None:
        if not _EXPRESSION_ZONE_ID.fullmatch(self.zone_id):
            raise ValueError(f"invalid hosted zone id {self.zone_id!r}")
        validate_domain(self.zone_name)
        for delegation in self.delegations:
            if not delegation.zone_name.endswith(f".{self.zone_name}"):
                raise ValueError(f"{delegation.zone_name} is not a subdomain of {self.zone_name}")
        if self.google_site_verification is not None and not _EXPRESSION_GOOGLE_SITE_VERIFICATION.fullmatch(self.google_site_verification):
            raise ValueError(f"invalid Google site verification {self.google_site_verification!r}")
