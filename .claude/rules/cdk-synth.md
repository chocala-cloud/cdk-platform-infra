---
paths:
  - "infra/**"
  - "app.py"
  - "cdk.json"
---

# CDK synth

- `make synth` works without AWS credentials. Never use `from_lookup`, `Fn.import_value` or any context lookup.
- Import hosted zones with `HostedZone.from_hosted_zone_attributes`. Never create `route53.HostedZone` or `route53.PublicHostedZone`.
- Never read config from environment variables or `.envrc`: one synth builds both environments.
