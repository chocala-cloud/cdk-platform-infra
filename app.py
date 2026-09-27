from aws_cdk import App, Environment

from infra.config.environments import environments
from infra.stacks.platform_stack import PlatformStack


def build_app() -> App:
    app = App()
    for config in environments.values():
        PlatformStack(
            app,
            f"Platform-{config.env_name}",
            config=config,
            env=Environment(account=config.account, region=config.region),
            termination_protection=config.termination_protection,
            description=f"Platform ({config.env_name}): DNS delegation and SSM contract",
        )
    return app


# `cdk synth` runs this file as a script; tests import build_app() instead
if __name__ == "__main__":
    build_app().synth()
