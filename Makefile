.PHONY: sync contracts contract-check test snapshot-real snapshot-synthetic audio final-check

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

snapshot-real:
	uv run python -m services.ds2_ingest.agronit fields
	uv run python -m services.ds2_ingest.agronit fetch --start 2025-07-01 --end 2025-07-15
	uv run python -m services.ds2_ingest.agronit history --parcel O11.1 --start 2024-01-01 --end 2025-07-15
	uv run python -m services.preprocess.build_bundle \
		--input data/raw/agronit_2025-07-01_2025-07-15_1h.parquet \
		--config services/preprocess/parcels_agronit.yaml \
		--parcels O11.1,A49.1,D3.1,Z1.1 --hero O11.1 \
		--history data/raw/history_O11.1.json \
		--provenance data/raw/agronit_2025-07-01_2025-07-15_1h.provenance.json

snapshot-synthetic:
	uv run python -m services.preprocess.build_bundle

audio:
	uv run --with edge-tts python scripts/make_audio.py
	# Rebuild the bundle offline from cached data/raw so card.audio sha256/duration stay synced.
	uv run python -m services.preprocess.build_bundle \
		--input data/raw/agronit_2025-07-01_2025-07-15_1h.parquet \
		--config services/preprocess/parcels_agronit.yaml \
		--parcels O11.1,A49.1,D3.1,Z1.1 --hero O11.1 \
		--history data/raw/history_O11.1.json \
		--provenance data/raw/agronit_2025-07-01_2025-07-15_1h.provenance.json

final-check:
	./scripts/final_check.sh
