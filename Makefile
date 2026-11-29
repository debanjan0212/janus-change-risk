# The same commands run on a laptop and in CI.
.PHONY: install lint test lock check

install:  ## everything the checks need, by exact version and checksum
	pip install --require-hashes -r requirements.lock
	pip install --no-deps --no-build-isolation -e .

lint:
	ruff check .
	ruff format --check .
	janus validate

test:
	pytest -q

lock:  ## after changing dependencies in pyproject.toml (needs uv)
	uv pip compile pyproject.toml --extra dev --universal --generate-hashes --python-version 3.11 -o requirements.lock

check: lint test
