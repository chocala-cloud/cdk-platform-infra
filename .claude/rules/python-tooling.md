---
paths:
  - "**/*.py"
  - "pyproject.toml"
  - "uv.lock"
---

# Python tooling

- The CDK code is the package `infra`. Never name a module `platform` (shadows the standard library).
- Dependencies: `uv add --group infra|test|dev <dep>`. Commit `uv.lock`. Never `pip install`.
- The architecture contracts live in `.importlinter` (`make lint-arch`): `infra.config` imports no CDK, no
  stack imports another (`infra.stacks.*`, so a new stack is covered without a change), `infra` never imports
  `tests`.
- `mypy --strict` clean. A `# type: ignore[code]` needs a one-line reason on the same line.
- `ruff format` and `ruff check` clean; line length 150.
