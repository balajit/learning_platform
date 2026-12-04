"""Static validation of the repository's LP Alembic revision chain."""

from pathlib import Path

from scripts.check_lp_migrations import validate_chain


def test_lp_migration_chain_has_expected_single_head() -> None:
    root = Path(__file__).parents[2]
    assert validate_chain(root / "alembic.lp" / "versions", "lp032") == "lp032"
