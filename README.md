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
  for domain events, which nothing publishes on yet. Its archive keeps every event indefinitely, so a new
  consumer can replay the earlier ones; in development a rule also writes every event to the log group
  `/aws/events/chocala-web-event-bus-development`, because an archive can be replayed but not read.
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

| When                               | Workflow                                         | What it does                                                                            |
| ---------------------------------- | ------------------------------------------------ | --------------------------------------------------------------------------------------- |
| A pull request                     | [CI](.github/workflows/ci.yml)                   | `make check`                                                                            |
| A pull request                     | [CDK diff](.github/workflows/cdk-diff.yml)       | The development and production diffs, in the job summary                                |
| A merge to `main`                  | [Deploy DEV](.github/workflows/deploy-dev.yml)   | Tests, then deploys `Platform*-development`                                             |
| A `v*.*.*` tag pushed by the owner | [Deploy PROD](.github/workflows/deploy-prod.yml) | Waits for the owner's approval, then tests, the diff and deploys `Platform*-production` |

- **Credentials.** The workflows assume the roles in `GithubAccessPlatform-<env-slug>` through GitHub
  OIDC; no AWS key is stored anywhere. The production deploy waits for the owner's approval in the GitHub
  environment `production`, and its role trusts only the owner's runs in that environment.
- **Destructive changes** (a replacement or a deletion) fail in CI on purpose
  (`--require-approval destructive`) and are deployed from a workstation with `make deploy-dev` or
  `make deploy-prod`, through the AWS SSO profiles `avila-labs-dev` and `avila-labs-prod`. A new zone
  delegation also goes from a workstation, production first.
- **The access stacks** are never deployed by CI, which must not change the roles it runs as. The owner
  deploys them from a workstation: `make deploy-github-stack-dev` and `make deploy-github-stack-prod`.

## Turning the WAF on and off

The Amplify web ACL is off in both environments until there are real users. One line in
[`infra/config/environments.py`](infra/config/environments.py) turns it on. The web and the BFF pick up
the change the next time they deploy, with no code change of their own, because the CDK CLI never skips
a stack whose parameters come from SSM.

| `WafConfig`                                                   | Web ACL                                         | `web-subscriptions`      | `cdk-bff-subscriptions`                                        |
| ------------------------------------------------------------- | ----------------------------------------------- | ------------------------ | -------------------------------------------------------------- |
| `enabled=False, origin_verify="off"` (today)                  | none; `waf/amplify-web-acl-arn` is `none`       | no association           | checks nothing                                                 |
| `enabled=True, origin_verify="insert", rules_action="count"`  | inserts `x-amzn-waf-origin-verify`; rules count | attaches it to both apps | compares the header and logs `Origin header let through`       |
| `enabled=True, origin_verify="enforce", rules_action="block"` | inserts the header; rules block                 | attaches it to both apps | requires the header: a missing one is a 401, a wrong one a 403 |

`BlockSpoofedWafHeaders` and `BlockedIps` block in every mode. While the WAF is on, AWS WAF charges about
11 USD a month per environment, prorated by the hour: 5 for the web ACL and 1 for each of its six rules,
plus 0.60 per million requests ([AWS WAF pricing](https://aws.amazon.com/waf/pricing/)). Amplify may add its
own [firewall charge](https://docs.aws.amazon.com/amplify/latest/userguide/waf-pricing.html). `count` costs
the same as `block`; only `enabled=False` costs nothing.

Each repository deploys from a workstation:

| Repository              | Development                                                                                          | Production                                       |
| ----------------------- | ---------------------------------------------------------------------------------------------------- | ------------------------------------------------ |
| `cdk-platform-infra`    | `make deploy-dev`                                                                                    | `make deploy-prod`                               |
| `web-subscriptions`     | `pnpm exec cdk deploy ChocalaWebWaf-development --exclusively --profile avila-labs-dev`, in `infra/` | the same with `production` and `avila-labs-prod` |
| `cdk-bff-subscriptions` | `make package deploy-dev`                                                                            | `make package deploy-prod`                       |

The web deploys only the stack that attaches the web ACL, so nothing else in it changes. The BFF deploys
from the commit its environment already runs (`main` in development, the latest tag in production) and
builds its package first: `make deploy-*` ships whatever `dist/` already holds.

### Turning it on

Deploy in this order: **platform, web, BFF**. If the BFF requires the header before the web attaches the
web ACL, browsers get a 401 on `/api/*`. Today the web's deploy cannot attach it: see
[the web cannot attach both apps](#known-issue-the-web-cannot-attach-both-apps).

Without an attack in progress, go in two steps:

1. Set `enabled=True, origin_verify="insert", rules_action="count"`, then deploy the platform, the web and
   the BFF. Sign in and browse the app, then run the `insert` check below: no browser request should arrive
   without the header.
2. Set `origin_verify="enforce", rules_action="block"`, then deploy the platform and the BFF. Run the
   `enforce` checks.

Under attack, go straight to `enforce` and `block`, then deploy the platform, the web and the BFF. Production
deploys from a tag; to be quick, the owner runs `make deploy-prod` from a workstation, then merges the change
and tags it so that `main` matches production.

### Checks

```bash
PROFILE=avila-labs-dev ENV_SLUG=development APP=https://app.dev.chocala.cloud
API=$(aws ssm get-parameter --profile $PROFILE --query Parameter.Value --output text \
  --name /avila-labs/$ENV_SLUG/cdk-bff-subscriptions/api-url)

# insert and enforce: the web ACL is attached and blocks a forged header
curl -s -o /dev/null -w '%{http_code}\n' -H 'x-amzn-waf-origin-verify: forged' "$APP/api/auth/login"   # 403

# insert: no output means every browser request carried the header
aws logs filter-log-events --profile $PROFILE --query 'events[].message' --output text \
  --log-group-name /avila-labs/$ENV_SLUG/bff-subscriptions-authorization-lambda-log-group \
  --filter-pattern '"Origin header let through"' --start-time $(( ($(date +%s) - 900) * 1000 ))

# enforce: direct calls to the API are refused
curl -s -o /dev/null -w '%{http_code}\n' "$API/v1/identities/me"   # 401, no Lambda runs
curl -s -o /dev/null -w '%{http_code}\n' "$API/auth/login"         # 401
curl -s -o /dev/null -w '%{http_code}\n' -H 'x-amzn-waf-origin-verify: forged' \
  -H 'Cookie: __Host-avl-session=forged' "$API/v1/identities/me"   # 403
curl -s -o /dev/null -w '%{http_code}\n' "$APP/api/auth/login"     # 302: through the app it still works
```

In development, the app asks for its basic-auth credentials: add `-u <user>:<password>` to the calls to
`$APP`. In `insert`, the session authorizer only logs when its cache misses, once per cookie every five
minutes, so sign in with a fresh session. In `enforce`, sign in and open `/onboarding` in a browser: both
must work, and the web ACL's sampled requests show the traffic.

### Turning it off

1. Set `origin_verify="insert"`, then deploy the platform and the BFF. The WAF keeps inserting the header
   while the BFF stops requiring it.
2. Detach the web ACL from both Amplify apps by hand. CloudFormation cannot delete a web ACL that is still
   attached, and the attachment belongs to the web's stack:

   ```bash
   for app in $(aws amplify list-apps --profile $PROFILE --region eu-west-1 --output text \
     --query "apps[?starts_with(name, 'chocala-web-')].appArn"); do
     until aws wafv2 disassociate-web-acl --profile $PROFILE --region us-east-1 --resource-arn "$app"; do
       sleep 60
     done
     until [ "$(aws amplify get-app --profile $PROFILE --region eu-west-1 --app-id "${app##*/}" \
       --query app.wafConfiguration --output text)" = "None" ]; do
       sleep 15
     done
   done
   ```

3. Set `enabled=False, origin_verify="off"`, then deploy the platform, the web and the BFF. The platform
   deletes the web ACL and publishes `none`, the web drops its associations, and the BFF stops checking the
   header.

### Known issue: the web cannot attach both apps

Amplify throttles web ACL operations: right after one, it answers the next with `Rate exceeded` or
`429 Too Many Requests` and asks to wait a few minutes. The web's stack attaches both apps at once, so its
deploy fails and rolls back. Until it attaches them one at a time, attach them by hand in place of the web's
deploy, the subscriptions app first because it serves `/api/*` and the SSR:

```bash
ACL=$(aws ssm get-parameter --profile $PROFILE --region us-east-1 --query Parameter.Value --output text \
  --name /avila-labs/$ENV_SLUG/cdk-platform-infra/waf/amplify-web-acl-arn)
for name in chocala-web-subscriptions-$ENV_SLUG chocala-web-landing-$ENV_SLUG; do
  app=$(aws amplify list-apps --profile $PROFILE --region eu-west-1 --output text \
    --query "apps[?name=='$name'].appArn")
  until aws wafv2 associate-web-acl --profile $PROFILE --region us-east-1 --web-acl-arn "$ACL" --resource-arn "$app"; do
    sleep 60
  done
  until [ "$(aws amplify get-app --profile $PROFILE --region eu-west-1 --app-id "${app##*/}" \
    --query app.wafConfiguration.wafStatus --output text)" = "ASSOCIATION_SUCCESS" ]; do
    sleep 15
  done
done
```

Turning it off needs no workaround: its detach step is already by hand.

### Rehearsal

While the WAF is off, nothing exercises this path. Run the whole runbook on development, both steps on
and then off, whenever the Amplify rewrite, the BFF's authorizers or the Next.js version change. Deploy the
platform from a branch that is never merged: a merge to `main` redeploys development with the WAF off.
While development requires the header, signing in from a local `next dev` against development fails,
because the Next.js rewrite cannot add the header. Last rehearsed on development on 2026-12-06.

## Usage

Other repositories read the parameters under `/avila-labs/<env-slug>/cdk-platform-infra/` at deploy
time: `dns/*`, `acm/*`, `waf/*`, `cognito/*` and `events/*`. Today
[`cdk-bff-subscriptions`](https://github.com/chocala-cloud/cdk-bff-subscriptions) reads the Cognito
parameters, the zone name and the WAF's origin-verify mode and secret name, and
[`web-subscriptions`](https://github.com/chocala-cloud/web-subscriptions) reads the web ACL's ARN and the
secret name. Each parameter is defined next to the resource it describes, in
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
