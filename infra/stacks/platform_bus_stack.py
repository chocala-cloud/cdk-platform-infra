from typing import Any

from aws_cdk import ArnFormat, RemovalPolicy, Stack, Tags
from aws_cdk.aws_events import CfnArchive, CfnRule, EventBus
from aws_cdk.aws_iam import PolicyStatement, ServicePrincipal
from aws_cdk.aws_logs import LogGroup, ResourcePolicy, RetentionDays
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

        event_bus_name = f"chocala-web-event-bus-{environment_config.env_slug}"

        event_bus = EventBus(
            self,
            "ChocalaEventBus",
            event_bus_name=event_bus_name,
        )

        event_bus_archive = CfnArchive(
            self,
            "ChocalaEventBusArchive",
            archive_name=event_bus_name,
            source_arn=event_bus.event_bus_arn,
        )
        event_bus_archive.apply_removal_policy(RemovalPolicy.RETAIN)

        StringParameter(
            self,
            "ChocalaEventBusArnParameter",
            parameter_name=f"/avila-labs/{environment_config.env_slug}/cdk-platform-infra/events/bus-arn",
            string_value=event_bus.event_bus_arn,
        )

        if environment_config.log_bus_events:
            self._create_event_bus_log(event_bus=event_bus, event_bus_name=event_bus_name)

        Tags.of(self).add("Project", "cdk-platform-infra")
        Tags.of(self).add("Environment", environment_config.env)
        Tags.of(self).add("ManagedBy", "cdk")

    def _create_event_bus_log(self, event_bus: EventBus, event_bus_name: str) -> None:
        log_group = LogGroup(
            self,
            "ChocalaEventBusLogGroup",
            log_group_name=f"/aws/events/{event_bus_name}",
            retention=RetentionDays.ONE_WEEK,
            removal_policy=RemovalPolicy.DESTROY,
        )

        ResourcePolicy(
            self,
            "ChocalaEventBusLogGroupPolicy",
            resource_policy_name=f"{event_bus_name}-log-group",
            policy_statements=[
                PolicyStatement(
                    principals=[ServicePrincipal("events.amazonaws.com"), ServicePrincipal("delivery.logs.amazonaws.com")],
                    actions=["logs:CreateLogStream", "logs:PutLogEvents"],
                    resources=[log_group.log_group_arn],
                )
            ],
        )

        CfnRule(
            self,
            "ChocalaEventBusLogRule",
            event_bus_name=event_bus.event_bus_name,
            event_pattern={"account": [self.account]},
            state="ENABLED",
            targets=[
                CfnRule.TargetProperty(
                    id="ChocalaEventBusLogGroup",
                    arn=self.format_arn(
                        service="logs",
                        resource="log-group",
                        resource_name=log_group.log_group_name,
                        arn_format=ArnFormat.COLON_RESOURCE_NAME,
                    ),
                )
            ],
        )
