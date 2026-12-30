QML_FILES := $(shell find src/dumb_ui/frontend -name '*.qml' | sort)

.PHONY: check lint format typecheck qmllint test

check: lint format-check typecheck qmllint test
	@echo "All checks passed."

lint:
	uv run ruff check src tests

format:
	uv run ruff format src tests

format-check:
	uv run ruff format --check src tests

typecheck:
	uv run basedpyright

qmllint:
	uv run pyside6-qmllint -I src/dumb_ui/frontend -I src/dumb_ui/frontend/components $(QML_FILES)

test:
	uv run pytest
