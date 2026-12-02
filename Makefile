.PHONY: clean virtualenv test docker dist dist-upload audit

clean:
	find src tests -name '__pycache__' -type d -prune -exec rm -rf {} +
	rm -rf src/*.egg-info .pytest_cache .coverage coverage-report build dist

virtualenv:
	uv sync --locked --extra dev

test:
	uv run --locked --extra dev python -m pytest \
		-v \
		--cov=tfutility \
		--cov-report=term \
		--cov-report=html:coverage-report \
		tests/

docker:
	docker build -t tfutility:latest .

dist:
	uv build

dist-upload:
	twine upload dist/*

audit:
	uv audit --locked --python-version 3.13
	uv audit --locked --python-version 3.14
