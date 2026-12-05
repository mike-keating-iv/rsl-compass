"""The database refuses rows that break the AGENTS.md rules, whatever code tries to write them.

Rows are inserted with plain SQL on purpose: these tests check the database's own
constraints, not the Python models (which would reject some bad values before the database
ever sees them).
"""

from typing import Any

import pytest
from sqlalchemy import Connection, text
from sqlalchemy.exc import IntegrityError


def insert(conn: Connection, table: str, **values: Any) -> int:
    columns = ", ".join(values)
    params = ", ".join(f":{name}" for name in values)
    sql = f"INSERT INTO {table} ({columns}) VALUES ({params}) RETURNING id"
    return int(conn.execute(text(sql), values).scalar_one())


def assert_rejected(conn: Connection, table: str, **values: Any) -> None:
    """The insert must fail. The savepoint keeps the test's transaction usable afterwards."""
    with pytest.raises(IntegrityError), conn.begin_nested():
        insert(conn, table, **values)


@pytest.fixture
def ids(conn: Connection) -> dict[str, int]:
    """One valid row of each parent table, for the rows under test to point at."""
    substance = insert(conn, "substance", name="Antimony", cas_rn="7440-36-0")
    group = insert(conn, "substance_group", name="Phthalates")
    version = insert(conn, "rsl_version", list="afirm", version="2025")
    lab = insert(conn, "lab", display_name="Lab A")
    method = insert(
        conn,
        "lab_method",
        lab_id=lab,
        method="ISO 17072-2",
        substance_id=substance,
        detection_limit_mgkg=1,
        matrix="polymer",
        measurand="total",
    )
    product = insert(conn, "product", name="Bright PET chip", type="polymer")
    batch = insert(conn, "proposal_batch", kind="lab_report", source_pdf="report.pdf")
    item = insert(conn, "proposal_item", batch_id=batch, payload="{}")
    return {
        "substance": substance,
        "group": group,
        "version": version,
        "method": method,
        "product": product,
        "item": item,
    }


def limit(ids: dict[str, int], **overrides: Any) -> dict[str, Any]:
    """A valid rsl_limit row; each test overrides the fields it wants to break."""
    row: dict[str, Any] = {
        "version_id": ids["version"],
        "substance_id": ids["substance"],
        "limit_raw": "50",
        "unit_raw": "mg/kg",
        "limit_value": 50,
        "limit_mgkg": 50,
        "applies_to": "article",
        "material_scope": "polymer",
        "measurand": "total",
        "basis": "each",
        "extracted_by": "human",
    }
    return row | overrides


def result(ids: dict[str, int], **overrides: Any) -> dict[str, Any]:
    """A valid test_result row (detected, 12.3 mg/kg)."""
    row: dict[str, Any] = {
        "product_id": ids["product"],
        "lab_method_id": ids["method"],
        "substance_id": ids["substance"],
        "report_id": "R-001",
        "value_raw": "12.3",
        "unit_raw": "mg/kg",
        "value_mgkg": 12.3,
        "is_nd": False,
        "extracted_by": "human",
    }
    return row | overrides


# --- Valid rows are accepted -------------------------------------------------------------


def test_valid_rows_are_accepted(conn: Connection, ids: dict[str, int]) -> None:
    insert(conn, "rsl_limit", **limit(ids))
    insert(conn, "test_result", **result(ids))
    insert(conn, "substance", name="Trade-name dye with no CAS number")  # cas_rn may be NULL


def test_released_is_a_valid_measurand(conn: Connection, ids: dict[str, int]) -> None:
    insert(conn, "rsl_limit", **limit(ids, measurand="released"))


# --- Fixed value lists -------------------------------------------------------------------


def test_unknown_list_name_is_rejected(conn: Connection) -> None:
    assert_rejected(conn, "rsl_version", list="AFIRM", version="2026")  # values are lower case
    assert_rejected(conn, "rsl_version", list="oekotex", version="2026")


def test_malformed_cas_number_is_rejected(conn: Connection) -> None:
    assert_rejected(conn, "substance", name="Bad", cas_rn="7440360")
    assert_rejected(conn, "substance", name="Bad", cas_rn="not-a-cas")


# --- rsl_limit ---------------------------------------------------------------------------


def test_limit_targets_exactly_one_substance_or_group(
    conn: Connection, ids: dict[str, int]
) -> None:
    assert_rejected(conn, "rsl_limit", **limit(ids, group_id=ids["group"]))  # both
    assert_rejected(conn, "rsl_limit", **limit(ids, substance_id=None))  # neither


def test_limit_without_a_number_needs_a_reason(conn: Connection, ids: dict[str, int]) -> None:
    assert_rejected(conn, "rsl_limit", **limit(ids, limit_value=None, limit_mgkg=None))
    insert(
        conn,
        "rsl_limit",
        **limit(
            ids,
            limit_raw="see note 4",
            limit_value=None,
            limit_mgkg=None,
            needs_review_reason="limit refers to a footnote",
        ),
    )


def test_non_mass_unit_keeps_value_without_mgkg(conn: Connection, ids: dict[str, int]) -> None:
    """µg/cm² is never converted (AGENTS.md), but the number itself is still stored."""
    insert(
        conn,
        "rsl_limit",
        **limit(ids, limit_raw="0.5", unit_raw="µg/cm²/week", limit_value=0.5, limit_mgkg=None),
    )


def test_sum_basis_needs_a_group(conn: Connection, ids: dict[str, int]) -> None:
    assert_rejected(conn, "rsl_limit", **limit(ids, basis="sum"))
    insert(conn, "rsl_limit", **limit(ids, basis="sum", substance_id=None, group_id=ids["group"]))


def test_ai_limit_needs_an_approved_proposal(conn: Connection, ids: dict[str, int]) -> None:
    assert_rejected(conn, "rsl_limit", **limit(ids, extracted_by="ai"))
    insert(conn, "rsl_limit", **limit(ids, extracted_by="ai", proposal_item_id=ids["item"]))


# --- test_result -------------------------------------------------------------------------


def test_not_detected_result_has_no_value(conn: Connection, ids: dict[str, int]) -> None:
    assert_rejected(conn, "test_result", **result(ids, is_nd=True))
    insert(
        conn,
        "test_result",
        **result(ids, value_raw="n.d.", value_mgkg=None, is_nd=True, reported_dl_mgkg=0.5),
    )


def test_detected_result_without_a_number_needs_a_reason(
    conn: Connection, ids: dict[str, int]
) -> None:
    assert_rejected(conn, "test_result", **result(ids, value_raw="trace", value_mgkg=None))


def test_ai_result_needs_an_approved_proposal(conn: Connection, ids: dict[str, int]) -> None:
    assert_rejected(conn, "test_result", **result(ids, extracted_by="ai"))


def test_negative_detection_limits_are_rejected(conn: Connection, ids: dict[str, int]) -> None:
    assert_rejected(
        conn,
        "test_result",
        **result(ids, value_mgkg=None, is_nd=True, reported_dl_mgkg=-1),
    )


# --- proposals ---------------------------------------------------------------------------


def test_decided_batch_needs_a_decision_time(conn: Connection) -> None:
    assert_rejected(
        conn, "proposal_batch", kind="rsl_change", source_pdf="afirm.pdf", status="approved"
    )


def test_confidence_is_between_zero_and_one(conn: Connection, ids: dict[str, int]) -> None:
    batch = insert(conn, "proposal_batch", kind="rsl_change", source_pdf="afirm.pdf")
    assert_rejected(conn, "proposal_item", batch_id=batch, payload="{}", confidence=1.5)
