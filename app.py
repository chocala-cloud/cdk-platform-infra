from aws_cdk import App, Environment

from infra.config.environments import GLOBAL_REGION, environments
from infra.stacks.github_access_stack import GithubAccessStack
from infra.stacks.platform_auth_stack import PlatformAuthStack
from infra.stacks.platform_bus_stack import PlatformBusStack
from infra.stacks.platform_cloudwatch_stack import PlatformCloudWatchStack
from infra.stacks.platform_global_stack import PlatformGlobalStack
from infra.stacks.platform_stack import PlatformStack


def build_app() -> App:
    app = App()
    for config in environments.values():
        global_stack = PlatformGlobalStack(
            app,
            f"PlatformGlobal-{config.env_slug}",
            environment_config=config,
            env=Environment(account=config.account, region=GLOBAL_REGION),
            cross_region_references=True,
            termination_protection=config.termination_protection,
            description=f"Platform global ({config.env}): wildcard certificate",
        )
        PlatformStack(
            app,
            f"Platform-{config.env_slug}",
            environment_config=config,
            env=Environment(account=config.account, region=config.region),
            termination_protection=config.termination_protection,
            description=f"Platform ({config.env}): DNS delegation and SSM contract",
        )
        auth_stack = PlatformAuthStack(
            app,
            f"PlatformAuth-{config.env_slug}",
            environment_config=config,
            certificate=global_stack.certificate,
            env=Environment(account=config.account, region=config.region),
            cross_region_references=True,
            termination_protection=config.termination_protection,
            description=f"Platform auth ({config.env}): Cognito user pool",
        )
        PlatformCloudWatchStack(
            app,
            f"PlatformCloudWatch-{config.env_slug}",
            environment_config=config,
            user_notification_log_group=auth_stack.user_notification_log_group,
            env=Environment(account=config.account, region=config.region),
            termination_protection=config.termination_protection,
            description=f"Platform CloudWatch ({config.env}): email dashboard",
        )
        PlatformBusStack(
            app,
            f"PlatformBus-{config.env_slug}",
            environment_config=config,
            env=Environment(account=config.account, region=config.region),
            termination_protection=config.termination_protection,
            description=f"Platform bus ({config.env}): event bus for domain events",
        )
        # Outside the Platform* selector: CI must never deploy the roles it runs as
        GithubAccessStack(
            app,
            f"GithubAccessPlatform-{config.env_slug}",
            environment_config=config,
            env=Environment(account=config.account, region=config.region),
            termination_protection=config.termination_protection,
            description=f"GitHub access ({config.env}): Actions deploy and diff roles",
        )
    return app


# `cdk synth` runs this file as a script; tests import build_app() instead
if __name__ == "__main__":
    build_app().synth()
