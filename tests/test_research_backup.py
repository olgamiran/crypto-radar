import pytest

from crypto_radar.research_backup import (
    COLLECTION_KEYS,
    export_research_backup,
    restore_research_backup,
    validate_research_backup,
)


def test_export_contains_all_supported_collections_and_data():
    state = {"yield_opportunity_cards": [{"name": "Demo"}], "apr_observations": [{"apr": 5}]}
    payload = export_research_backup(state)
    assert payload["format"] == "crypto-radar-research-backup"
    assert payload["version"] == 1
    assert payload["collections"]["yield_opportunity_cards"] == [{"name": "Demo"}]
    assert set(payload["collections"]) == set(COLLECTION_KEYS)


def test_restore_replaces_all_collections_after_validation():
    state = {"yield_opportunity_cards": [{"name": "Old"}]}
    payload = export_research_backup({"yield_opportunity_cards": [{"name": "New"}]})
    counts = restore_research_backup(state, payload)
    assert state["yield_opportunity_cards"] == [{"name": "New"}]
    assert state["apr_observations"] == []
    assert counts["yield_opportunity_cards"] == 1


@pytest.mark.parametrize("payload", [None, [], {}, {"format": "wrong", "version": 1, "collections": {}}])
def test_invalid_backup_is_rejected_without_changing_state(payload):
    state = {"yield_opportunity_cards": [{"name": "Keep"}]}
    with pytest.raises(ValueError):
        restore_research_backup(state, payload)
    assert state["yield_opportunity_cards"] == [{"name": "Keep"}]


def test_missing_or_extra_collection_is_rejected():
    payload = export_research_backup({})
    payload["collections"].pop("apr_observations")
    with pytest.raises(ValueError):
        validate_research_backup(payload)
    payload = export_research_backup({})
    payload["collections"]["unexpected"] = []
    with pytest.raises(ValueError):
        validate_research_backup(payload)


def test_oversized_collection_and_non_object_rows_are_rejected():
    payload = export_research_backup({})
    payload["collections"]["yield_opportunity_cards"] = [{"name": str(i)} for i in range(51)]
    with pytest.raises(ValueError):
        validate_research_backup(payload)
    payload = export_research_backup({})
    payload["collections"]["apr_observations"] = ["not-an-object"]
    with pytest.raises(ValueError):
        validate_research_backup(payload)



def test_export_includes_sha256_checksum_and_validates():
    payload = export_research_backup({"yield_opportunity_cards": [{"name": "Demo"}]})
    assert payload["checksum"]["algorithm"] == "sha256"
    assert len(payload["checksum"]["value"]) == 64
    assert validate_research_backup(payload)["yield_opportunity_cards"] == [{"name": "Demo"}]


def test_tampered_backup_is_rejected_without_restoring_partial_data():
    state = {"yield_opportunity_cards": [{"name": "Keep"}]}
    payload = export_research_backup({"yield_opportunity_cards": [{"name": "Original"}]})
    payload["collections"]["yield_opportunity_cards"][0]["name"] = "Tampered"
    with pytest.raises(ValueError, match="integrity check failed"):
        restore_research_backup(state, payload)
    assert state["yield_opportunity_cards"] == [{"name": "Keep"}]


def test_legacy_backup_without_checksum_remains_supported():
    payload = export_research_backup({"apr_observations": [{"apr": 4.2}]})
    payload.pop("checksum")
    assert validate_research_backup(payload)["apr_observations"] == [{"apr": 4.2}]


def test_invalid_checksum_metadata_is_rejected():
    payload = export_research_backup({})
    payload["checksum"]["algorithm"] = "md5"
    with pytest.raises(ValueError, match="checksum metadata"):
        validate_research_backup(payload)
