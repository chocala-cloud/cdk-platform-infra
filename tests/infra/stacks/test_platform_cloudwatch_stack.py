import json
from collections.abc import Mapping
from typing import Any

import pytest
from aws_cdk import Environment
from aws_cdk.assertions import Template

from infra.config.environment import EnvironmentConfig
from infra.config.environments import GLOBAL_REGION
from infra.stacks.platform_auth_stack import PlatformAuthStack
from infra.stacks.platform_cloudwatch_stack import PlatformCloudWatchStack
from infra.stacks.platform_global_stack import PlatformGlobalStack
from tests.support.cdk_app import create_app
from tests.support.factory.config import TEST_ACCOUNT, create_config

pytestmark = pytest.mark.infra

DASHBOARD = "EmailDashboard8261601C"
USER_NOTIFICATION_LOG_GROUP = (
    "<PlatformAuth-development:eu-west-1:PublishOutputRefUserNotificationLogGroupA8990D6D30C3F9CC>"
)


def _synth(config: EnvironmentConfig) -> Template:
    app = create_app()
    global_stack = PlatformGlobalStack(
        app,
        f"PlatformGlobal-{config.env_slug}",
        environment_config=config,
        env=Environment(account=TEST_ACCOUNT, region=GLOBAL_REGION),
        cross_region_references=True,
    )
    auth_stack = PlatformAuthStack(
        app,
        f"PlatformAuth-{config.env_slug}",
        environment_config=config,
        certificate=global_stack.certificate,
        env=Environment(account=TEST_ACCOUNT, region=config.region),
        cross_region_references=True,
    )
    stack = PlatformCloudWatchStack(
        app,
        f"PlatformCloudWatch-{config.env_slug}",
        environment_config=config,
        user_notification_log_group=auth_stack.user_notification_log_group,
        env=Environment(account=TEST_ACCOUNT, region=config.region),
    )
    return Template.from_stack(stack)


def _to_text(part: str | Mapping[str, Any]) -> str:
    if isinstance(part, str):
        return part
    if part == {"Ref": "AWS::Region"}:
        return "<region>"
    output = part["Fn::GetStackOutput"]
    return f"<{output['StackName']}:{output['Region']}:{output['OutputName']}>"


def _read_dashboard_body(template: Template) -> dict[str, Any]:
    dashboards = template.find_resources("AWS::CloudWatch::Dashboard")
    assert DASHBOARD in dashboards, f"no dashboard {DASHBOARD}"
    parts = dashboards[DASHBOARD]["Properties"]["DashboardBody"]["Fn::Join"][1]
    body: dict[str, Any] = json.loads("".join(_to_text(part) for part in parts))
    return body


def _build_title(markdown: str, y: int) -> dict[str, Any]:
    return {
        "type": "text",
        "width": 24,
        "height": 1,
        "x": 0,
        "y": y,
        "properties": {"markdown": markdown},
    }


def _build_graph(title: str, x: int, y: int, width: int, metric: list[Any]) -> dict[str, Any]:
    return {
        "type": "metric",
        "width": width,
        "height": 6,
        "x": x,
        "y": y,
        "properties": {
            "view": "timeSeries",
            "title": title,
            "region": "<region>",
            "metrics": [metric],
            "yAxis": {},
        },
    }


@pytest.fixture
def dev() -> Template:
    return _synth(create_config())


@pytest.fixture
def prod() -> Template:
    return _synth(create_config(env="PRODUCTION"))


def test_owns_only_the_dashboard(dev: Template) -> None:
    dev.resource_count_is("AWS::CloudWatch::Dashboard", 1)


def test_dashboard_is_named_after_its_environment(dev: Template) -> None:
    dev.has_resource_properties(
        "AWS::CloudWatch::Dashboard", {"DashboardName": "platform-email-development"}
    )


def test_production_dashboard_has_its_own_name(prod: Template) -> None:
    prod.has_resource_properties(
        "AWS::CloudWatch::Dashboard", {"DashboardName": "platform-email-production"}
    )


def test_dashboard_adapts_the_period_to_the_time_range(dev: Template) -> None:
    assert _read_dashboard_body(dev)["periodOverride"] == "auto"


def test_dashboard_draws_ses_volume_reputation_and_cognito_email_errors(dev: Template) -> None:
    widgets = _read_dashboard_body(dev)["widgets"]

    assert widgets == [
        _build_title("### SES", 0),
        _build_graph("Sends", 0, 1, 6, ["AWS/SES", "Send", {"period": 60, "stat": "Sum"}]),
        _build_graph("Deliveries", 6, 1, 6, ["AWS/SES", "Delivery", {"period": 60, "stat": "Sum"}]),
        _build_graph("Bounces", 12, 1, 6, ["AWS/SES", "Bounce", {"period": 60, "stat": "Sum"}]),
        _build_graph(
            "Complaints", 18, 1, 6, ["AWS/SES", "Complaint", {"period": 60, "stat": "Sum"}]
        ),
        _build_graph("Rejects", 0, 7, 8, ["AWS/SES", "Reject", {"period": 60, "stat": "Sum"}]),
        {
            "type": "metric",
            "width": 8,
            "height": 6,
            "x": 8,
            "y": 7,
            "properties": {
                "view": "timeSeries",
                "title": "Bounce rate",
                "region": "<region>",
                "metrics": [
                    ["AWS/SES", "Reputation.BounceRate", {"period": 60, "stat": "Maximum"}]
                ],
                "annotations": {"horizontal": [{"value": 0.05, "label": "5%", "yAxis": "left"}]},
                "yAxis": {},
            },
        },
        {
            "type": "metric",
            "width": 8,
            "height": 6,
            "x": 16,
            "y": 7,
            "properties": {
                "view": "timeSeries",
                "title": "Complaint rate",
                "region": "<region>",
                "metrics": [
                    ["AWS/SES", "Reputation.ComplaintRate", {"period": 60, "stat": "Maximum"}]
                ],
                "annotations": {"horizontal": [{"value": 0.001, "label": "0.1%", "yAxis": "left"}]},
                "yAxis": {},
            },
        },
        _build_title("### Cognito", 13),
        {
            "type": "log",
            "width": 24,
            "height": 6,
            "x": 0,
            "y": 14,
            "properties": {
                "view": "table",
                "title": "Email delivery errors",
                "region": "<region>",
                "query": (
                    f"SOURCE '{USER_NOTIFICATION_LOG_GROUP}' | fields @timestamp, @message\n"
                    "| sort @timestamp desc\n"
                    "| limit 50"
                ),
            },
        },
    ]


def test_dashboard_is_tagged(dev: Template) -> None:
    dev.has_resource_properties(
        "AWS::CloudWatch::Dashboard",
        {
            "Tags": [
                {"Key": "Environment", "Value": "DEVELOPMENT"},
                {"Key": "ManagedBy", "Value": "cdk"},
                {"Key": "Project", "Value": "cdk-platform-infra"},
            ]
        },
    )


def test_logical_ids_never_change(dev: Template) -> None:
    # Renaming a construct ID makes CloudFormation replace the resource
    assert set(dev.to_json()["Resources"]) == {DASHBOARD}
