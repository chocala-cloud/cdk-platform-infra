import pytest
from aws_cdk import App

from infra.app_factory import add_platform_stacks
from infra.config.environments import environments

pytestmark = pytest.mark.infra


def test_app_creates_one_stack_per_environment() -> None:
    app = App()
    stacks = [add_platform_stacks(app, config) for config in environments.values()]

    assert sorted(
        (stack.stack_name, stack.account, stack.region, stack.termination_protection)
        for stack in stacks
    ) == [
        ("Platform-dev", "068889454979", "eu-west-1", False),
        ("Platform-prod", "792289066708", "eu-west-1", True),
    ]

    app.synth()
