---
paths:
  - "infra/stacks/**"
  - "app.py"
---

# CDK resources

- Each environment has five `Platform*` stacks, named with the slug:
  - `Platform-<env-slug>`: DNS delegation and the SSM contract.
  - `PlatformGlobal-<env-slug>` (us-east-1): the certificate, the web ACL and its origin secret.
    CloudFront-scope resources (certificates for CloudFront or Cognito custom domains, `CLOUDFRONT` web ACLs)
    go only here.
  - `PlatformAuth-<env-slug>`: the Cognito user pool and its SES identity; stateful, kept apart from the
    stateless stacks.
  - `PlatformBus-<env-slug>`: the event bus, its archive and, in development only, a rule that logs every
    event.
  - `PlatformCloudWatch-<env-slug>`: dashboards; it receives the resources it draws from the other stacks, as
    weak references.
- `GithubAccessPlatform-<env-slug>` holds the GitHub Actions OIDC roles: outside the `Platform*` selector so
  CI never deploys the roles it runs as; deployed locally with `make deploy-github-stack-*`.
- Stateful resources keep `RemovalPolicy.RETAIN` in every environment: the user pool, which also keeps
  deletion protection, and the bus archive, which has none.
- Every stack tags itself with `Project` (`cdk-platform-infra`), `Environment` (`environment_config.env`:
  `DEVELOPMENT|PRODUCTION`) and `ManagedBy` (`cdk`) (three `Tags.of(self).add(...)` lines).
