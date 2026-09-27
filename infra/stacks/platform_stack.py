from typing import Any

from aws_cdk import Duration, Stack
from aws_cdk import aws_route53 as route53
from aws_cdk import aws_ssm as ssm
from constructs import Construct

from infra.config.environments import EnvironmentConfig
from infra.config.parameters import ParameterNames
from infra.stacks.common import apply_tags, import_zone


class PlatformStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        config: EnvironmentConfig,
        **kwargs: Any,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        # Add your stack resources here

        zone = import_zone(self, config.zone)
        for index, delegation in enumerate(config.zone.delegations):
            route53.NsRecord(
                self,
                f"Delegation-{index}",
                zone=zone,
                record_name=delegation.zone_name,
                values=list(delegation.name_servers),
                ttl=Duration.days(2),
            )

        names = ParameterNames(config.name)
        for parameter_id, parameter_name, value in (
            ("ZoneIdParameter", names.zone_id, config.zone.zone_id),
            ("ZoneNameParameter", names.zone_name, config.zone.zone_name),
        ):
            ssm.StringParameter(
                self, parameter_id, parameter_name=parameter_name, string_value=value
            )

        apply_tags(self, config.name)
