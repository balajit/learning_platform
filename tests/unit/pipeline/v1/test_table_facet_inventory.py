from learning_platform.pipeline.v1.inventory.source_observation_index import (
    _facet_location,
)


def test_table_attempt_collection_has_page_scoped_archive_identity() -> None:
    section, path = _facet_location("page", 3, "tables")

    assert section == "page_observations"
    assert path == "/2/tables/attempts"
