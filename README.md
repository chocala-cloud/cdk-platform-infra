# cdk-platform-infra

[![CI](https://github.com/chocala-cloud/cdk-platform-infra/actions/workflows/ci.yml/badge.svg)](https://github.com/chocala-cloud/cdk-platform-infra/actions/workflows/ci.yml)

The shared AWS base of [Chocala](https://github.com/chocala-cloud/ai-product-engineering-context): DNS,
certificates, sign-in with Amazon Cognito and its email, the WAF's origin secret and the event bus,
written with the AWS CDK in Python. Every other repository builds on what it publishes.

## Why it exists

Chocala is a SaaS where the members of an organization recognise each other with kudos. Its code is
split into repositories, each deploying its own part. Some resources belong to none of them and are
needed by all: the hosted zone, the certificate, the user pool. This repository owns them, so their
lifecycle does not depend on any one application.

It shares them in one direction only. Each stack publishes its identifiers in SSM Parameter Store, and
the other repositories read those parameters at deploy time; nothing here reads from them. The decisions
behind that shape:

- [ADR-001](https://github.com/chocala-cloud/ai-product-engineering-context/blob/main/decisions/ADR-001-separate-aws-accounts-per-environment.md):
  one AWS account per environment, development and production.
- [ADR-002](https://github.com/chocala-cloud/ai-product-engineering-context/blob/main/decisions/ADR-002-cross-repo-contracts-via-ssm-parameter-store.md):
  repositories share values through SSM Parameter Store, and the repository that controls a resource's
  lifecycle owns it.
- [ADR-011](https://github.com/chocala-cloud/ai-product-engineering-context/blob/main/decisions/ADR-011-hosted-zones-created-by-hand-imported-by-id.md):
  the hosted zones are created by hand and imported by ID; the CDK owns every record inside them.
- [ADR-003](https://github.com/chocala-cloud/ai-product-engineering-context/blob/main/decisions/ADR-003-authenticate-with-cognito-managed-login.md):
  people sign in through Cognito's managed login.

## Architecture

[![cdk-platform-infra: its six stacks, what each creates, and the repositories that read its parameters](.github/readme/architecture.drawio.svg)](.github/readme/architecture.drawio.svg)

The diagram shows what `main` deploys, read on 2026-12-06. Development and production are identical,
each in its own account. Every stack imports the hosted zone by its ID and publishes its identifiers
under `/avila-labs/<env-slug>/cdk-platform-infra/`.

- **`Platform`** imports the Route 53 hosted zone (`chocala.cloud` in production, `dev.chocala.cloud` in
  development) and, in production, writes the NS records that delegate the development zone.
- **`PlatformGlobal`**, in `us-east-1`, holds the wildcard certificate and the origin-verify secret,
  replicated to `eu-west-1`. It also holds the Amplify WAF web ACL, which is in code behind a switch
  that is off in both environments.
- **`PlatformAuth`** holds the Cognito user pool, its managed login at `auth.<zone>` on the wildcard
  certificate, and SES, which sends the sign-up and recovery email from `mail.<zone>` with SPF, DKIM and
  DMARC.
- **`PlatformCloudWatch`** draws the email-delivery dashboard; **`PlatformBus`** is the EventBridge bus
  for domain events, which nothing publishes on yet.
- **`GithubAccessPlatform`** holds the roles GitHub Actions assumes through OIDC to diff and deploy.

The whole system, current and target, is drawn in the context repository's
[AWS architecture](https://github.com/chocala-cloud/ai-product-engineering-context/blob/main/infrastructure/aws-architecture.md)
and [`architecture/`](https://github.com/chocala-cloud/ai-product-engineering-context/blob/main/architecture/README.md).
How each stack is built is described in its
[stack pattern](https://github.com/chocala-cloud/ai-product-engineering-context/blob/main/repos/cdk-platform-infra/patterns/platform-stack.md).

## Costs

Measured in AWS Cost Explorer for November 2026, in US dollars, per environment:

| Service and resource                                 | Development | Production |
| ---------------------------------------------------- | ----------: | ---------: |
| Route 53: the hosted zone                            |        0.50 |       0.51 |
| Secrets Manager: origin-verify and its replica       |        0.80 |       0.80 |
| Cognito, SES, EventBridge, ACM and the dashboard     |       <0.01 |      <0.01 |
| **This repository**                                  |    **1.30** |   **1.31** |
| The whole account, every repository and tax included |        4.56 |       4.49 |

The split is by service, because the `Project` tag on every stack is not yet a cost allocation tag, so
Cost Explorer cannot group by repository. Every figure but the last row is before tax.

## Getting started

Prerequisites: [mise](https://mise.jdx.dev), which installs the versions pinned in
[`mise.toml`](mise.toml) (Python 3.14, uv, and Node 22 for the CDK CLI).

```bash
mise install
make install    # uv sync and the pre-commit hooks
make check      # format, types, import contracts, complexity, tests with coverage, synth
```

Run `make install` from the main checkout rather than a worktree: the pre-commit hook is shared by every
worktree and pinned to the virtual environment that installed it. `make check` needs no AWS access.

Commands verified on 2026-12-06.

## Deploy

GitHub Actions deploys the `Platform*` stacks:

| When                               | Workflow                                         | What it does                                             |
| ---------------------------------- | ------------------------------------------------ | -------------------------------------------------------- |
| A pull request                     | [CI](.github/workflows/ci.yml)                   | `make check`                                             |
| A pull request                     | [CDK diff](.github/workflows/cdk-diff.yml)       | The development and production diffs, in the job summary |
| A merge to `main`                  | [Deploy DEV](.github/workflows/deploy-dev.yml)   | Tests, then deploys `Platform*-development`              |
| A `v*.*.*` tag pushed by the owner | [Deploy PROD](.github/workflows/deploy-prod.yml) | Tests, the diff, then deploys `Platform*-production`     |

- **Credentials.** The workflows assume the roles in `GithubAccessPlatform-<env-slug>` through GitHub
  OIDC; no AWS key is stored anywhere. The production role trusts only tags pushed by the owner.
- **Destructive changes** (a replacement or a deletion) fail in CI on purpose
  (`--require-approval destructive`) and are deployed from a workstation with `make deploy-dev` or
  `make deploy-prod`, through the AWS SSO profiles `avila-labs-dev` and `avila-labs-prod`. A new zone
  delegation also goes from a workstation, production first.
- **The access stacks** are never deployed by CI, which must not change the roles it runs as. The owner
  deploys them from a workstation: `make deploy-github-stack-dev` and `make deploy-github-stack-prod`.

## Usage

Other repositories read the parameters under `/avila-labs/<env-slug>/cdk-platform-infra/` at deploy
time: `dns/*`, `acm/*`, `waf/*`, `cognito/*` and `events/*`. Today
[`cdk-bff-subscriptions`](https://github.com/chocala-cloud/cdk-bff-subscriptions) reads the Cognito
parameters and the zone name, and [`web-subscriptions`](https://github.com/chocala-cloud/web-subscriptions)
reads the web ACL's ARN. Each parameter is defined next to the resource it describes, in
[`infra/stacks/`](infra/stacks). To read one:

```bash
aws ssm get-parameter --profile avila-labs-dev \
  --name /avila-labs/development/cdk-platform-infra/dns/zone-name \
  --query Parameter.Value --output text
```

## Tests

```bash
make test        # every test
make coverage    # the tests with the 100% coverage floor
make mutation    # mutation testing, slow
```

Two layers, mirroring [`infra/`](infra):

- **Configuration** ([`tests/infra/config/`](tests/infra/config)): each environment's values are valid,
  such as zone names, delegations and the WAF's limits.
- **Stacks** ([`tests/infra/stacks/`](tests/infra/stacks)): each stack's synthesized template has the
  resources, properties and SSM parameter names other repositories rely on. A change to a parameter's
  name fails here before it can break a consumer.

Around them, `make check` runs `mypy --strict`, the import contracts in [`.importlinter`](.importlinter)
and the complexity limits in [`complexipy.toml`](complexipy.toml). A new resource comes with its
configuration test and its template assertions.

## Security

- **No long-lived credentials.** CI uses GitHub OIDC roles; people use AWS SSO.
- **Secrets stay in AWS.** The origin-verify value is generated by Secrets Manager and never leaves it;
  nothing secret is committed.
- **Reporting a vulnerability:** use this repository's Security tab, _Report a vulnerability_, rather
  than a public issue.

## Contributing

Contributions are by invitation, and issues are welcome. Branches, commits and pull requests follow the
conventions in the context repository's
[`CONTRIBUTING.md`](https://github.com/chocala-cloud/ai-product-engineering-context/blob/main/CONTRIBUTING.md).
`.orca/new-worktree.sh` creates a worktree for a new branch with that naming.

## Status

Deployed in both environments. The WAF web ACL is built and switched off until there are real users.
The work in progress is tracked in this repository's
[issues](https://github.com/chocala-cloud/cdk-platform-infra/issues) and the organization's project.

## Licence

© 2026 Anderson Gonzalez. All rights reserved.
