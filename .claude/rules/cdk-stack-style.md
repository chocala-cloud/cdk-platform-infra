---
paths:
  - "infra/stacks/**"
---

# CDK stack style

- Stacks read top to bottom: `__init__` shows the steps in order. A long feature may move to one private
  method that builds that whole feature (`_create_waf_amplify()` creates the IP sets, the web ACL and its SSM
  parameter), called from `__init__` in its place.
- Inside the stack or that method, declare each resource explicitly, top to bottom: every rule, record and
  parameter is its own declaration with its properties visible. No helper modules for one-liners, no loops
  over tuples of (id, name, value), no builder function per item.
- A custom construct or helper only at the third occurrence of the same shape, counted across stacks, and
  only if the call site stays easier to read than the repetition (`design/simplicity.md`).
- Never change a deployed construct ID when refactoring: CloudFormation would replace the resource. A
  refactor is proven by an unchanged `make diff-prod`.
