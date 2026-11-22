---
paths:
  - "tests/**"
  - "docs/**/*.md"
---

# Testing conventions

The invariants every test in this repo keeps. Tests for a production change are written after the owner
approves its `cdk diff` (`workflow.md`).

## Layers

| Layer    | Directory / marker      | What it tests                                                   | Doubles                                  |
| -------- | ----------------------- | --------------------------------------------------------------- | ---------------------------------------- |
| infra    | `tests/infra` / `infra` | the synthesised templates and the validation in `infra/config/` | none: synth is pure                      |
| mutation | `make mutation`         | that the infra tests notice changes                             | mutmut (`--max-children 1` for CDK code) |

The platform has no Lambda code, so it has no unit, integration, functional or packaging layer. import-linter
keeps `infra.config` free of the CDK, the stacks independent of each other and `infra` free of `tests`.

## Naming and structure

- A test module mirrors its module: `tests/infra/<path>/test_<file>.py` for `infra/<path>/<file>.py`. Each
  declares `pytestmark = pytest.mark.infra`.
- Test name: `test_<subject>_<behaviour>` in plain English (`test_zone_is_imported_not_created`). Never
  `test_should_*`, never a number, never a layer suffix: the marker says the layer.
- One behaviour per test, arrange / act / assert separated by a blank line.
- Tests are independent of order: pytest-randomly shuffles them on every run.
- `@pytest.mark.parametrize` gets `ids=` when the values do not explain the case.

## Inputs and expected values

- Config objects come from the factories in `tests/support/factory/config.py` (`create_config`,
  `create_zone`, `create_waf`, ...), one per config type, keyword-only, with `TEST_*` defaults. Never call a
  config type (`ZoneConfig(...)`, `EnvironmentConfig(...)`) in a test. A rejection test passes the bad value
  to the factory.
- A variation of an object already built is `dataclasses.replace(obj, field=value)`; a field the tests vary
  repeatedly becomes a factory parameter. A new config type gets its factory in the same change; a new field
  gets a parameter only when a test varies it.
- Expected outputs are written **literally** (an SSM path, a `DomainName`, an IAM statement), so the test
  pins the contract instead of recomputing it.
- Only `test_environments.py` and `test_app.py` use the real `environments`.

## Infra tests

- Build apps with `tests.support.cdk_app.create_app()` (feature flags from `cdk.json`), never a bare `App()`:
  the tested template would differ from the deployed one. `app.py`'s `build_app()` uses a bare `App()` on
  purpose: the CLI injects `cdk.json`'s context.
- The synthesised `Template` is a function-scoped fixture, one per config variant; never `scope="module"`
  (mutmut maps mutants to the tests that build the stack).
- Each stack module has `test_logical_ids_never_change` with the exact set of logical IDs: a renamed
  construct ID replaces the resource.
- A published contract (the SSM parameters a stack writes) is asserted by exact equality.
- Every cloud-only property is asserted: IAM actions and resource ARNs (no `*`),
  `DeletionPolicy`/`UpdateReplacePolicy` and deletion protection on stateful resources, WAF scope, rules and
  default action.
- `resource_count_is` pins the count of each resource type a stack owns.
- Every change ships with its tests: each resource it adds has its count and properties asserted, each
  validation a rejection test (both sides of a boundary), and a new stack or environment its row in the stack
  table of `test_app.py`.

## Assertions

- Plain `assert`; structured template matchers (`has_resource_properties`, `find_resources`,
  `resource_count_is`, `Match.object_like`); no substring checks on `to_json()`. No `unittest.mock`,
  `monkeypatch` or patched AWS clients: synth is pure, so there is nothing to double.
- Never wrap `has_resource_properties` in `Match.not_`: it passes when any one resource matches. For "none
  has P" use `resource_count_is(type, 0)`; for "every X has P" enumerate `find_resources`. Every negative or
  enumerating assertion carries a guard proving its subject was found
  (`assert policies, "no policy on the role"`).
- A test that cannot fail (`assert True`, an assertion over an empty collection, a `parametrize` over a list
  that can be empty) is a defect.
- `pytest.raises` always has `match=`.
- `xfail` only with `strict=True` and a `reason`. Never `skip` to make a build pass.

## Not covered locally

Verified after `make deploy-dev`, never claimed by a local test. A behaviour synth cannot answer goes here,
not into a test.

| Behaviour                                   | Why synth cannot answer               |
| ------------------------------------------- | ------------------------------------- |
| IAM enforcement                             | no local emulator enforces IAM        |
| Certificate DNS validation completes        | ACM validates against live DNS        |
| NS delegation resolves                      | needs public DNS                      |
| WAF blocks or allows a request              | evaluated at the edge                 |
| Cognito custom domain and hosted UI respond | depends on certificate and CloudFront |

## Red tests, coverage and mutation

- A red test means the expectation is suspect first: re-derive it from the synthesised template (`cdk.out/`
  or `template.to_json()`). Never relax an assertion, widen a matcher or skip to turn it green. A real defect
  in the stack stops the work: show the owner the evidence, never change production code to make a test pass.
- Run the full suite, then only the failing modules in one invocation until green, then the full suite once
  more.
- A production change repairs the tests it breaks, as collateral: fix the call, no new scenarios in the same
  pass. A deleted resource deletes its assertions; a moved one moves them.
- Coverage stays at or above `fail_under` in `.coveragerc.toml` (a ratchet: raise it, never lower it).
- Mutation runs through `make mutation` (`MUTANTS='infra.stacks.platform_stack*'` narrows it,
  `uv run mutmut show <mutant>` shows one), never a bare `mutmut run`: parallel forks share the jsii Node
  process and report mutants as killed that no test catches.
- Surviving mutants on changed lines are killed with a test or justified in the PR: an equivalent mutant (a
  CDK default written explicitly, the construct ID of an imported resource) with why. Survivors already there
  in a touched module are killed when a test can do it without touching production code, otherwise listed.
- The tests are done when `make check` is green. The owner then sees each changed item with its test, the
  suite count before and after, and every survivor kept with why.
