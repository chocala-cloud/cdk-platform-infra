from infra.config.environments import (
    Delegation,
    EnvironmentConfig,
    EnvironmentName,
    EnvironmentSlug,
    OriginVerifyMode,
    WafConfig,
    ZoneConfig,
)

TEST_ACCOUNT = "111111111111"
TEST_ZONE_ID = "Z0TESTZONE00001"
TEST_NAME_SERVERS = (
    "ns-1.awsdns-01.org",
    "ns-2.awsdns-02.co.uk",
    "ns-3.awsdns-03.com",
    "ns-4.awsdns-04.net",
)


def create_config(
    *,
    env: EnvironmentName = "DEVELOPMENT",
    env_slug: EnvironmentSlug = "development",
    zone_name: str = "dev.example.com",
    delegations: tuple[Delegation, ...] = (),
    waf_enabled: bool = False,
    origin_verify: OriginVerifyMode = "off",
    rate_limit: int = 1000,
    rate_window_sec: int = 300,
    blocked_ipv4: tuple[str, ...] = (),
    blocked_ipv6: tuple[str, ...] = (),
) -> EnvironmentConfig:
    return EnvironmentConfig(
        env=env,
        env_slug=env_slug,
        account=TEST_ACCOUNT,
        region="eu-west-1",
        zone=ZoneConfig(zone_id=TEST_ZONE_ID, zone_name=zone_name, delegations=delegations),
        waf=WafConfig(
            enabled=waf_enabled,
            origin_verify=origin_verify,
            rate_limit=rate_limit,
            rate_window_sec=rate_window_sec,
            blocked_ipv4=blocked_ipv4,
            blocked_ipv6=blocked_ipv6,
        ),
    )
