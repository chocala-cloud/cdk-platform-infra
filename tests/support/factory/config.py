from infra.config.cognito import CognitoConfig
from infra.config.delegation import Delegation
from infra.config.environment import EnvironmentConfig, EnvironmentName, EnvironmentSlug
from infra.config.github import GithubConfig
from infra.config.waf import OriginVerifyMode, RulesAction, WafConfig
from infra.config.zone import ZoneConfig

TEST_ACCOUNT = "111111111111"
TEST_REGION = "eu-west-1"
TEST_ZONE_ID = "Z0TESTZONE00001"
TEST_ZONE_NAME = "dev.example.com"
TEST_PARENT_ZONE_NAME = "example.com"
TEST_NAME_SERVERS = (
    "ns-1.awsdns-01.org",
    "ns-2.awsdns-02.co.uk",
    "ns-3.awsdns-03.com",
    "ns-4.awsdns-04.net",
)
TEST_GOOGLE_SITE_VERIFICATION = "google-site-verification=Test_token-0123456789"
TEST_PREFIX_DOMAIN = "example-development"
TEST_RATE_LIMIT = 1000
TEST_RATE_WINDOW_SEC = 300
TEST_DEPLOY_REF = "refs/heads/main"
TEST_DEPLOY_ACTOR_ID = "1234567"

_SLUGS: dict[EnvironmentName, EnvironmentSlug] = {
    "DEVELOPMENT": "development",
    "PRODUCTION": "production",
}


def create_delegation(
    *,
    zone_name: str = TEST_ZONE_NAME,
    name_servers: tuple[str, ...] = TEST_NAME_SERVERS,
) -> Delegation:
    return Delegation(zone_name=zone_name, name_servers=name_servers)


def create_zone(
    *,
    zone_id: str = TEST_ZONE_ID,
    zone_name: str = TEST_ZONE_NAME,
    delegations: tuple[Delegation, ...] = (),
    google_site_verification: str | None = None,
) -> ZoneConfig:
    return ZoneConfig(
        zone_id=zone_id,
        zone_name=zone_name,
        delegations=delegations,
        google_site_verification=google_site_verification,
    )


def create_cognito(
    *,
    prefix_domain: str = TEST_PREFIX_DOMAIN,
    ses_email_enabled: bool = False,
    email_otp_enabled: bool = False,
    custom_domain_enabled: bool = False,
) -> CognitoConfig:
    return CognitoConfig(
        prefix_domain=prefix_domain,
        ses_email_enabled=ses_email_enabled,
        email_otp_enabled=email_otp_enabled,
        custom_domain_enabled=custom_domain_enabled,
    )


def create_waf(
    *,
    enabled: bool = False,
    origin_verify: OriginVerifyMode = "off",
    rules_action: RulesAction = "block",
    rate_limit: int = TEST_RATE_LIMIT,
    rate_window_sec: int = TEST_RATE_WINDOW_SEC,
    blocked_ipv4: tuple[str, ...] = (),
    blocked_ipv6: tuple[str, ...] = (),
) -> WafConfig:
    return WafConfig(
        enabled=enabled,
        origin_verify=origin_verify,
        rules_action=rules_action,
        rate_limit=rate_limit,
        rate_window_sec=rate_window_sec,
        blocked_ipv4=blocked_ipv4,
        blocked_ipv6=blocked_ipv6,
    )


def create_github(
    *,
    deploy_ref: str | None = TEST_DEPLOY_REF,
    deploy_environment: str | None = None,
    deploy_actor_id: str | None = None,
) -> GithubConfig:
    return GithubConfig(deploy_ref=deploy_ref, deploy_environment=deploy_environment, deploy_actor_id=deploy_actor_id)


def create_config(
    *,
    env: EnvironmentName = "DEVELOPMENT",
    env_slug: EnvironmentSlug | None = None,
    zone: ZoneConfig | None = None,
    cognito: CognitoConfig | None = None,
    waf: WafConfig | None = None,
    github: GithubConfig | None = None,
    log_bus_events: bool = False,
) -> EnvironmentConfig:
    return EnvironmentConfig(
        env=env,
        env_slug=env_slug or _SLUGS[env],
        account=TEST_ACCOUNT,
        region=TEST_REGION,
        zone=zone or create_zone(),
        cognito=cognito or create_cognito(),
        waf=waf or create_waf(),
        github=github or create_github(),
        log_bus_events=log_bus_events,
    )
