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


def test_prod_verifies_its_apex_for_google_search_console() -> None:
    verification = environments["PRODUCTION"].zone.google_site_verification

    assert verification == "google-site-verification=aQ1KO6iMo16LkemjTOiAweXU17UWZSj9obeeZ5rAhkc"


def test_dev_has_no_google_site_verification() -> None:
    assert environments["DEVELOPMENT"].zone.google_site_verification is None


def test_waf_starts_disabled_and_counting_everywhere() -> None:
    for config in environments.values():
        assert (config.waf.enabled, config.waf.origin_verify, config.waf.rules_action) == (False, "off", "count")


def test_waf_rate_limits() -> None:
    development = environments["DEVELOPMENT"].waf
    production = environments["PRODUCTION"].waf

    assert (development.rate_limit, development.rate_window_sec) == (300, 60)
    assert (production.rate_limit, production.rate_window_sec) == (600, 60)


def test_cognito_custom_domain_is_enabled_everywhere() -> None:
    for config in environments.values():
        assert config.cognito.custom_domain_enabled is True


def test_cognito_sends_email_through_ses_everywhere() -> None:
    for config in environments.values():
        assert config.cognito.ses_email_enabled is True


def test_only_dev_logs_bus_events() -> None:
    assert environments["DEVELOPMENT"].log_bus_events is True
    assert environments["PRODUCTION"].log_bus_events is False


def test_github_deploys_main_in_dev_and_owner_runs_approved_in_prod() -> None:
    development = environments["DEVELOPMENT"].github
    production = environments["PRODUCTION"].github

    assert (development.deploy_ref, development.deploy_environment, development.deploy_actor_id) == ("refs/heads/main", None, None)
    assert (production.deploy_ref, production.deploy_environment, production.deploy_actor_id) == (None, "production", "12084834")
