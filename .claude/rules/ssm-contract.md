---
paths:
  - "infra/stacks/**"
  - "tests/infra/stacks/**"
---

# Cross-repo contract

- SSM paths are written inline where the parameter is created:
  `f"/avila-labs/{environment_config.env_slug}/cdk-platform-infra/<area>/<name>"` — the producer is this
  repo, `env_slug` is `development|production`. Secrets Manager names use the same scheme without the leading
  slash.
- Every published path is pinned by an exact-equality assertion in its stack's test.
- Never rename or remove a published parameter without updating its consumers first.
- No CloudFormation exports (`CfnOutput(export_name=...)`) for values other repos consume.
- Values between this repo's own stacks in different regions: `cross_region_references=True`.

| Direction | Path                                                                                             | Consumer / producer                      |
| --------- | ------------------------------------------------------------------------------------------------ | ---------------------------------------- |
| publishes | `/avila-labs/<env-slug>/cdk-platform-infra/cognito/domain`                                       | cdk-bff-subscriptions                    |
| publishes | `/avila-labs/<env-slug>/cdk-platform-infra/cognito/issuer-url`                                   | cdk-bff-subscriptions                    |
| publishes | `/avila-labs/<env-slug>/cdk-platform-infra/cognito/user-pool-id`                                 | cdk-bff-subscriptions                    |
| publishes | `/avila-labs/<env-slug>/cdk-platform-infra/dns/zone-name`                                        | cdk-bff-subscriptions                    |
| publishes | `/avila-labs/<env-slug>/cdk-platform-infra/waf/origin-verify-mode`                               | cdk-bff-subscriptions                    |
| publishes | `/avila-labs/<env-slug>/cdk-platform-infra/waf/origin-verify-secret-name`                        | cdk-bff-subscriptions, web-subscriptions |
| publishes | `/avila-labs/<env-slug>/cdk-platform-infra/waf/amplify-web-acl-arn` (`none` when the WAF is off) | web-subscriptions                        |
| publishes | `/avila-labs/<env-slug>/cdk-platform-infra/acm/wildcard-certificate-arn`                         | none yet                                 |
| publishes | `/avila-labs/<env-slug>/cdk-platform-infra/cognito/user-pool-arn`                                | none yet                                 |
| publishes | `/avila-labs/<env-slug>/cdk-platform-infra/dns/zone-id`                                          | none yet                                 |
| publishes | `/avila-labs/<env-slug>/cdk-platform-infra/events/bus-arn`                                       | none yet                                 |
