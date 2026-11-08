from typing import Any

from aws_cdk import Stack, Tags
from aws_cdk.aws_events import EventBus
from aws_cdk.aws_ssm import StringParameter
from constructs import Construct

from infra.config.environment import EnvironmentConfig


class PlatformBusStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        environment_config: EnvironmentConfig,
        **kwargs: Any,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        event_bus = EventBus(
            self,
            "ChocalaEventBus",
            event_bus_name=f"chocala-web-event-bus-{environment_config.env_slug}",
        )

        StringParameter(
            self,
            "ChocalaEventBusArnParameter",
            parameter_name=f"/avila-labs/{environment_config.env_slug}/cdk-platform-infra/events/bus-arn",
            string_value=event_bus.event_bus_arn,
        )

        Tags.of(self).add("Project", "cdk-platform-infra")
        Tags.of(self).add("Environment", environment_config.env)
        Tags.of(self).add("ManagedBy", "cdk")
