import pytest

from infra.config.environments import EnvironmentName
from infra.config.parameters import ParameterNames

pytestmark = pytest.mark.infra


@pytest.mark.parametrize("env", ["dev", "prod"])
def test_paths_are_namespaced_by_environment(env: EnvironmentName) -> None:
    assert ParameterNames(env).zone_id == f"/avila-labs/{env}/dns/zone-id"


def test_every_published_path() -> None:
    names = ParameterNames("dev")
    assert {
        names.zone_id,
        names.zone_name,
    } == {
        "/avila-labs/dev/dns/zone-id",
        "/avila-labs/dev/dns/zone-name",
    }
