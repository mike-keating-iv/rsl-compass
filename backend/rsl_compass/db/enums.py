"""Fixed value lists used by the database. Each is stored as text with a CHECK constraint."""

from enum import StrEnum


class RslList(StrEnum):
    AFIRM = "afirm"
    BLUESIGN = "bluesign"
    ZDHC = "zdhc"


class AppliesTo(StrEnum):
    """Only `article` limits decide product status (AGENTS.md, matching rules)."""

    FORMULATION = "formulation"
    ARTICLE = "article"


class MaterialScope(StrEnum):
    TEXTILE = "textile"
    POLYMER = "polymer"
    ALL = "all"


class Measurand(StrEnum):
    """What a limit or method measures. A limit and a method must match (PLAN.md G13)."""

    TOTAL = "total"
    EXTRACTABLE = "extractable"
    RELEASED = "released"  # migration tests such as nickel release; added 2026-12-05


class Basis(StrEnum):
    """`each`: every member must be under the limit. `sum`: the group total must be."""

    EACH = "each"
    SUM = "sum"


class Matrix(StrEnum):
    """The material a lab method is validated for."""

    TEXTILE = "textile"
    POLYMER = "polymer"


class ProductType(StrEnum):
    POLYMER = "polymer"
    FABRIC = "fabric"


class Expected(StrEnum):
    """How sure we are that a substance can be present in a product (PLAN.md G2)."""

    YES = "yes"
    POSSIBLE = "possible"


class ExtractedBy(StrEnum):
    HUMAN = "human"
    AI = "ai"


class ProposalKind(StrEnum):
    RSL_CHANGE = "rsl_change"
    LAB_REPORT = "lab_report"


class ProposalStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    PARTIAL = "partial"  # some items approved, some rejected


class Decision(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
