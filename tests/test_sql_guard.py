import pytest

from app.sql_guard import validate_sql


def test_select_allowed():

    sql = (
        "SELECT COUNT(*) "
        "FROM invoices_clean"
    )

    assert (
        validate_sql(sql)
        .startswith("SELECT")
    )


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM invoices_clean",
        "DROP TABLE invoices_clean",
        "SELECT * FROM secrets",
        "SELECT 1; DELETE FROM invoices_clean",
    ],
)
def test_unsafe_sql_rejected(sql):

    with pytest.raises(ValueError):

        validate_sql(sql)