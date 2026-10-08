from typing import Any

from aws_cdk import Stack, Tags
from aws_cdk import aws_certificatemanager as acm
from aws_cdk import aws_route53 as route53
from aws_cdk import aws_ssm as ssm
from constructs import Construct

from infra.config.environments import EnvironmentConfig


class PlatformGlobalStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        config: EnvironmentConfig,
        **kwargs: Any,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        zone = route53.HostedZone.from_hosted_zone_attributes(
            self, "Zone", hosted_zone_id=config.zone.zone_id, zone_name=config.zone.zone_name
        )

        self.certificate = acm.Certificate(
            self,
            "WildcardCertificate",
            domain_name=f"*.{config.zone.zone_name}",
            subject_alternative_names=[config.zone.zone_name],
            validation=acm.CertificateValidation.from_dns(zone),
        )

        ssm.StringParameter(
            self,
            "WildcardCertificateArnParameter",
            parameter_name=f"/avila-labs/{config.env_name}/cdk-platform-infra/acm/wildcard-certificate-arn",
            string_value=self.certificate.certificate_arn,
        )

        Tags.of(self).add("Project", "cdk-platform-infra")
        Tags.of(self).add("Environment", config.env_name)
        Tags.of(self).add("ManagedBy", "cdk")
