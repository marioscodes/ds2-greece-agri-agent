.PHONY: sync contracts contract-check test

sync:            ## install pinned deps
	uv sync

contracts:       ## regenerate fixtures + frontend/src/types/contracts.ts from contracts/models.py
	uv run python scripts/make_fixture.py
	uv run python scripts/gen_contracts_ts.py

contract-check:  ## fail if TS/fixtures are stale or shapes break
	uv run python scripts/gen_contracts_ts.py --check
	uv run pytest -q tests/test_contracts.py

test:
	uv run pytest -q
