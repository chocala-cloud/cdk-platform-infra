---
name: generate-infra-tests
description: >
  Writes the tests of an approved infra change in this repo — aws_cdk.assertions tests on the
  synthesised template and rejection tests for infra/config validation — runs them under the run
  protocol and kills or justifies surviving mutants with mutmut. Use when the owner has approved a
  production diff and asks for its tests, or asks to create, add, repair or extend a test under
  tests/infra/, or a factory in tests/support/.
argument-hint: "[module under test]"
---

# Generate infra tests

Produces pytest tests under `tests/infra/`, mirroring `infra/`. The invariants they must meet are in
`.claude/rules/testing-strategy.md`; read it before writing anything. Templates for each case:
[patterns.md](patterns.md).

## Pre-flight

Stop and ask if any item fails:

- [ ] The owner has approved the production diff in this conversation. Implementing a change is not
      permission to test it (`workflow.md`).
- [ ] The module under test and its existing test module are read in full.
- [ ] The change is listed: every resource, property, SSM parameter and validation it adds, changes
      or removes (`git diff` against the branch base).
- [ ] Every value the tests need exists in `tests/support/factory/config.py`, or you will add it there.

## 1. Map the change to tests

One row per item of the change, before writing code:

| Change                                                  | Test                                        | Pattern |
| ------------------------------------------------------- | ------------------------------------------- | ------- |
| a new resource                                          | count pinned, properties asserted           | A       |
| a cloud-only property (removal policy, IAM, WAF action) | property asserted, or absence with guard    | A, C    |
| a new or renamed SSM parameter                          | the exact set of published names and values | B       |
| a new config field or validation                        | value kept, each rejection with `match=`    | D       |
| a new stack or environment in `app.py`                  | `test_app.py`'s stack table                 | E       |

A behaviour synth cannot answer goes to the not-covered table of `testing-strategy.md`, not to a test.

## 2. Write

Write **every** test of the map first, no run in between. Extend the factory; never build a config
inline. Use the module's function-scoped `template` fixture; add a fixture for each config
variant.

## 3. Run protocol

1. The full suite: `mise exec -- uv run pytest`.
2. Only the failing modules, in one invocation (`uv run pytest tests/infra/stacks/test_a.py
tests/infra/stacks/test_b.py`), until green.
3. The full suite once more.

A red test: re-derive the expectation from the template first (`testing-strategy.md`). Never relax
the assertion. A real defect in the stack → stop and show the owner the evidence; the fix goes back
through `develop-infra-change`.

## 4. Mutation testing

Run mutmut with `make mutation`, on the modules the change touched (a full run takes seconds, so
the whole of `infra/` is fine too):

```bash
mise exec -- make mutation MUTANTS='infra.stacks.platform_stack*'
mise exec -- uv run mutmut show '<mutant name>'
```

Always through `make mutation`, never a bare `mutmut run`. Two conditions keep its verdicts true,
both verified on this repo:

- `--max-children 1`: parallel forks share the jsii Node process and report mutants as killed that
  no test catches.
- Function-scoped `Template` fixtures (`testing-strategy.md`): with `scope="module"`, mutmut never
  runs the tests that reuse the fixture, and reports mutants as survived that a test catches.

For every surviving mutant:

- on a line the change touched → add or strengthen a test until it is killed, or justify it in one
  line (an equivalent mutant, with why);
- pre-existing, in a touched module → kill it when a test can do it without touching production code;
  otherwise list it.

Re-run on the same modules after adding tests. `mutants/` is gitignored; `make mutation` recreates
it on every run.

## 5. Gate

`mise exec -- make check` green. Then show the owner: the map of §1 with each row's test, the suite
count before and after, mutants killed / survived per module with every survivor kept and why, and
`git status --short`. Committing waits for the owner.

## Never

- Change production code to make a test pass. A test that needs it → stop and ask.
- `skip`, a relaxed assertion, `Match.not_` around `has_resource_properties`, an inline config.
- Commit or push.
