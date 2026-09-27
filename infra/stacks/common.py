from aws_cdk import Tags
from aws_cdk import aws_route53 as route53
from constructs import Construct

from infra.config.environments import EnvironmentName, ZoneConfig


def import_zone(scope: Construct, zone: ZoneConfig) -> route53.IHostedZone:
    return route53.HostedZone.from_hosted_zone_attributes(
        scope, "Zone", hosted_zone_id=zone.zone_id, zone_name=zone.zone_name
    )


def apply_tags(scope: Construct, env_name: EnvironmentName) -> None:
    Tags.of(scope).add("Project", "cdk-platform-infra")
    Tags.of(scope).add("Environment", env_name)
    Tags.of(scope).add("ManagedBy", "cdk")
