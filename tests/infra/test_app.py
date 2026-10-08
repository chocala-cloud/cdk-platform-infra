import pytest
from aws_cdk import Stack

from app import build_app

pytestmark = pytest.mark.infra


def test_app_creates_both_stacks_for_every_environment() -> None:
    app = build_app()
    stacks = [child for child in app.node.children if isinstance(child, Stack)]

    assert sorted(
        (stack.stack_name, stack.account, stack.region, stack.termination_protection)
        for stack in stacks
    ) == [
        ("Platform-dev", "068889454979", "eu-west-1", False),
        ("Platform-prod", "792289066708", "eu-west-1", True),
        ("PlatformGlobal-dev", "068889454979", "us-east-1", False),
        ("PlatformGlobal-prod", "792289066708", "us-east-1", True),
    ]

    app.synth()
