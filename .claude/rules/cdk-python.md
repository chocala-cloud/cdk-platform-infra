---
paths:
  - "infra/**"
  - "tests/**"
  - "app.py"
  - "cdk.json"
  - "pyproject.toml"
---

# CDK in Python — cdk-platform-infra

Rationale: `docs/superpowers/specs/2026-09-24-platform-infra-foundation-design.md`.

## Synth

- Never use `from_lookup`, `Fn.import_value` or any context lookup. `make synth` must work without AWS credentials.
- Import hosted zones with `HostedZone.from_hosted_zone_attributes`. Never create `route53.HostedZone` or `route53.PublicHostedZone`.
- Accounts, regions, zone IDs and name servers live only in `infra/config/environments.py`. No such literals in stacks or constructs.
- Never read config from environment variables or `.envrc`: one synth builds both environments.
- A new config field validates in `__post_init__`, raises `ValueError`, and gets a test for the rejection.

## Cross-repo contract

- SSM paths are written inline where the parameter is created: `f"/avila-labs/{environmentConfig.env_slug}/cdk-platform-infra/<area>/<name>"` (`/avila-labs/<env-slug>/<producer-repo>/<area>/<name>`, with `env_slug` `development|production`; Secrets Manager names use the same scheme without the leading slash). Every published path is pinned by an exact-name assertion in the stack's test.
- Never rename or remove a published parameter without updating its consumers first. `/avila-labs/<env-slug>/cdk-platform-infra/waf/amplify-web-acl-arn` is read by web-subscriptions.
- No CloudFormation exports (`CfnOutput(export_name=...)`) for values other repos consume.
- Values between this repo's own stacks in different regions: `cross_region_references=True`.

## Code style

- Stacks read top to bottom: `__init__` shows the steps in order. A long feature may move to one private method that builds that whole feature (e.g. `_add_amplify_web_acl()` creates the IP sets, the web ACL and its SSM parameter), called from `__init__` in its place.
- Inside the stack or that method, declare each resource explicitly, top to bottom. No helper modules for one-liners, no loops over tuples of (id, name, value), no builder function per item (one per WAF rule, one per parameter).
- A custom construct or helper only when the same shape is used in 2+ places. Say why in one line.
- Never change a deployed construct ID when refactoring: CloudFormation would replace the resource. A refactor is proven by an unchanged `make diff-prod`.

## Resources

- Stateful resources (User Pool) keep `RemovalPolicy.RETAIN` and deletion protection in every environment.
- CloudFront-scope resources (certificates for CloudFront or Cognito custom domains, `CLOUDFRONT` web ACLs) go only in `PlatformGlobalStack` (us-east-1).
- Every stack tags itself with `Project`, `Environment` (`environmentConfig.env`: `DEVELOPMENT|PRODUCTION`) and `ManagedBy` (three `Tags.of(self).add(...)` lines).
- Stack names use the slug: `Platform-<env-slug>`, `PlatformGlobal-<env-slug>`.

## Tests

- Every infra change ships with an assertion in `tests/infra/`. Each module declares `pytestmark = pytest.mark.infra`.
- Build configs with `tests.support.factory.config.create_config`. Only `test_environments.py` and `test_app.py` use the real `environments`.
- Build apps with `tests.support.cdk_app.create_app()` (feature flags from `cdk.json`). Never a bare `App()` in stack tests: the tested template would differ from the deployed one. (`app.py`'s `build_app()` uses a bare `App()` on purpose: the CLI injects `cdk.json`'s context when it runs it.)
- Use structured matchers (`has_resource_properties`, `find_resources`, `resource_count_is`). No substring checks on rendered JSON.
- Absence: `has_resource_properties` passes when any one resource matches, so never wrap it in `Match.not_`. Use `resource_count_is(type, 0)`, or enumerate `find_resources` and assert the collection is non-empty before asserting over it.
- Coverage on `infra/` stays at or above 90 %.

## Python

- The package is `infra`. Never name a module `platform` (shadows the standard library).
- `mypy --strict` clean. A `# type: ignore[code]` needs a one-line reason on the same line.
- `ruff format` and `ruff check` clean; line length 100.
- Add dependencies with `uv add` (`--group test|dev` when not runtime) and commit `uv.lock`. Never `pip install`.

## AWS access

- SSO profiles only: `avila-labs-dev`, `avila-labs-prod`. PROD commands always pass `--profile avila-labs-prod`. Never add access keys.
