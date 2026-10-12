# Infra test patterns

Templates taken from the tests in this repo. Names and paths are examples.

## Module skeleton

```python
import pytest
from aws_cdk import Environment
from aws_cdk.assertions import Match, Template

from infra.config.environments import EnvironmentConfig
from infra.stacks.platform_stack import PlatformStack
from tests.support.cdk_app import create_app
from tests.support.factory.config import TEST_ACCOUNT, create_config

pytestmark = pytest.mark.infra


def _synth(config: EnvironmentConfig) -> Template:
    stack = PlatformStack(
        create_app(),
        f"Platform-{config.env_slug}",
        environment_config=config,
        env=Environment(account=TEST_ACCOUNT, region=config.region),
    )
    return Template.from_stack(stack)


@pytest.fixture
def dev() -> Template:
    return _synth(create_config())


@pytest.fixture
def parent() -> Template:
    return _synth(
        create_config(
            env="PRODUCTION",
            zone=create_zone(zone_name=TEST_PARENT_ZONE_NAME, delegations=(create_delegation(),)),
        )
    )
```

Fixtures are function-scoped (no `scope=`): `testing-strategy.md` explains why mutmut needs it.

## A — A resource and its properties

```python
def test_certificate_covers_the_zone_and_its_wildcard(template: Template) -> None:
    template.resource_count_is("AWS::CertificateManager::Certificate", 1)
    template.has_resource_properties(
        "AWS::CertificateManager::Certificate",
        {
            "DomainName": "*.dev.example.com",
            "SubjectAlternativeNames": ["dev.example.com"],
            "ValidationMethod": "DNS",
        },
    )
```

Stateful resource, policies at resource level (not under `Properties`):

```python
def test_user_pool_is_retained(template: Template) -> None:
    template.has_resource(
        "AWS::Cognito::UserPool",
        {"DeletionPolicy": "Retain", "UpdateReplacePolicy": "Retain"},
    )
```

## B — The published contract, by exact equality

```python
def _parameters(template: Template) -> dict[str, Any]:
    return {
        res["Properties"]["Name"]: res["Properties"]["Value"]
        for res in template.find_resources("AWS::SSM::Parameter").values()
    }


def test_publishes_the_ssm_contract(dev: Template) -> None:
    assert _parameters(dev) == {
        "/avila-labs/development/cdk-platform-infra/dns/zone-id": TEST_ZONE_ID,
        "/avila-labs/development/cdk-platform-infra/dns/zone-name": "dev.example.com",
        # … every parameter the stack publishes, nothing else
    }
```

Logical IDs, pinned so a renamed construct fails:

```python
def test_logical_ids_never_change(parent: Template) -> None:
    # Renaming a construct ID makes CloudFormation replace the resource
    assert set(parent.to_json()["Resources"]) == {
        "Delegation07D2B7234",
        "ZoneIdParameterB942C1BB",
        # … every resource of the stack
    }
```

## C — Absence and "every X has P", with a guard

```python
def test_zone_is_imported_not_created(dev: Template) -> None:
    dev.resource_count_is("AWS::Route53::HostedZone", 0)


def _as_list(value: str | list[str]) -> list[str]:
    return value if isinstance(value, list) else [value]


def test_no_policy_grants_every_action(template: Template) -> None:
    policies = template.find_resources("AWS::IAM::Policy")
    assert policies, "no IAM policy in the template: the assertion would be vacuous"

    actions = [
        action
        for policy in policies.values()
        for statement in policy["Properties"]["PolicyDocument"]["Statement"]
        for action in _as_list(statement["Action"])
    ]
    assert actions, "policies found but no actions extracted"
    assert "*" not in actions
```

Never:

```python
# ❌ passes as soon as one policy lacks the action
template.has_resource_properties("AWS::IAM::Policy", Match.not_(...))
```

## D — Config validation

```python
@pytest.mark.parametrize(
    "name_servers",
    [TEST_NAME_SERVERS[:3], (*TEST_NAME_SERVERS, "ns-5.awsdns-05.org")],
    ids=["three", "five"],
)
def test_delegation_requires_exactly_four_name_servers(name_servers: tuple[str, ...]) -> None:
    with pytest.raises(ValueError, match="a Route 53 zone has exactly 4 name servers"):
        create_delegation(name_servers=name_servers)


def test_waf_accepts_valid_cidrs() -> None:
    # arrange / act
    waf = create_waf(enabled=True, blocked_ipv4=("203.0.113.0/24",))

    # assert
    assert waf.blocked_ipv4 == ("203.0.113.0/24",)
```

A rejection test passes the bad value to the factory; the factory never validates on its own. Test
both sides of a boundary (`rate_limit=9` rejected, `rate_limit=10` accepted).

## E — The app

`tests/infra/test_app.py` uses the real `environments` and asserts the full table of stacks: name,
account, region, termination protection. A new stack or environment adds a row there.

## Factory

`tests/support/factory/config.py` has one factory function per config type, each with keyword-only
parameters defaulting to `TEST_*` constants. `create_config` composes the others:

```python
def create_waf(
    *,
    enabled: bool = False,
    origin_verify: OriginVerifyMode = "off",
    rate_limit: int = TEST_RATE_LIMIT,
    ...
) -> WafConfig:
    return WafConfig(enabled=enabled, origin_verify=origin_verify, rate_limit=rate_limit, ...)


def create_config(
    *,
    env: EnvironmentName = "DEVELOPMENT",
    env_slug: EnvironmentSlug | None = None,
    zone: ZoneConfig | None = None,
    waf: WafConfig | None = None,
) -> EnvironmentConfig:
    ...


create_config(waf=create_waf(enabled=True, origin_verify="insert"))
```

- A new config type adds its `create_<type>` and a parameter of that type to `create_config`.
- A new field adds a parameter to its type's factory only when a test varies it.
- A variation of an object already built: `dataclasses.replace(waf, rate_limit=500)`.
