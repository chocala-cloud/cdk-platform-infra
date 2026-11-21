---
name: develop-infra-change
description: >
  The order to build an infrastructure change in this repo — config, stack, cross-repo contract,
  verification, cdk diff — up to the owner's approval of the production diff. Use when asked to add,
  change or remove an AWS resource, a stack, a config field or an SSM parameter in cdk-platform-infra
  (Route 53, ACM, Cognito, WAF, SSM), or to "implement" a plan or ticket that touches infra/ or app.py.
argument-hint: "[what to change]"
---

# Develop an infra change

The phases run in this order. Each ends in a command whose output you read before going on. Tests
are not part of this procedure: they follow the owner's approval (§7, `workflow.md`).

## 0. Load

1. Read every file the change touches **in full** with the Read tool: that loads its rules. Always
   also `infra/config/environments.py` and the stack that will own the resource.
2. Confirm the branch is not `main` (`git branch --show-current`). If it is, stop and say so.
3. State the assumptions in one block before writing: which stack owns the resource, which
   environments it applies to, which SSM paths it publishes or reads.

## 1. Config (only if dev and prod differ)

- A value that differs per environment becomes a field in `infra/config/environments.py`
  (`environment-config.md`): frozen dataclass, `tuple` for collections, validated in `__post_init__`
  with a `ValueError` whose message names the problem.
- A value equal in both environments stays a literal in the stack. No field "for flexibility"
  (`design/simplicity.md`).
- Add the value to `tests/support/factory/config.py`'s `create_config` with a `TEST_*` default, so the
  stack tests can build it later.

## 2. Stack

- Pick the stack: CloudFront-scope resources (certificates for CloudFront or Cognito domains,
  `CLOUDFRONT` web ACLs) go in `PlatformGlobalStack`; Cognito (the user pool and what it needs, like
  its SES identity) in `PlatformAuthStack`; dashboards in `PlatformCloudWatchStack`; everything else
  in `PlatformStack` (`cdk-resources.md`).
- Declare the resource linearly, top to bottom, in the stack's `__init__` (`cdk-stack-style.md`). No
  helper or custom construct before the third occurrence.
- Construct ID: a PascalCase noun naming the resource. On an existing resource, **never change it**.
- Stateful resources: `RemovalPolicy.RETAIN` and deletion protection.
- No `from_lookup`, `Fn.import_value`, environment variables or `boto3` (`cdk-synth.md`).

## 3. Cross-repo contract

For each value another repo consumes:

- An `ssm.StringParameter` with the inline path
  `/avila-labs/{environment_config.env_slug}/cdk-platform-infra/<area>/<name>` (`ssm-contract.md`).
- Renaming or removing a published parameter: stop and ask the owner. Its consumers change first.
- Name the consumer repo in your summary, so the owner can follow up there.

## 4. Verify

All of them, the output read in this session:

```bash
mise exec -- make format
mise exec -- make typecheck
mise exec -- make synth
mise exec -- uv run pytest
```

Existing tests that break are repaired as collateral (`testing-strategy.md` § A production change
repairs the tests it breaks), never deleted to go green. New tests are not written yet.

## 5. Self-review

Check the diff (`git diff`, plus new files) against the rules you loaded:

- `design/control-flow.md`: guard clauses, depth ≤ 2, one concern per function;
- `design/simplicity.md` and `cdk-stack-style.md`: linear, nothing extracted before the third use;
- `code-comments.md`: no comment that restates the code;
- `cdk-synth.md`: `grep -nE "from_lookup|import_value|os\.environ|getenv|boto3" infra/ app.py` has no
  hit;
- scope: `git status --short` shows only files this change needs.

## 6. cdk diff

Run `mise exec -- make diff-dev`. If the owner's SSO session has expired, ask them to run
`! aws sso login --profile avila-labs-dev` and retry. Summarise it:

- resources added, modified, **replaced** and **removed**, per stack;
- every replacement or removal flagged, with the property that causes it.

A replacement of a stateful resource or a removal of a published SSM parameter stops the procedure:
ask the owner.

## 7. Gate: the owner approves the production diff

Show the owner, in one message: the assumptions, `git diff --stat`, the `cdk diff` summary, anything
open. Stop there. When the owner approves, the tests follow with `generate-infra-tests`.

## Never

- Write tests before the owner approves the production diff.
- Deploy, commit or push (`workflow.md`).
- Change a construct ID or a published SSM path as a side effect.
