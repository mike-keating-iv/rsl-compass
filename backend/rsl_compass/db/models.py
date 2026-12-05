"""SQLAlchemy models: one class per table.

Rules from AGENTS.md that the database itself enforces, so a bug can't break them:
- raw next to normalised: every limit and result keeps what the source printed (rule 3);
- never silently drop: a row without a usable number must say why (rule 4);
- AI rows only through approval: an AI-extracted row must point at its proposal item (rule 2).

Every number that is a limit, result or detection limit is NUMERIC (Python `Decimal`), never float.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    ARRAY,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from rsl_compass.db.base import Base, text_enum
from rsl_compass.db.enums import (
    AppliesTo,
    Basis,
    Decision,
    ExtractedBy,
    MaterialScope,
    Matrix,
    Measurand,
    ProposalKind,
    ProposalStatus,
    RslList,
)

# Precision for mg/kg values: up to 9,999,999,999 with 6 decimals covers 1 µg/kg to 100 %.
MGKG = Numeric(16, 6)

# A CAS number is 2-7 digits, 2 digits, 1 check digit. The checksum is validated in Python
# (ingest), because a CHECK constraint that computes it would be hard to read.
CAS_FORMAT = r"cas_rn ~ '^[0-9]{2,7}-[0-9]{2}-[0-9]$'"

# "Exactly one of substance or group" (PLAN.md section 0): a limit or a lab method is about
# either one substance or a whole group, never both and never neither.
ONE_TARGET = "num_nonnulls(substance_id, group_id) = 1"

# AGENTS.md rule 2: an AI-extracted row only exists because a person approved its proposal.
AI_NEEDS_PROPOSAL = "extracted_by = 'human' OR proposal_item_id IS NOT NULL"


# --- Chemistry -------------------------------------------------------------------------


class Substance(Base):
    __tablename__ = "substance"
    __table_args__ = (CheckConstraint(CAS_FORMAT, name="cas_rn_format"),)

    # Internal id, not the CAS number: some substances (trade-name dyes, some PFAS) have
    # no CAS number, and inventing one would break "never guess". Decided 2026-12-05.
    id: Mapped[int] = mapped_column(primary_key=True)
    cas_rn: Mapped[str | None] = mapped_column(String(12), unique=True)
    name: Mapped[str] = mapped_column(Text)
    synonyms: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    formula: Mapped[str | None] = mapped_column(Text)
    smiles: Mapped[str | None] = mapped_column(Text)
    ghs_hazards: Mapped[list[Any] | None] = mapped_column(JSONB)
    # Where identity and hazard data came from, e.g. {"pubchem_cid": 6623, "cas": true}.
    source_ids: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")


class SubstanceGroup(Base):
    __tablename__ = "substance_group"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Text, unique=True)
    description: Mapped[str | None] = mapped_column(Text)


class GroupMember(Base):
    """Expands a group into its substances. The two-column primary key prevents duplicates."""

    __tablename__ = "group_member"

    group_id: Mapped[int] = mapped_column(
        ForeignKey("substance_group.id", ondelete="CASCADE"), primary_key=True
    )
    substance_id: Mapped[int] = mapped_column(
        ForeignKey("substance.id", ondelete="CASCADE"), primary_key=True
    )


# --- Lists -----------------------------------------------------------------------------


class RslVersion(Base):
    """One snapshot of one list, e.g. AFIRM RSL 2025."""

    __tablename__ = "rsl_version"
    __table_args__ = (UniqueConstraint("list", "version"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    list: Mapped[RslList] = mapped_column(text_enum(RslList, "list"))
    version: Mapped[str] = mapped_column(Text)
    published_date: Mapped[date | None] = mapped_column(Date)
    source_pdf: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RslLimit(Base):
    __tablename__ = "rsl_limit"
    __table_args__ = (
        CheckConstraint(ONE_TARGET, name="one_target"),
        # A sum rule only makes sense for a group.
        CheckConstraint("basis = 'each' OR group_id IS NOT NULL", name="sum_needs_group"),
        # AGENTS.md rule 4: no number means a reason must be recorded.
        CheckConstraint(
            "limit_value IS NOT NULL OR needs_review_reason IS NOT NULL",
            name="value_or_reason",
        ),
        CheckConstraint(AI_NEEDS_PROPOSAL, name="ai_needs_proposal"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("rsl_version.id", ondelete="CASCADE"))
    substance_id: Mapped[int | None] = mapped_column(ForeignKey("substance.id"))
    group_id: Mapped[int | None] = mapped_column(ForeignKey("substance_group.id"))

    # As printed in the source (AGENTS.md rule 3), e.g. "< 0.5" and "mg/kg".
    limit_raw: Mapped[str] = mapped_column(Text)
    unit_raw: Mapped[str | None] = mapped_column(Text)
    # The number parsed from limit_raw, still in unit_raw. Kept separately from limit_mgkg
    # because non-mass units (µg/cm²) have a value but are never converted to mg/kg.
    limit_value: Mapped[Decimal | None] = mapped_column(Numeric(16, 6))
    limit_mgkg: Mapped[Decimal | None] = mapped_column(MGKG)
    needs_review_reason: Mapped[str | None] = mapped_column(Text)

    applies_to: Mapped[AppliesTo] = mapped_column(text_enum(AppliesTo, "applies_to"))
    # NULL means the source didn't make it clear. The engine treats that as needs review
    # rather than guessing (PLAN.md G12, G13).
    material_scope: Mapped[MaterialScope | None] = mapped_column(
        text_enum(MaterialScope, "material_scope")
    )
    measurand: Mapped[Measurand | None] = mapped_column(text_enum(Measurand, "measurand"))
    basis: Mapped[Basis] = mapped_column(text_enum(Basis, "basis"))

    test_method: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    source_page: Mapped[int | None]

    extracted_by: Mapped[ExtractedBy] = mapped_column(text_enum(ExtractedBy, "extracted_by"))
    proposal_item_id: Mapped[int | None] = mapped_column(ForeignKey("proposal_item.id"))


# --- Labs ------------------------------------------------------------------------------


class Lab(Base):
    __tablename__ = "lab"

    id: Mapped[int] = mapped_column(primary_key=True)
    display_name: Mapped[str] = mapped_column(Text, unique=True)  # fictional names only
    accreditation: Mapped[str | None] = mapped_column(Text)


class LabMethod(Base):
    """One analyte (substance or group) that one lab measures with one method."""

    __tablename__ = "lab_method"
    __table_args__ = (
        CheckConstraint(ONE_TARGET, name="one_target"),
        CheckConstraint("detection_limit_mgkg >= 0", name="dl_not_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    lab_id: Mapped[int] = mapped_column(ForeignKey("lab.id", ondelete="CASCADE"))
    method: Mapped[str] = mapped_column(Text)  # e.g. "ISO 14362-1"
    substance_id: Mapped[int | None] = mapped_column(ForeignKey("substance.id"))
    group_id: Mapped[int | None] = mapped_column(ForeignKey("substance_group.id"))
    # Fallback DL when a lab report doesn't state its own (AGENTS.md, matching rules).
    detection_limit_mgkg: Mapped[Decimal] = mapped_column(MGKG)
    matrix: Mapped[Matrix] = mapped_column(text_enum(Matrix, "matrix"))
    measurand: Mapped[Measurand] = mapped_column(text_enum(Measurand, "measurand"))


# --- Products --------------------------------------------------------------------------

# TODO(human): write the `Product` and `ProductSubstance` models here.
#
# Product: a fictional finished material (PLAN.md step 16).
#   - table name "product"
#   - id: integer primary key (copy the pattern from Lab)
#   - name: text, unique
#   - type: polymer or fabric. Use `text_enum(ProductType, "type")` like RslVersion.list,
#     and import ProductType from rsl_compass.db.enums.
#
# ProductSubstance: which substances can be in which product (PLAN.md G2). This is what
# makes "not tested" mean something: only linked substances can be not tested.
#   - table name "product_substance"
#   - product_id and substance_id: foreign keys that together form the primary key
#     (copy the pattern from GroupMember, including ondelete="CASCADE")
#   - expected: yes or possible, using the Expected enum
#
# Hints:
# - `Mapped[str]` makes a column NOT NULL; `Mapped[str | None]` allows NULL.
# - TestResult below already points at "product.id", so nothing builds until Product exists.
# - When you're done: `uv run alembic revision --autogenerate -m "initial schema"`
#   (from backend/), then read the generated file in migrations/versions/ before anything else.


class TestResult(Base):
    """One lab result for one substance in one product."""

    __tablename__ = "test_result"
    __test__ = False  # stops pytest trying to collect this class as a test because of its name
    __table_args__ = (
        # Not detected means no value. The DL comes from the report or, failing that, the
        # method, which always has one, so a DL is always known.
        CheckConstraint("NOT is_nd OR value_mgkg IS NULL", name="nd_has_no_value"),
        # AGENTS.md rule 4: a detected result without a usable number must say why.
        CheckConstraint(
            "is_nd OR value_mgkg IS NOT NULL OR needs_review_reason IS NOT NULL",
            name="value_or_reason",
        ),
        CheckConstraint("reported_dl_mgkg >= 0", name="dl_not_negative"),
        CheckConstraint(AI_NEEDS_PROPOSAL, name="ai_needs_proposal"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("product.id", ondelete="CASCADE"))
    # The method gives the lab, the measurand and the fallback DL in one link.
    lab_method_id: Mapped[int] = mapped_column(ForeignKey("lab_method.id"))
    # Always one substance, even when the method covers a group: one row per member.
    substance_id: Mapped[int] = mapped_column(ForeignKey("substance.id"))
    report_id: Mapped[str] = mapped_column(Text)  # the lab report's own reference

    # As printed on the report (AGENTS.md rule 3), e.g. "n.d.", "<0.5", "12.3".
    value_raw: Mapped[str] = mapped_column(Text)
    unit_raw: Mapped[str | None] = mapped_column(Text)
    value_mgkg: Mapped[Decimal | None] = mapped_column(MGKG)
    is_nd: Mapped[bool]
    # The DL printed on the report, if any. Which DL the engine used (report or method) is
    # part of the engine's output, not stored here: it follows from whether this is NULL.
    reported_dl_mgkg: Mapped[Decimal | None] = mapped_column(MGKG)
    needs_review_reason: Mapped[str | None] = mapped_column(Text)

    extracted_by: Mapped[ExtractedBy] = mapped_column(text_enum(ExtractedBy, "extracted_by"))
    proposal_item_id: Mapped[int | None] = mapped_column(ForeignKey("proposal_item.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# --- AI proposals and approval (PLAN.md G3) ---------------------------------------------


class ProposalBatch(Base):
    """One AI run awaiting a human decision. Its id is the LangGraph thread_id."""

    __tablename__ = "proposal_batch"
    __table_args__ = (
        CheckConstraint(
            "(status = 'pending') = (decided_at IS NULL)", name="decided_when_not_pending"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[ProposalKind] = mapped_column(text_enum(ProposalKind, "kind"))
    source_pdf: Mapped[str] = mapped_column(Text)
    status: Mapped[ProposalStatus] = mapped_column(
        text_enum(ProposalStatus, "status"), server_default=ProposalStatus.PENDING.value
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_by: Mapped[str | None] = mapped_column(Text)


class ProposalItem(Base):
    """One proposed row. `payload` holds the proposed limit or result as the AI returned it."""

    __tablename__ = "proposal_item"
    __table_args__ = (CheckConstraint("confidence BETWEEN 0 AND 1", name="confidence_range"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("proposal_batch.id", ondelete="CASCADE"))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    citation_page: Mapped[int | None]
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(4, 3))
    decision: Mapped[Decision] = mapped_column(
        text_enum(Decision, "decision"), server_default=Decision.PENDING.value
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SubstanceCard(Base):
    """Cached plain-language explanation of a substance (PLAN.md G4), with provenance."""

    __tablename__ = "substance_card"

    id: Mapped[int] = mapped_column(primary_key=True)
    substance_id: Mapped[int] = mapped_column(
        ForeignKey("substance.id", ondelete="CASCADE"), unique=True
    )
    body: Mapped[str] = mapped_column(Text)
    sources: Mapped[list[Any]] = mapped_column(JSONB)
    model: Mapped[str] = mapped_column(Text)
    prompt_version: Mapped[str] = mapped_column(Text)
    fk_grade: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))  # Flesch-Kincaid grade
    faithfulness: Mapped[Decimal | None] = mapped_column(Numeric(4, 3))  # LLM-judge score, 0-1
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
