# cdk-platform-infra — AI Developer Guide

Shared AWS platform infrastructure for avila-labs, in AWS CDK v2 with Python 3.13: DNS zones and
delegation, the wildcard certificate, the Amplify web ACL with its origin-verify secret, and the SSM
parameters other repos consume. Two accounts (dev,
prod), one synth builds both.

## Essential reading

1. This file — layout, commands, where each convention lives.
2. `.claude/rules/` — the conventions. Rules without `paths` load in every session; the rest load when
   a matching file is read. **Read a file of the area before writing in it**, so its rules load.
3. `.claude/skills/` — the procedures:
   - `develop-infra-change` — the order to build an infra change in, up to the owner's approval of the
     production diff
   - `generate-infra-tests` — the tests of an approved change: templates, factories, run protocol,
     mutation testing

## Layout

```
app.py                       # builds every stack for every environment; `cdk synth` runs it
infra/
├── config/
│   ├── environments.py      # the real values (accounts, regions, zones): the only place for those literals
│   ├── environment.py       # EnvironmentConfig, EnvironmentName, EnvironmentSlug
│   ├── zone.py              # ZoneConfig
│   ├── delegation.py        # Delegation
│   ├── waf.py               # WafConfig, OriginVerifyMode
│   ├── cognito.py           # CognitoConfig
│   ├── github.py            # GithubConfig: which ref and actor may deploy from Actions
│   └── domain.py            # validate_domain, shared by zone and delegation
└── stacks/
    ├── platform_stack.py         # Platform-<env>, the environment's region
    ├── platform_auth_stack.py    # PlatformAuth-<env>, the environment's region (Cognito, SES)
    ├── platform_bus_stack.py     # PlatformBus-<env>, the environment's region (event bus)
    ├── platform_cloudwatch_stack.py  # PlatformCloudWatch-<env>, the environment's region (dashboards)
    ├── platform_global_stack.py  # PlatformGlobal-<env>, us-east-1 (CloudFront scope)
    └── github_access_stack.py    # GithubAccessPlatform-<env>: Actions OIDC roles, deployed locally only
tests/
├── infra/                   # assertions on synthesised templates, mirrors infra/
└── support/                 # create_app() and config factories
.github/workflows/           # CI, CDK diff on pull requests, Deploy DEV (main), Deploy PROD (v*.*.* tag)
```

## Commands

| Command                                  | What it does                                               |
| ---------------------------------------- | ---------------------------------------------------------- |
| `make install`                           | `uv sync --all-groups` and the pre-commit hook             |
| `make format`                            | `ruff format` + `ruff check --fix`                         |
| `make typecheck`                         | `mypy` (strict) on `infra`, `tests`, `app.py`              |
| `make test`                              | `pytest --cov` (fails under the coverage floor)            |
| `make conventions`                       | complexipy: cognitive complexity of `infra/` and `app.py`  |
| `make mutation`                          | mutmut on `infra/` (`MUTANTS='infra.stacks.x*'` to narrow) |
| `make synth`                             | `cdk synth --quiet`, no AWS credentials needed             |
| `make check`                             | format check, types, complexity, tests, synth: as in CI    |
| `make diff-dev` / `make diff-prod`       | `cdk diff` against the account, SSO profile                |
| `make deploy-dev` / `make deploy-prod`   | owner only (`.claude/rules/workflow.md`)                   |
| `make deploy-github-stack-dev` / `-prod` | owner only: the GitHub Actions roles                       |

Tooling runs through mise (`mise exec -- <cmd>`) when `uv` or `node` are not on the `PATH`.

## Where conventions live

| Area                                            | Rule                                                                    |
| ----------------------------------------------- | ----------------------------------------------------------------------- |
| Working agreements: commits, deploys, approvals | `workflow.md`, `git.md`                                                 |
| Synth determinism                               | `cdk-synth.md`                                                          |
| Stack code style, construct IDs                 | `cdk-stack-style.md`                                                    |
| Removal policies, regions, tags                 | `cdk-resources.md`                                                      |
| SSM parameters other repos read                 | `ssm-contract.md`                                                       |
| `infra/config/`                                 | `environment-config.md`                                                 |
| Tests                                           | `testing-strategy.md` (invariants) + `generate-infra-tests` (procedure) |
| Python tooling                                  | `python-tooling.md`                                                     |
| AWS access                                      | `aws-access.md`                                                         |
| GitHub workflows (`.github/`)                   | `github-workflows.md`                                                   |
| Code shape                                      | `design/*.md`, `code-comments.md`                                       |

## Important reminders

- Do what is asked; nothing more, nothing less.
- Never create files (especially `*.md`) unless the task needs them. Prefer editing an existing file.
- `docs/` is local (gitignored): specs, plans and learning guides live there and are never committed.
