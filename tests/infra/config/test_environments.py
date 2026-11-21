import pytest

from infra.config.environments import environments

pytestmark = pytest.mark.infra


def test_environments_are_keyed_by_name_with_their_slug() -> None:
    assert set(environments) == {"DEVELOPMENT", "PRODUCTION"}
    for key, config in environments.items():
        assert config.env == key
        assert config.env_slug == key.lower()


def test_accounts_and_regions() -> None:
    assert environments["DEVELOPMENT"].account == "068889454979"
    assert environments["PRODUCTION"].account == "792289066708"
    assert {config.region for config in environments.values()} == {"eu-west-1"}


def test_zones() -> None:
    assert environments["DEVELOPMENT"].zone.zone_name == "dev.chocala.cloud"
    assert environments["PRODUCTION"].zone.zone_name == "chocala.cloud"


def test_prod_delegates_exactly_the_dev_zone() -> None:
    delegations = environments["PRODUCTION"].zone.delegations

    assert [d.zone_name for d in delegations] == [environments["DEVELOPMENT"].zone.zone_name]


def test_dev_delegates_nothing() -> None:
    assert environments["DEVELOPMENT"].zone.delegations == ()


def test_waf_starts_disabled_everywhere() -> None:
    for config in environments.values():
        assert (config.waf.enabled, config.waf.origin_verify) == (False, "off")


def test_waf_rate_limits() -> None:
    development = environments["DEVELOPMENT"].waf
    production = environments["PRODUCTION"].waf

    assert (development.rate_limit, development.rate_window_sec) == (300, 60)
    assert (production.rate_limit, production.rate_window_sec) == (600, 60)


def test_cognito_custom_domain_is_enabled_everywhere() -> None:
    for config in environments.values():
        assert config.cognito.custom_domain_enabled is True


def test_ses_sends_dev_email_and_waits_for_production_access_in_prod() -> None:
    assert environments["DEVELOPMENT"].cognito.ses_email_enabled is True
    assert environments["PRODUCTION"].cognito.ses_email_enabled is False


def test_github_deploys_main_in_dev_and_owner_tags_in_prod() -> None:
    development = environments["DEVELOPMENT"].github
    production = environments["PRODUCTION"].github

    assert (development.deploy_ref, development.deploy_actor_id) == ("refs/heads/main", None)
    assert (production.deploy_ref, production.deploy_actor_id) == ("refs/tags/v*", "12084834")
