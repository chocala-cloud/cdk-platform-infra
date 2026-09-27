from aws_cdk import App

from infra.app_factory import add_platform_stacks
from infra.config.environments import environments

app = App()
for config in environments.values():
    add_platform_stacks(app, config)
app.synth()
