from infra.config.cognito import CognitoConfig
from infra.config.delegation import Delegation
from infra.config.environment import EnvironmentConfig, EnvironmentName
from infra.config.github import GithubConfig
from infra.config.waf import WafConfig
from infra.config.zone import ZoneConfig

# Cloudfront certificates and web ACLs from us-east-1
GLOBAL_REGION = "us-east-1"

REGION = "eu-west-1"
DEV_ZONE_ID = "Z011999227V5UTW3U46BC"
PROD_ZONE_ID = "Z059870432GTA6FVRQ70J"
DEV_NAME_SERVERS = (
    "ns-175.awsdns-21.com",
    "ns-2008.awsdns-59.co.uk",
    "ns-717.awsdns-25.net",
    "ns-1161.awsdns-17.org",
)

environments: dict[EnvironmentName, EnvironmentConfig] = {
    "DEVELOPMENT": EnvironmentConfig(
        env="DEVELOPMENT",
        env_slug="development",
        account="068889454979",
        region=REGION,
        zone=ZoneConfig(zone_id=DEV_ZONE_ID, zone_name="dev.chocala.cloud"),
        cognito=CognitoConfig(
            prefix_domain="chocala-development",
            ses_email_enabled=True,
            email_otp_enabled=False,
            custom_domain_enabled=True,
        ),
        waf=WafConfig(enabled=False, origin_verify="off", rules_action="count", rate_limit=300, rate_window_sec=60),
        github=GithubConfig(deploy_ref="refs/heads/main"),
        log_bus_events=True,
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
            google_site_verification="google-site-verification=aQ1KO6iMo16LkemjTOiAweXU17UWZSj9obeeZ5rAhkc",
        ),
        cognito=CognitoConfig(
            prefix_domain="chocala-production",
            ses_email_enabled=True,
            email_otp_enabled=False,
            custom_domain_enabled=True,
        ),
        waf=WafConfig(enabled=False, origin_verify="off", rules_action="count", rate_limit=600, rate_window_sec=60),
        github=GithubConfig(deploy_environment="production", deploy_actor_id="12084834"),
        log_bus_events=False,
    ),
}
