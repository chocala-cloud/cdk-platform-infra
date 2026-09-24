# cdk-platform-infra

Shared platform infrastructure for chocala.cloud (DNS, certificates, Cognito, WAF), written with the
AWS CDK in Python. Other repos will consume it only through SSM Parameter Store.

Status: project base only — tooling and an empty `CdkPlatformInfraStack`. The infrastructure is built
step by step following the local guide in `docs/feature/platform-infra-foundation/` (`docs/` is not
versioned).

## Setup

Tooling comes from `mise.toml` (uv, and node for the CDK CLI):

```bash
mise install
make install        # uv sync + pre-commit hooks
```

Run `make install` from the main checkout, not from a worktree: the pre-commit hook is shared by every
worktree and pinned to the venv that installed it.

## Commands

```bash
make check          # format check, mypy --strict, tests with coverage, synth
make test
make synth          # no AWS access needed
make diff-dev       # profile avila-labs-dev
make deploy-dev
make diff-prod      # profile avila-labs-prod
make deploy-prod
```
