from aws_cdk import App

from infra.stacks.cdk_platform_infra_stack import CdkPlatformInfraStack

app = App()
CdkPlatformInfraStack(app, "CdkPlatformInfraStack")
app.synth()
