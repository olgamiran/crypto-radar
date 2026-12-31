import pytest

from crypto_radar.research_backup import COLLECTION_KEYS
from crypto_radar.research_diff import compare_research_backups


def backup(**overrides):
    collections = {key: [] for key in COLLECTION_KEYS}
    collections.update(overrides)
    return {"format": "crypto-radar-research-backup", "version": 1,
            "exported_at": "2026-12-31T00:00:00+00:00", "collections": collections}


def test_identical_backups_have_no_changes():
    report = compare_research_backups(backup(yield_opportunity_cards=[{"name": "A"}]),
                                      backup(yield_opportunity_cards=[{"name": "A"}]))
    assert report["summary"] == {"added": 0, "removed": 0, "unchanged": 1}
    assert report["differences"] == []


def test_add_remove_and_modified_records_are_reported_as_multiset_changes():
    before = backup(yield_opportunity_cards=[{"name": "old"}, {"name": "keep"}])
    after = backup(yield_opportunity_cards=[{"name": "new"}, {"name": "keep"}])
    report = compare_research_backups(before, after)
    assert report["summary"] == {"added": 1, "removed": 1, "unchanged": 1}
    assert [row["change"] for row in report["differences"]].count("Added") == 1
    assert [row["change"] for row in report["differences"]].count("Removed") == 1


def test_duplicate_rows_are_counted_not_collapsed():
    before = backup(apr_observations=[{"apr": 5}, {"apr": 5}])
    after = backup(apr_observations=[{"apr": 5}])
    report = compare_research_backups(before, after)
    assert report["summary"]["removed"] == 1
    assert report["summary"]["unchanged"] == 1


def test_invalid_backup_is_rejected():
    with pytest.raises(ValueError):
        compare_research_backups({}, backup())
