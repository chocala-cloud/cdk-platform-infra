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
- Accounts, regions, zone IDs and name servers live only in `infra/config/dev.toml` / `prod.toml`. No such literals in Python (stacks, constructs or `environments.py`).
- Every TOML key is required and read through the loader in `environments.py` (`_require`, `_strings`, `_tables`, `_reject_unknown`). A new config field means: dataclass field, `_load_*` line, allowed-keys set, both TOML files, `make_config`, and a loader test.
- Never read config from environment variables or `.envrc`: one synth builds both environments.
- A new config field validates in `__post_init__`, raises `ValueError`, and gets a test for the rejection.

## Cross-repo contract

- Build SSM paths only through `ParameterNames` (`infra/config/parameters.py`). No `/avila-labs/...` literal elsewhere outside `tests/`.
- Never rename or remove a published parameter without updating its consumers first. `/avila-labs/<env>/waf/amplify-web-acl-arn` is read by web-subscriptions.
- No CloudFormation exports (`CfnOutput(export_name=...)`) for values other repos consume.
- Values between this repo's own stacks in different regions: `cross_region_references=True`.

## Resources

- Stateful resources (User Pool) keep `RemovalPolicy.RETAIN` and deletion protection in every environment.
- CloudFront-scope resources (certificates for CloudFront or Cognito custom domains, `CLOUDFRONT` web ACLs) go only in `PlatformEdgeStack` (us-east-1).
- Every stack calls `apply_tags`.

## Tests

- Every infra change ships with an assertion in `tests/infra/`. Each module declares `pytestmark = pytest.mark.infra`.
- Build configs with `tests.support.config_factory.make_config`. Only `test_environments.py` and `test_app.py` use the real `environments`.
- Build apps with `tests.support.cdk_app.make_app()` (feature flags from `cdk.json`). Never a bare `App()`: the tested template would differ from the deployed one.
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
