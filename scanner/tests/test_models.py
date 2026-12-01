import uuid

from app.models.data_field import DataField
from app.models.data_source import DataSource
from app.models.enums import (
    DataSensitivity,
    DataSourceStatus,
    DataSourceType,
    FindingCategory,
    FindingSeverity,
    FindingStatus,
    ScanJobStatus,
)
from app.models.finding import Finding
from app.models.scan_job import ScanJob


def test_data_source_model_instantiation():
    """Verify DataSource model attributes, enums, and defaults."""
    company_id = uuid.uuid4()
    source = DataSource(
        company_id=company_id,
        name="Employee HR Portal",
        type=DataSourceType.APPLICATION,
        status=DataSourceStatus.PENDING,
    )
    assert source.company_id == company_id
    assert source.name == "Employee HR Portal"
    assert source.type == DataSourceType.APPLICATION
    assert source.status == DataSourceStatus.PENDING
    assert source.file_url is None


def test_data_field_model_no_raw_pii():
    """Verify DataField model enforces hashed samples, sensitivity levels, and flags."""
    source_id = uuid.uuid4()
    dummy_hash = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    field = DataField(
        data_source_id=source_id,
        field_name="aadhaar_num",
        detected_data_type="AADHAAR",
        sensitivity=DataSensitivity.CRITICAL,
        sample_value_hash=dummy_hash,
        is_encrypted=True,
        is_required=True,
    )
    assert field.data_source_id == source_id
    assert field.sensitivity == DataSensitivity.CRITICAL
    assert field.sample_value_hash == dummy_hash
    assert len(field.sample_value_hash) == 64
    assert field.is_encrypted is True
    assert field.is_required is True


def test_finding_model_instantiation():
    """Verify Finding model categories, severities, and default status."""
    company_id = uuid.uuid4()
    finding = Finding(
        company_id=company_id,
        category=FindingCategory.PRIVACY_NOTICE,
        severity=FindingSeverity.HIGH,
        title="Missing Tamil Language Notice",
        description="Data principal consent screen only available in English.",
        recommendation="Deploy Tamil notice according to DPDP Schedule guidelines.",
        status=FindingStatus.OPEN,
    )
    assert finding.company_id == company_id
    assert finding.category == FindingCategory.PRIVACY_NOTICE
    assert finding.severity == FindingSeverity.HIGH
    assert finding.status == FindingStatus.OPEN


def test_scan_job_model_instantiation():
    """Verify ScanJob model and result summary JSON assignment."""
    company_id = uuid.uuid4()
    source_id = uuid.uuid4()
    job = ScanJob(
        company_id=company_id,
        data_source_id=source_id,
        status=ScanJobStatus.QUEUED,
        result_summary={"scanned_tables": 4, "pii_count": 2},
    )
    assert job.company_id == company_id
    assert job.data_source_id == source_id
    assert job.status == ScanJobStatus.QUEUED
    assert job.result_summary["pii_count"] == 2
