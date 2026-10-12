from dataclasses import dataclass

from infra.config.domain import validate_domain

ROUTE53_NAME_SERVER_COUNT = 4


@dataclass(frozen=True)
class Delegation:
    zone_name: str
    name_servers: tuple[str, ...]

    def __post_init__(self) -> None:
        validate_domain(self.zone_name)
        if len(self.name_servers) != ROUTE53_NAME_SERVER_COUNT:
            raise ValueError(
                f"{self.zone_name}: a Route 53 zone has exactly "
                f"{ROUTE53_NAME_SERVER_COUNT} name servers"
            )
        for name_server in self.name_servers:
            validate_domain(name_server.removesuffix("."))
