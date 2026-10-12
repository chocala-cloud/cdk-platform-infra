import re
from dataclasses import dataclass
from typing import Literal

EnvironmentName = Literal["DEVELOPMENT", "PRODUCTION"]
EnvironmentSlug = Literal["development", "production"]

# Cloudfront certificates and web ACLs from us-east-1
GLOBAL_REGION = "us-east-1"

_EXPRESSION_ZONE_ID = re.compile(r"Z[A-Z0-9]+")
_EXPRESSION_DOMAIN = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}")

REGION = "eu-west-1"
DEV_ZONE_ID = "Z011999227V5UTW3U46BC"
PROD_ZONE_ID = "Z059870432GTA6FVRQ70J"
DEV_NAME_SERVERS = (
    "ns-175.awsdns-21.com",
    "ns-2008.awsdns-59.co.uk",
    "ns-717.awsdns-25.net",
    "ns-1161.awsdns-17.org",
)


def _require_domain(value: str) -> None:
    if not _EXPRESSION_DOMAIN.fullmatch(value):
        raise ValueError(f"invalid domain name {value!r}: lowercase, without trailing dot")


@dataclass(frozen=True)
class Delegation:
    zone_name: str
    name_servers: tuple[str, ...]

    def __post_init__(self) -> None:
        _require_domain(self.zone_name)
        if len(self.name_servers) != 4:
            raise ValueError(f"{self.zone_name}: a Route 53 zone has exactly 4 name servers")
        for name_server in self.name_servers:
            _require_domain(name_server.removesuffix("."))


@dataclass(frozen=True)
class ZoneConfig:
    zone_id: str
    zone_name: str
    delegations: tuple[Delegation, ...] = ()

    def __post_init__(self) -> None:
        if not _EXPRESSION_ZONE_ID.fullmatch(self.zone_id):
            raise ValueError(f"invalid hosted zone id {self.zone_id!r}")
        _require_domain(self.zone_name)
        for delegation in self.delegations:
            if not delegation.zone_name.endswith(f".{self.zone_name}"):
                raise ValueError(f"{delegation.zone_name} is not a subdomain of {self.zone_name}")


@dataclass(frozen=True)
class EnvironmentConfig:
    env: EnvironmentName
    env_slug: EnvironmentSlug
    account: str
    region: str
    zone: ZoneConfig

    def __post_init__(self) -> None:
        # The slug builds SSM paths, secret names and stack names: always the lowercase name
        if self.env_slug != self.env.lower():
            raise ValueError(f"env_slug {self.env_slug!r} must be {self.env.lower()!r}")

    @property
    def termination_protection(self) -> bool:
        return self.env_slug == "production"


environments: dict[EnvironmentName, EnvironmentConfig] = {
    "DEVELOPMENT": EnvironmentConfig(
        env="DEVELOPMENT",
        env_slug="development",
        account="068889454979",
        region=REGION,
        zone=ZoneConfig(zone_id=DEV_ZONE_ID, zone_name="dev.chocala.cloud"),
    ),
    "PRODUCTION": EnvironmentConfig(
        env="PRODUCTION",
        env_slug="production",
        account="792289066708",
        region=REGION,
        zone=ZoneConfig(
            zone_id=PROD_ZONE_ID,
            zone_name="chocala.cloud",
            delegations=(Delegation(zone_name="dev.chocala.cloud", name_servers=DEV_NAME_SERVERS),),
        ),
    ),
}
