---
paths:
  - "infra/stacks/**"
  - "app.py"
---

# CDK resources

- Stateful resources (User Pool) keep `RemovalPolicy.RETAIN` and deletion protection in every environment.
- CloudFront-scope resources (certificates for CloudFront or Cognito custom domains, `CLOUDFRONT` web ACLs) go only in `PlatformGlobalStack` (us-east-1).
- Every stack tags itself with `Project`, `Environment` (`environmentConfig.env`: `DEVELOPMENT|PRODUCTION`) and `ManagedBy` (three `Tags.of(self).add(...)` lines).
- Stack names use the slug: `Platform-<env-slug>`, `PlatformGlobal-<env-slug>`.
