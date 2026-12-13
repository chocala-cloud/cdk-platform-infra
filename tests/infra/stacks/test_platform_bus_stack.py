import json
from collections.abc import Mapping
from typing import Any

import pytest
from aws_cdk import Environment
from aws_cdk.assertions import Template

from infra.config.environment import EnvironmentConfig
from infra.stacks.platform_bus_stack import PlatformBusStack
from tests.support.cdk_app import create_app
from tests.support.factory.config import TEST_ACCOUNT, create_config

pytestmark = pytest.mark.infra


def _synth(config: EnvironmentConfig) -> Template:
    stack = PlatformBusStack(
        create_app(),
        f"PlatformBus-{config.env_slug}",
        environment_config=config,
        env=Environment(account=TEST_ACCOUNT, region=config.region),
    )
    return Template.from_stack(stack)


def _event_bus(template: Template) -> Mapping[str, Any]:
    buses = template.find_resources("AWS::Events::EventBus")
    assert len(buses) == 1, "expected exactly one event bus"
    return next(iter(buses.values()))


def _parameters(template: Template) -> dict[str, Any]:
    return {res["Properties"]["Name"]: res["Properties"]["Value"] for res in template.find_resources("AWS::SSM::Parameter").values()}


def _only(template: Template, resource_type: str) -> Mapping[str, Any]:
    resources = template.find_resources(resource_type)
    assert len(resources) == 1, f"expected exactly one {resource_type}"
    return next(iter(resources.values()))


def _to_text(part: str | Mapping[str, Any]) -> str:
    if isinstance(part, str):
        return part
    logical_id, attribute = part["Fn::GetAtt"]
    return f"<{logical_id}.{attribute}>"


def _read_log_group_policy_document(template: Template) -> dict[str, Any]:
    parts = _only(template, "AWS::Logs::ResourcePolicy")["Properties"]["PolicyDocument"]["Fn::Join"][1]
    document: dict[str, Any] = json.loads("".join(_to_text(part) for part in parts))
    return document


@pytest.fixture
def dev() -> Template:
    return _synth(create_config(log_bus_events=True))


@pytest.fixture
def prod() -> Template:
    return _synth(create_config(env="PRODUCTION"))


def test_event_bus_is_named_after_the_environment(dev: Template) -> None:
    dev.resource_count_is("AWS::Events::EventBus", 1)
    dev.has_resource_properties("AWS::Events::EventBus", {"Name": "chocala-web-event-bus-development"})


def test_event_bus_uses_the_aws_owned_key(dev: Template) -> None:
    dev.resource_count_is("AWS::KMS::Key", 0)
    assert "KmsKeyIdentifier" not in _event_bus(dev)["Properties"]


def test_event_bus_has_no_resource_policy(dev: Template) -> None:
    dev.resource_count_is("AWS::Events::EventBusPolicy", 0)
    assert "Policy" not in _event_bus(dev)["Properties"]


def test_event_bus_is_deleted_with_its_stack(dev: Template) -> None:
    # A retained bus keeps its name: the next deploy of the stack could not create it again
    assert "DeletionPolicy" not in _event_bus(dev)


def test_archive_reads_the_bus_under_its_name(dev: Template) -> None:
    dev.resource_count_is("AWS::Events::Archive", 1)
    dev.has_resource_properties(
        "AWS::Events::Archive",
        {
            "ArchiveName": "chocala-web-event-bus-development",
            "SourceArn": {"Fn::GetAtt": ["ChocalaEventBus9F1D3FA0", "Arn"]},
        },
    )


def test_archive_keeps_every_event_of_the_bus(dev: Template) -> None:
    assert "EventPattern" not in _only(dev, "AWS::Events::Archive")["Properties"]


def test_archive_keeps_events_forever(dev: Template) -> None:
    # An unset RetentionDays is 0, which AWS reads as "keep indefinitely"
    assert "RetentionDays" not in _only(dev, "AWS::Events::Archive")["Properties"]


def test_archive_survives_a_replacement_and_the_deletion_of_its_stack(dev: Template) -> None:
    # The archive holds the only copy of past events: losing it means a backfill
    archive = _only(dev, "AWS::Events::Archive")

    assert (archive["DeletionPolicy"], archive["UpdateReplacePolicy"]) == ("Retain", "Retain")


def test_prod_archives_its_bus_too(prod: Template) -> None:
    prod.resource_count_is("AWS::Events::Archive", 1)
    prod.has_resource_properties("AWS::Events::Archive", {"ArchiveName": "chocala-web-event-bus-production"})


def test_dev_log_group_keeps_bus_events_for_a_week(dev: Template) -> None:
    dev.resource_count_is("AWS::Logs::LogGroup", 1)
    dev.has_resource_properties(
        "AWS::Logs::LogGroup",
        {"LogGroupName": "/aws/events/chocala-web-event-bus-development", "RetentionInDays": 7},
    )


def test_dev_log_group_is_deleted_with_its_stack(dev: Template) -> None:
    log_group = _only(dev, "AWS::Logs::LogGroup")

    assert (log_group["DeletionPolicy"], log_group["UpdateReplacePolicy"]) == ("Delete", "Delete")


def test_dev_log_rule_matches_every_event_of_the_bus(dev: Template) -> None:
    dev.resource_count_is("AWS::Events::Rule", 1)
    dev.has_resource_properties(
        "AWS::Events::Rule",
        {
            "EventBusName": {"Ref": "ChocalaEventBus9F1D3FA0"},
            "EventPattern": {"account": ["111111111111"]},
            "State": "ENABLED",
        },
    )


def test_dev_log_rule_targets_the_log_group_without_a_role(dev: Template) -> None:
    # CloudWatch Logs targets take no RoleArn: the log group's resource policy grants the write
    assert _only(dev, "AWS::Events::Rule")["Properties"]["Targets"] == [
        {
            "Id": "ChocalaEventBusLogGroup",
            "Arn": {"Fn::Join": ["", ["arn:aws:logs:eu-west-1:111111111111:log-group:", {"Ref": "ChocalaEventBusLogGroupE4D35F96"}]]},
        }
    ]


def test_dev_log_group_policy_is_named_after_the_bus(dev: Template) -> None:
    dev.resource_count_is("AWS::Logs::ResourcePolicy", 1)
    dev.has_resource_properties("AWS::Logs::ResourcePolicy", {"PolicyName": "chocala-web-event-bus-development-log-group"})


def test_dev_log_group_policy_lets_eventbridge_write_to_that_group_only(dev: Template) -> None:
    assert _read_log_group_policy_document(dev) == {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Principal": {"Service": ["events.amazonaws.com", "delivery.logs.amazonaws.com"]},
                "Action": ["logs:CreateLogStream", "logs:PutLogEvents"],
                "Resource": "<ChocalaEventBusLogGroupE4D35F96.Arn>",
            }
        ],
    }


def test_dev_log_runs_no_function(dev: Template) -> None:
    dev.resource_count_is("AWS::Events::Rule", 1)
    dev.resource_count_is("AWS::Lambda::Function", 0)


def test_prod_logs_no_bus_events(prod: Template) -> None:
    prod.resource_count_is("AWS::Events::EventBus", 1)
    prod.resource_count_is("AWS::Events::Rule", 0)
    prod.resource_count_is("AWS::Logs::LogGroup", 0)
    prod.resource_count_is("AWS::Logs::ResourcePolicy", 0)


def test_publishes_the_ssm_contract(dev: Template) -> None:
    assert _parameters(dev) == {
        "/avila-labs/development/cdk-platform-infra/events/bus-arn": {"Fn::GetAtt": ["ChocalaEventBus9F1D3FA0", "Arn"]},
    }


def test_resources_are_tagged(dev: Template) -> None:
    dev.has_resource_properties(
        "AWS::Events::EventBus",
        {
            "Tags": [
                {"Key": "Environment", "Value": "DEVELOPMENT"},
                {"Key": "ManagedBy", "Value": "cdk"},
                {"Key": "Project", "Value": "cdk-platform-infra"},
            ]
        },
    )
    dev.has_resource_properties(
        "AWS::SSM::Parameter",
        {
            "Tags": {
                "Environment": "DEVELOPMENT",
                "ManagedBy": "cdk",
                "Project": "cdk-platform-infra",
            }
        },
    )
    dev.has_resource_properties(
        "AWS::Logs::LogGroup",
        {
            "Tags": [
                {"Key": "Environment", "Value": "DEVELOPMENT"},
                {"Key": "ManagedBy", "Value": "cdk"},
                {"Key": "Project", "Value": "cdk-platform-infra"},
            ]
        },
    )
    dev.has_resource_properties(
        "AWS::Events::Rule",
        {
            "Tags": [
                {"Key": "Environment", "Value": "DEVELOPMENT"},
                {"Key": "ManagedBy", "Value": "cdk"},
                {"Key": "Project", "Value": "cdk-platform-infra"},
            ]
        },
    )


def test_logical_ids_never_change(dev: Template, prod: Template) -> None:
    # Renaming a construct ID makes CloudFormation replace the resource
    assert set(dev.to_json()["Resources"]) == {
        "ChocalaEventBusArnParameterC6E9E628",
        "ChocalaEventBus9F1D3FA0",
        "ChocalaEventBusArchive",
        "ChocalaEventBusLogGroupE4D35F96",
        "ChocalaEventBusLogGroupPolicyResourcePolicyA61184D3",
        "ChocalaEventBusLogRule",
    }
    assert set(prod.to_json()["Resources"]) == {
        "ChocalaEventBusArnParameterC6E9E628",
        "ChocalaEventBus9F1D3FA0",
        "ChocalaEventBusArchive",
    }
