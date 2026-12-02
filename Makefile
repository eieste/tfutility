.PHONY: clean virtualenv test docker dist dist-upload

clean:
	find src tests -name '__pycache__' -type d -prune -exec rm -rf {} +
	rm -rf src/*.egg-info .pytest_cache .coverage coverage-report build dist

virtualenv:
	uv venv --allow-existing .venv
	uv pip install --python .venv/bin/python -e '.[dev]'

test:
	python -m pytest \
		-v \
		--cov=tfutility \
		--cov-report=term \
		--cov-report=html:coverage-report \
		tests/

docker:
	docker build -t tfutility:latest .

dist:
	python -m build

dist-upload:
	twine upload dist/*
