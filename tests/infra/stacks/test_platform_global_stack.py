import pytest
from aws_cdk import Environment
from aws_cdk.assertions import Match, Template

from infra.config.environments import GLOBAL_REGION
from infra.stacks.platform_global_stack import PlatformGlobalStack
from tests.support.cdk_app import create_app
from tests.support.factory.config import TEST_ACCOUNT, TEST_ZONE_ID, create_config

pytestmark = pytest.mark.infra


@pytest.fixture(scope="module")
def stack() -> PlatformGlobalStack:
    return PlatformGlobalStack(
        create_app(),
        "PlatformGlobal-development",
        environmentConfig=create_config(),
        env=Environment(account=TEST_ACCOUNT, region=GLOBAL_REGION),
    )


@pytest.fixture(scope="module")
def template(stack: PlatformGlobalStack) -> Template:
    return Template.from_stack(stack)


def _only_logical_id(template: Template, resource_type: str) -> str:
    resources = template.find_resources(resource_type)
    assert len(resources) == 1
    return next(iter(resources))


def test_stack_lives_in_us_east_1(stack: PlatformGlobalStack) -> None:
    assert stack.region == "us-east-1"


def test_zone_is_imported_not_created(template: Template) -> None:
    template.resource_count_is("AWS::Route53::HostedZone", 0)


def test_wildcard_certificate_covers_zone_and_apex(template: Template) -> None:
    template.resource_count_is("AWS::CertificateManager::Certificate", 1)
    template.has_resource_properties(
        "AWS::CertificateManager::Certificate",
        {
            "DomainName": "*.dev.example.com",
            "SubjectAlternativeNames": ["dev.example.com"],
            "ValidationMethod": "DNS",
            # CDK drops the wildcard entry: it shares the apex validation record
            "DomainValidationOptions": [
                {"DomainName": "dev.example.com", "HostedZoneId": TEST_ZONE_ID}
            ],
        },
    )


def test_publishes_the_certificate_arn(template: Template) -> None:
    certificate = _only_logical_id(template, "AWS::CertificateManager::Certificate")
    template.has_resource_properties(
        "AWS::SSM::Parameter",
        {
            "Name": "/avila-labs/development/cdk-platform-infra/acm/wildcard-certificate-arn",
            "Type": "String",
            "Value": {"Ref": certificate},
        },
    )


def test_certificate_is_tagged(template: Template) -> None:
    template.has_resource_properties(
        "AWS::CertificateManager::Certificate",
        {
            "Tags": Match.array_with(
                [
                    {"Key": "Environment", "Value": "DEVELOPMENT"},
                    {"Key": "ManagedBy", "Value": "cdk"},
                    {"Key": "Project", "Value": "cdk-platform-infra"},
                ]
            )
        },
    )
