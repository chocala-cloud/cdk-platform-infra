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
    return {
        res["Properties"]["Name"]: res["Properties"]["Value"]
        for res in template.find_resources("AWS::SSM::Parameter").values()
    }


@pytest.fixture
def dev() -> Template:
    return _synth(create_config())


def test_event_bus_is_named_after_the_environment(dev: Template) -> None:
    dev.resource_count_is("AWS::Events::EventBus", 1)
    dev.has_resource_properties(
        "AWS::Events::EventBus", {"Name": "chocala-web-event-bus-development"}
    )


def test_event_bus_uses_the_aws_owned_key(dev: Template) -> None:
    dev.resource_count_is("AWS::KMS::Key", 0)
    assert "KmsKeyIdentifier" not in _event_bus(dev)["Properties"]


def test_event_bus_has_no_resource_policy(dev: Template) -> None:
    dev.resource_count_is("AWS::Events::EventBusPolicy", 0)
    assert "Policy" not in _event_bus(dev)["Properties"]


def test_event_bus_is_deleted_with_its_stack(dev: Template) -> None:
    # A retained bus keeps its name: the next deploy of the stack could not create it again
    assert "DeletionPolicy" not in _event_bus(dev)


def test_publishes_the_ssm_contract(dev: Template) -> None:
    assert _parameters(dev) == {
        "/avila-labs/development/cdk-platform-infra/events/bus-arn": {
            "Fn::GetAtt": ["ChocalaEventBus9F1D3FA0", "Arn"]
        },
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


def test_logical_ids_never_change(dev: Template) -> None:
    # Renaming a construct ID makes CloudFormation replace the resource
    assert set(dev.to_json()["Resources"]) == {
        "ChocalaEventBusArnParameterC6E9E628",
        "ChocalaEventBus9F1D3FA0",
    }
