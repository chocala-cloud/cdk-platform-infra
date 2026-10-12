from typing import Any

from aws_cdk import Duration, Stack, Tags
from aws_cdk import aws_route53 as route53
from aws_cdk import aws_ssm as ssm
from constructs import Construct

from infra.config.environments import EnvironmentConfig


class PlatformStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        environmentConfig: EnvironmentConfig,
        **kwargs: Any,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Created by hand and imported: recreating it would change its name servers
        zone = route53.HostedZone.from_hosted_zone_attributes(
            self,
            "Zone",
            hosted_zone_id=environmentConfig.zone.zone_id,
            zone_name=environmentConfig.zone.zone_name,
        )

        # Only prod delegates a subdomain: dev.chocala.cloud lives in the dev account
        for index, delegation in enumerate(environmentConfig.zone.delegations):
            route53.NsRecord(
                self,
                f"Delegation-{index}",
                zone=zone,
                record_name=delegation.zone_name,
                values=list(delegation.name_servers),
                ttl=Duration.days(2),
            )

        ssm.StringParameter(
            self,
            "ZoneIdParameter",
            parameter_name=f"/avila-labs/{environmentConfig.env_slug}/cdk-platform-infra/dns/zone-id",
            string_value=environmentConfig.zone.zone_id,
        )
        ssm.StringParameter(
            self,
            "ZoneNameParameter",
            parameter_name=f"/avila-labs/{environmentConfig.env_slug}/cdk-platform-infra/dns/zone-name",
            string_value=environmentConfig.zone.zone_name,
        )

        Tags.of(self).add("Project", "cdk-platform-infra")
        Tags.of(self).add("Environment", environmentConfig.env)
        Tags.of(self).add("ManagedBy", "cdk")
