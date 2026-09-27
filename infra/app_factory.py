from aws_cdk import App, Environment

from infra.config.environments import EnvironmentConfig
from infra.stacks.platform_stack import PlatformStack


def add_platform_stacks(app: App, config: EnvironmentConfig) -> PlatformStack:
    return PlatformStack(
        app,
        f"Platform-{config.name}",
        config=config,
        env=Environment(account=config.account, region=config.region),
        termination_protection=config.termination_protection,
        description=f"Platform ({config.name}): DNS delegation and SSM contract",
    )
