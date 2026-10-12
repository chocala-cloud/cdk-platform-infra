from typing import Any

import pytest
from aws_cdk import Environment
from aws_cdk.assertions import Match, Template

from infra.config.environments import Delegation, EnvironmentConfig
from infra.stacks.platform_stack import PlatformStack
from tests.support.cdk_app import create_app
from tests.support.factory.config import (
    TEST_ACCOUNT,
    TEST_NAME_SERVERS,
    TEST_ZONE_ID,
    create_config,
)

pytestmark = pytest.mark.infra


def _synth(config: EnvironmentConfig) -> Template:
    stack = PlatformStack(
        create_app(),
        f"Platform-{config.env_slug}",
        environment_config=config,
        env=Environment(account=TEST_ACCOUNT, region=config.region),
    )
    return Template.from_stack(stack)


def _parameters(template: Template) -> dict[str, Any]:
    return {
        res["Properties"]["Name"]: res["Properties"]["Value"]
        for res in template.find_resources("AWS::SSM::Parameter").values()
    }


@pytest.fixture(scope="module")
def dev() -> Template:
    return _synth(create_config())


@pytest.fixture(scope="module")
def parent() -> Template:
    return _synth(
        create_config(
            env="PRODUCTION",
            env_slug="production",
            zone_name="example.com",
            delegations=(Delegation(zone_name="dev.example.com", name_servers=TEST_NAME_SERVERS),),
        )
    )


def test_zone_is_imported_not_created(dev: Template) -> None:
    dev.resource_count_is("AWS::Route53::HostedZone", 0)


def test_zone_without_delegations_has_no_records(dev: Template) -> None:
    dev.resource_count_is("AWS::Route53::RecordSet", 0)


def test_parent_zone_delegates_the_child_zone(parent: Template) -> None:
    ns_records = parent.find_resources("AWS::Route53::RecordSet", {"Properties": {"Type": "NS"}})
    assert len(ns_records) == 1
    parent.has_resource_properties(
        "AWS::Route53::RecordSet",
        {
            "Name": "dev.example.com.",
            "Type": "NS",
            "HostedZoneId": TEST_ZONE_ID,
            "ResourceRecords": list(TEST_NAME_SERVERS),
            "TTL": "172800",
        },
    )


def test_publishes_the_ssm_contract(dev: Template) -> None:
    assert _parameters(dev) == {
        "/avila-labs/development/cdk-platform-infra/dns/zone-id": TEST_ZONE_ID,
        "/avila-labs/development/cdk-platform-infra/dns/zone-name": "dev.example.com",
        "/avila-labs/development/cdk-platform-infra/waf/origin-verify-secret-name": (
            "avila-labs/development/cdk-platform-infra/waf/origin-verify"
        ),
        "/avila-labs/development/cdk-platform-infra/waf/origin-verify-mode": "off",
    }


def test_publishes_the_origin_verify_mode_from_the_config() -> None:
    template = _synth(create_config(waf_enabled=True, origin_verify="enforce"))
    mode = _parameters(template)[
        "/avila-labs/development/cdk-platform-infra/waf/origin-verify-mode"
    ]
    assert mode == "enforce"


def test_resources_are_tagged(dev: Template) -> None:
    dev.has_resource_properties(
        "AWS::SSM::Parameter",
        {
            "Tags": Match.object_like(
                {"Environment": "DEVELOPMENT", "ManagedBy": "cdk", "Project": "cdk-platform-infra"}
            )
        },
    )
