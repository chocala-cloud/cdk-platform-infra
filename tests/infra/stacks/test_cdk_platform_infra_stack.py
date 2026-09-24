import pytest
from aws_cdk import Token

from infra.stacks.cdk_platform_infra_stack import CdkPlatformInfraStack
from tests.support.cdk_app import make_app

pytestmark = pytest.mark.infra


def test_base_stack_is_empty_and_environment_agnostic() -> None:
    stack = CdkPlatformInfraStack(make_app(), "CdkPlatformInfraStack")
    # Not synthesised: CloudFormation rejects a template without resources (rule F0001)
    assert stack.node.children == []
    assert Token.is_unresolved(stack.account)
    assert Token.is_unresolved(stack.region)
