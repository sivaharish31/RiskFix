"""Regression tests for ExtractedFinding null/empty/whitespace title handling.

These tests pin the behaviour introduced to prevent findings from being silently
dropped when Gemini returns title: null for remediation and evidence documents.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.models import ExtractedFinding


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

VALID_KWARGS = {
    "code": "FIND-001",
    "title": "Inconsistent privileged access reviews",
    "description": "Privileged access reviews were inconsistent across Q1-Q3.",
    "severity": "HIGH",
    "status": "OPEN",
    "auditYear": 2024,
    "controlCode": "AC-01",
}


def finding(**overrides) -> ExtractedFinding:
    return ExtractedFinding.model_validate({**VALID_KWARGS, **overrides})


# ---------------------------------------------------------------------------
# Title-fallback behaviour
# ---------------------------------------------------------------------------

class TestTitleFallback:
    def test_explicit_title_accepted_unchanged(self):
        f = finding(title="Explicit Title")
        assert f.title == "Explicit Title"
        assert f.effective_title() == "Explicit Title"

    def test_null_title_accepted(self):
        """A null title must NOT raise ValidationError."""
        f = finding(title=None)
        assert f.title is None

    def test_null_title_falls_back_to_description(self):
        f = finding(title=None, description="Desc used as fallback.")
        assert f.effective_title() == "Desc used as fallback."

    def test_null_title_null_description_falls_back_to_code(self):
        f = finding(title=None, description=None)
        assert f.effective_title() == "FIND-001"

    def test_empty_string_title_treated_as_null(self):
        f = finding(title="")
        assert f.title is None

    def test_whitespace_only_title_treated_as_null(self):
        for ws in ("   ", "\t", "\n", "  \t  \n"):
            f = finding(title=ws)
            assert f.title is None, f"whitespace title {ws!r} should become None"

    def test_long_description_fallback_truncated_at_120(self):
        long_desc = "x" * 150
        f = finding(title=None, description=long_desc)
        result = f.effective_title()
        assert len(result) == 121  # 120 chars + ellipsis
        assert result.endswith("…")

    def test_description_exactly_120_chars_not_truncated(self):
        desc = "y" * 120
        f = finding(title=None, description=desc)
        assert f.effective_title() == desc
        assert not f.effective_title().endswith("…")


# ---------------------------------------------------------------------------
# Other valid finding fields survive null-title handling
# ---------------------------------------------------------------------------

class TestOtherFieldsPreserved:
    def test_code_preserved(self):
        f = finding(title=None)
        assert f.code == "FIND-001"

    def test_description_preserved(self):
        f = finding(title=None, description="Some description.")
        assert f.description == "Some description."

    def test_severity_preserved(self):
        f = finding(title=None, severity="HIGH")
        assert f.severity.value == "HIGH"

    def test_status_preserved(self):
        f = finding(title=None, status="REMEDIATED")
        assert f.status.value == "REMEDIATED"

    def test_audit_year_preserved(self):
        f = finding(title=None, auditYear=2027)
        assert f.auditYear == 2027

    def test_control_code_preserved(self):
        f = finding(title=None, controlCode="BR-04")
        assert f.controlCode == "BR-04"

    def test_null_severity_still_allowed(self):
        """Nullable severity (from #13) must still work alongside null title."""
        f = finding(title=None, severity=None)
        assert f.severity is None
        assert f.title is None

    def test_null_status_still_allowed(self):
        f = finding(title=None, status=None)
        assert f.status is None


# ---------------------------------------------------------------------------
# Remediation document workflow (the failing scenario from integration test)
# ---------------------------------------------------------------------------

class TestRemediationWorkflow:
    """Simulates what Gemini returns for nexora-remediation-2025.pdf."""

    GEMINI_OUTPUT = [
        {
            "code": "FIND-001",
            "title": None,
            "description": "Inconsistent privileged access reviews",
            "severity": None,
            "status": "REMEDIATED",
            "auditYear": 2025,
            "controlCode": "AC-01",
        },
        {
            "code": "FIND-002",
            "title": None,
            "description": "Missing backup restoration evidence",
            "severity": None,
            "status": "IN_PROGRESS",
            "auditYear": 2025,
            "controlCode": "BR-04",
        },
        {
            "code": "FIND-003",
            "title": None,
            "description": "Incomplete data retention documentation",
            "severity": None,
            "status": "IN_PROGRESS",
            "auditYear": 2025,
            "controlCode": "DR-02",
        },
    ]

    def test_all_three_remediation_findings_accepted(self):
        findings = [ExtractedFinding.model_validate(raw) for raw in self.GEMINI_OUTPUT]
        assert len(findings) == 3

    def test_remediation_finding_status_preserved(self):
        findings = [ExtractedFinding.model_validate(raw) for raw in self.GEMINI_OUTPUT]
        f001 = next(f for f in findings if f.code == "FIND-001")
        assert f001.status.value == "REMEDIATED"

    def test_remediation_finding_audit_year_preserved(self):
        findings = [ExtractedFinding.model_validate(raw) for raw in self.GEMINI_OUTPUT]
        for f in findings:
            assert f.auditYear == 2025

    def test_remediation_finding_effective_title_uses_description(self):
        findings = [ExtractedFinding.model_validate(raw) for raw in self.GEMINI_OUTPUT]
        f001 = next(f for f in findings if f.code == "FIND-001")
        assert f001.effective_title() == "Inconsistent privileged access reviews"


# ---------------------------------------------------------------------------
# Evidence document workflow (nexora-evidence-2027.pdf scenario)
# ---------------------------------------------------------------------------

class TestEvidenceDocumentWorkflow:
    """Simulates what Gemini returns for nexora-evidence-2027.pdf."""

    GEMINI_OUTPUT = [
        {
            "code": "FIND-002",
            "title": None,
            "description": "missing backup restoration evidence",
            "severity": None,
            "status": "REMEDIATED",
            "auditYear": 2027,
            "controlCode": "BR-04",
        },
        {
            "code": "FIND-007",
            "title": None,
            "description": "test exceeded the four-hour recovery time objective",
            "severity": None,
            "status": "REMEDIATED",
            "auditYear": 2027,
            "controlCode": "BR-04",
        },
    ]

    def test_both_evidence_findings_accepted(self):
        findings = [ExtractedFinding.model_validate(raw) for raw in self.GEMINI_OUTPUT]
        assert len(findings) == 2

    def test_find_002_remediated_2027(self):
        findings = [ExtractedFinding.model_validate(raw) for raw in self.GEMINI_OUTPUT]
        f002 = next(f for f in findings if f.code == "FIND-002")
        assert f002.status.value == "REMEDIATED"
        assert f002.auditYear == 2027

    def test_find_007_remediated_2027(self):
        findings = [ExtractedFinding.model_validate(raw) for raw in self.GEMINI_OUTPUT]
        f007 = next(f for f in findings if f.code == "FIND-007")
        assert f007.status.value == "REMEDIATED"
        assert f007.auditYear == 2027


# ---------------------------------------------------------------------------
# Strictly malformed findings still rejected
# ---------------------------------------------------------------------------

class TestStrictValidation:
    def test_missing_code_rejected(self):
        with pytest.raises(ValidationError):
            ExtractedFinding.model_validate({"title": "Title", "status": "OPEN"})

    def test_invalid_severity_rejected(self):
        with pytest.raises(ValidationError):
            finding(severity="SUPER_HIGH")

    def test_invalid_status_rejected(self):
        with pytest.raises(ValidationError):
            finding(status="MAYBE")

    def test_invalid_audit_year_type_rejected(self):
        with pytest.raises(ValidationError):
            finding(auditYear="not-a-year")
