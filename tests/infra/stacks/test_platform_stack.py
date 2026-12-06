from typing import Any

import pytest
from aws_cdk import Environment
from aws_cdk.assertions import Match, Template

from infra.config.environment import EnvironmentConfig
from infra.stacks.platform_stack import PlatformStack
from tests.support.cdk_app import create_app
from tests.support.factory.config import (
    TEST_ACCOUNT,
    TEST_GOOGLE_SITE_VERIFICATION,
    TEST_NAME_SERVERS,
    TEST_PARENT_ZONE_NAME,
    TEST_ZONE_ID,
    create_config,
    create_delegation,
    create_waf,
    create_zone,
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
    return {res["Properties"]["Name"]: res["Properties"]["Value"] for res in template.find_resources("AWS::SSM::Parameter").values()}


@pytest.fixture
def dev() -> Template:
    return _synth(create_config())


@pytest.fixture
def parent() -> Template:
    return _synth(
        create_config(
            env="PRODUCTION",
            zone=create_zone(
                zone_name=TEST_PARENT_ZONE_NAME,
                delegations=(create_delegation(),),
                google_site_verification=TEST_GOOGLE_SITE_VERIFICATION,
            ),
        )
    )


def test_zone_is_imported_not_created(dev: Template) -> None:
    dev.resource_count_is("AWS::Route53::HostedZone", 0)


def test_zone_without_delegations_or_site_verification_has_no_records(dev: Template) -> None:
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


def test_parent_zone_publishes_the_google_site_verification_at_its_apex(parent: Template) -> None:
    txt_records = parent.find_resources("AWS::Route53::RecordSet", {"Properties": {"Type": "TXT"}})
    assert len(txt_records) == 1
    parent.has_resource_properties(
        "AWS::Route53::RecordSet",
        {
            "Name": "example.com.",
            "Type": "TXT",
            "HostedZoneId": TEST_ZONE_ID,
            "ResourceRecords": ['"google-site-verification=Test_token-0123456789"'],
            "TTL": "1800",
        },
    )


def test_parent_zone_owns_the_delegation_and_the_site_verification(parent: Template) -> None:
    parent.resource_count_is("AWS::Route53::RecordSet", 2)


def test_publishes_the_ssm_contract(dev: Template) -> None:
    assert _parameters(dev) == {
        "/avila-labs/development/cdk-platform-infra/dns/zone-id": TEST_ZONE_ID,
        "/avila-labs/development/cdk-platform-infra/dns/zone-name": "dev.example.com",
        "/avila-labs/development/cdk-platform-infra/waf/origin-verify-secret-name": ("avila-labs/development/cdk-platform-infra/waf/origin-verify"),
        "/avila-labs/development/cdk-platform-infra/waf/origin-verify-mode": "off",
    }


def test_publishes_the_origin_verify_mode_from_the_config() -> None:
    template = _synth(create_config(waf=create_waf(enabled=True, origin_verify="enforce")))

    mode = _parameters(template)["/avila-labs/development/cdk-platform-infra/waf/origin-verify-mode"]
    assert mode == "enforce"


def test_resources_are_tagged(dev: Template) -> None:
    dev.has_resource_properties(
        "AWS::SSM::Parameter",
        {"Tags": Match.object_like({"Environment": "DEVELOPMENT", "ManagedBy": "cdk", "Project": "cdk-platform-infra"})},
    )


def test_logical_ids_never_change(parent: Template) -> None:
    # Renaming a construct ID makes CloudFormation replace the resource
    assert set(parent.to_json()["Resources"]) == {
        "Delegation07D2B7234",
        "GoogleSiteVerification28FEB11D",
        "OriginVerifyModeParameterF685F66E",
        "OriginVerifySecretNameParameter916F8A20",
        "ZoneIdParameterB942C1BB",
        "ZoneNameParameter26CFBD51",
    }
