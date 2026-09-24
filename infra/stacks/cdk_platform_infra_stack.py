from typing import Any

from aws_cdk import Stack
from constructs import Construct


class CdkPlatformInfraStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs: Any) -> None:
        super().__init__(scope, construct_id, **kwargs)
        # Add your stack resources here

        # Create user pool cognito
        # Create dominio
        # Parametros SSM
