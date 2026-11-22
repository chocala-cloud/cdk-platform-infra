from typing import Any

from aws_cdk import Duration, Stack, Tags
from aws_cdk.aws_cloudwatch import (
    Dashboard,
    GraphWidget,
    HorizontalAnnotation,
    LogQueryWidget,
    Metric,
    PeriodOverride,
    TextWidget,
)
from aws_cdk.aws_logs import ILogGroup
from constructs import Construct

from infra.config.environment import EnvironmentConfig


class PlatformCloudWatchStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        environment_config: EnvironmentConfig,
        user_notification_log_group: ILogGroup,
        **kwargs: Any,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        period = Duration.minutes(1)

        Dashboard(
            self,
            "EmailDashboard",
            dashboard_name=f"platform-email-{environment_config.env_slug}",
            period_override=PeriodOverride.AUTO,
            widgets=[
                [TextWidget(markdown="### SES", width=24, height=1)],
                [
                    GraphWidget(
                        title="Sends",
                        width=6,
                        height=6,
                        left=[
                            Metric(
                                namespace="AWS/SES",
                                metric_name="Send",
                                statistic="Sum",
                                period=period,
                            )
                        ],
                    ),
                    GraphWidget(
                        title="Deliveries",
                        width=6,
                        height=6,
                        left=[
                            Metric(
                                namespace="AWS/SES",
                                metric_name="Delivery",
                                statistic="Sum",
                                period=period,
                            )
                        ],
                    ),
                    GraphWidget(
                        title="Bounces",
                        width=6,
                        height=6,
                        left=[
                            Metric(
                                namespace="AWS/SES",
                                metric_name="Bounce",
                                statistic="Sum",
                                period=period,
                            )
                        ],
                    ),
                    GraphWidget(
                        title="Complaints",
                        width=6,
                        height=6,
                        left=[
                            Metric(
                                namespace="AWS/SES",
                                metric_name="Complaint",
                                statistic="Sum",
                                period=period,
                            )
                        ],
                    ),
                ],
                [
                    GraphWidget(
                        title="Rejects",
                        width=8,
                        height=6,
                        left=[
                            Metric(
                                namespace="AWS/SES",
                                metric_name="Reject",
                                statistic="Sum",
                                period=period,
                            )
                        ],
                    ),
                    GraphWidget(
                        title="Bounce rate",
                        width=8,
                        height=6,
                        left=[
                            Metric(
                                namespace="AWS/SES",
                                metric_name="Reputation.BounceRate",
                                statistic="Maximum",
                                period=period,
                            )
                        ],
                        left_annotations=[HorizontalAnnotation(value=0.05, label="5%")],
                    ),
                    GraphWidget(
                        title="Complaint rate",
                        width=8,
                        height=6,
                        left=[
                            Metric(
                                namespace="AWS/SES",
                                metric_name="Reputation.ComplaintRate",
                                statistic="Maximum",
                                period=period,
                            )
                        ],
                        left_annotations=[HorizontalAnnotation(value=0.001, label="0.1%")],
                    ),
                ],
                [TextWidget(markdown="### Cognito", width=24, height=1)],
                [
                    LogQueryWidget(
                        title="Email delivery errors",
                        width=24,
                        height=6,
                        log_group_names=[user_notification_log_group.log_group_name],
                        query_lines=[
                            "fields @timestamp, @message",
                            "sort @timestamp desc",
                            "limit 50",
                        ],
                    )
                ],
            ],
        )

        Tags.of(self).add("Project", "cdk-platform-infra")
        Tags.of(self).add("Environment", environment_config.env)
        Tags.of(self).add("ManagedBy", "cdk")
