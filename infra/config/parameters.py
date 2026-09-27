from dataclasses import dataclass

from infra.config.environments import EnvironmentName


@dataclass(frozen=True)
class ParameterNames:
    env: EnvironmentName

    def _path(self, area: str, name: str) -> str:
        return f"/avila-labs/{self.env}/{area}/{name}"

    @property
    def zone_id(self) -> str:
        return self._path("dns", "zone-id")

    @property
    def zone_name(self) -> str:
        return self._path("dns", "zone-name")
