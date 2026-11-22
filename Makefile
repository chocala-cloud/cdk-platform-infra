CDK := npx --yes aws-cdk@2
DEV_PROFILE := avila-labs-dev
PROD_PROFILE := avila-labs-prod

.PHONY: install format check-format typecheck lint-arch conventions test test-infra coverage mutation synth check diff-dev deploy-dev diff-prod deploy-prod deploy-github-stack-dev deploy-github-stack-prod

install:
	uv sync --all-groups && uv run pre-commit install
format:
	uv run ruff format . && uv run ruff check --fix .
check-format:
	uv run pre-commit run --all-files
typecheck:
	uv run mypy
lint-arch:
	uv run lint-imports
conventions:
	uv run complexipy
test:
	uv run pytest tests
test-infra:
	uv run pytest tests/infra
coverage:
	uv run pytest tests/infra --cov

# One child: parallel forks share the jsii Node process and report false kills
mutation:
	rm -rf mutants && uv run mutmut run --max-children 1 $(MUTANTS) && uv run mutmut results
synth:
	$(CDK) synth --quiet
check: check-format typecheck lint-arch conventions coverage synth
diff-dev:
	$(CDK) diff 'Platform*-development' --profile $(DEV_PROFILE)

deploy-dev:
	$(CDK) deploy 'Platform*-development' --profile $(DEV_PROFILE)

diff-prod:
	$(CDK) diff 'Platform*-production' --profile $(PROD_PROFILE)

deploy-prod:
	$(CDK) deploy 'Platform*-production' --profile $(PROD_PROFILE)

deploy-github-stack-dev:
	$(CDK) deploy 'GithubAccessPlatform-development' --profile $(DEV_PROFILE)

deploy-github-stack-prod:
	$(CDK) deploy 'GithubAccessPlatform-production' --profile $(PROD_PROFILE)
