MODE ?= scan
K ?= 5

.PHONY: install test lint fmt run

install:
	pip install -e .[dev]

test:
	pytest -q

lint:
	ruff check .
	black --check .

fmt:
	python -m ruff check --fix .
	black .

run:
	python -m scoapseq.cli $(FILE) --mode $(MODE) --k $(K)
