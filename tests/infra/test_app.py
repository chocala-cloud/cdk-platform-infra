import pytest
from aws_cdk import Stack

from app import build_app

pytestmark = pytest.mark.infra


def test_app_creates_every_stack_for_every_environment() -> None:
    app = build_app()
    stacks = [child for child in app.node.children if isinstance(child, Stack)]

    assert sorted(
        (stack.stack_name, stack.account, stack.region, stack.termination_protection)
        for stack in stacks
    ) == [
        ("GithubAccessPlatform-development", "068889454979", "eu-west-1", False),
        ("GithubAccessPlatform-production", "792289066708", "eu-west-1", True),
        ("Platform-development", "068889454979", "eu-west-1", False),
        ("Platform-production", "792289066708", "eu-west-1", True),
        ("PlatformAuth-development", "068889454979", "eu-west-1", False),
        ("PlatformAuth-production", "792289066708", "eu-west-1", True),
        ("PlatformBus-development", "068889454979", "eu-west-1", False),
        ("PlatformBus-production", "792289066708", "eu-west-1", True),
        ("PlatformCloudWatch-development", "068889454979", "eu-west-1", False),
        ("PlatformCloudWatch-production", "792289066708", "eu-west-1", True),
        ("PlatformGlobal-development", "068889454979", "us-east-1", False),
        ("PlatformGlobal-production", "792289066708", "us-east-1", True),
    ]

    app.synth()
