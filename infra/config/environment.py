from dataclasses import dataclass
from typing import Literal

from infra.config.cognito import CognitoConfig
from infra.config.github import GithubConfig
from infra.config.waf import WafConfig
from infra.config.zone import ZoneConfig

EnvironmentName = Literal["DEVELOPMENT", "PRODUCTION"]
EnvironmentSlug = Literal["development", "production"]


@dataclass(frozen=True)
class EnvironmentConfig:
    env: EnvironmentName
    env_slug: EnvironmentSlug
    account: str
    region: str
    zone: ZoneConfig
    waf: WafConfig
    cognito: CognitoConfig
    github: GithubConfig
    log_bus_events: bool

    def __post_init__(self) -> None:
        # The slug builds SSM paths, secret names and stack names: always the lowercase name
        if self.env_slug != self.env.lower():
            raise ValueError(f"env_slug {self.env_slug!r} must be {self.env.lower()!r}")

    @property
    def termination_protection(self) -> bool:
        return self.env_slug == "production"
