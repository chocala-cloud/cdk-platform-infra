CDK := npx --yes aws-cdk@2
DEV_PROFILE := avila-labs-dev
PROD_PROFILE := avila-labs-prod

.PHONY: install format check-format lint typecheck conventions test mutation check synth diff-dev deploy-dev diff-prod deploy-prod deploy-github-stack-dev deploy-github-stack-prod

install:
	uv sync --all-groups
	uv run pre-commit install

format:
	uv run ruff format .
	uv run ruff check --fix .

check-format:
	uv run pre-commit run --all-files

lint:
	uv run ruff check .

typecheck:
	uv run mypy infra tests app.py

conventions:
	uv run complexipy

test:
	uv run pytest --cov

# One child: parallel forks share the jsii Node process and report false kills
mutation:
	rm -rf mutants
	uv run mutmut run --max-children 1 $(MUTANTS)
	uv run mutmut results

check: check-format typecheck conventions test synth

synth:
	$(CDK) synth --quiet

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
