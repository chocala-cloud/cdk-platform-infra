from typing import Any

from aws_cdk import Duration, Stack, Tags
from aws_cdk import aws_route53 as route53
from aws_cdk import aws_ssm as ssm
from constructs import Construct

from infra.config.environment import EnvironmentConfig


class PlatformStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        environment_config: EnvironmentConfig,
        **kwargs: Any,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Created by hand and imported: recreating it would change its name servers
        zone = route53.HostedZone.from_hosted_zone_attributes(
            self,
            "Zone",
            hosted_zone_id=environment_config.zone.zone_id,
            zone_name=environment_config.zone.zone_name,
        )

        # Only prod delegates a subdomain: dev.chocala.cloud lives in the dev account
        for index, delegation in enumerate(environment_config.zone.delegations):
            route53.NsRecord(
                self,
                f"Delegation-{index}",
                zone=zone,
                record_name=delegation.zone_name,
                values=list(delegation.name_servers),
                ttl=Duration.days(2),
            )

        # Route 53 holds one TXT record set per name: any other apex TXT (SPF) goes into these values
        if environment_config.zone.google_site_verification:
            route53.TxtRecord(
                self,
                "GoogleSiteVerification",
                zone=zone,
                values=[environment_config.zone.google_site_verification],
            )

        ssm.StringParameter(
            self,
            "ZoneIdParameter",
            parameter_name=f"/avila-labs/{environment_config.env_slug}/cdk-platform-infra/dns/zone-id",
            string_value=environment_config.zone.zone_id,
        )
        ssm.StringParameter(
            self,
            "ZoneNameParameter",
            parameter_name=f"/avila-labs/{environment_config.env_slug}/cdk-platform-infra/dns/zone-name",
            string_value=environment_config.zone.zone_name,
        )

        # bff-web reads the origin-verify secret by name from its eu-west-1 replica
        ssm.StringParameter(
            self,
            "OriginVerifySecretNameParameter",
            parameter_name=f"/avila-labs/{environment_config.env_slug}/cdk-platform-infra/waf/origin-verify-secret-name",
            string_value=f"avila-labs/{environment_config.env_slug}/cdk-platform-infra/waf/origin-verify",
        )

        # bff-web authorizers require the header only when this says "enforce"
        ssm.StringParameter(
            self,
            "OriginVerifyModeParameter",
            parameter_name=f"/avila-labs/{environment_config.env_slug}/cdk-platform-infra/waf/origin-verify-mode",
            string_value=environment_config.waf.origin_verify,
        )

        Tags.of(self).add("Project", "cdk-platform-infra")
        Tags.of(self).add("Environment", environment_config.env)
        Tags.of(self).add("ManagedBy", "cdk")
