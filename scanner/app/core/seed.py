import asyncio
import hashlib
import uuid
from datetime import UTC, datetime

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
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

DEMO_COMPANY_ID = uuid.UUID("a0000000-0000-0000-0000-000000000001")
DEMO_ADMIN_USER_ID = uuid.UUID("b0000000-0000-0000-0000-000000000001")
DEMO_DATA_SOURCE_ID = uuid.UUID("e0000000-0000-0000-0000-000000000001")


def _hash_sample(value: str) -> str:
    """Hash sample value (never store raw personal data per Rule 8 & 9)."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


async def seed_scanner_data() -> None:
    """Seed sample data source, data fields, finding, and scan job."""
    async with AsyncSessionLocal() as session:
        # Check if data source exists
        res = await session.execute(
            select(DataSource).where(DataSource.id == DEMO_DATA_SOURCE_ID)
        )
        existing_ds = res.scalar_one_or_none()

        if not existing_ds:
            # 1. Create Demo Data Source
            ds = DataSource(
                id=DEMO_DATA_SOURCE_ID,
                company_id=DEMO_COMPANY_ID,
                name="Customer Onboarding & KYC API",
                type=DataSourceType.API,
                status=DataSourceStatus.COMPLETED,
                created_by=DEMO_ADMIN_USER_ID,
            )
            session.add(ds)
            await session.flush()

            # 2. Create Discovered Data Fields (Compliant hashed samples)
            fields = [
                DataField(
                    id=uuid.UUID("f0000000-0000-0000-0000-000000000001"),
                    data_source_id=ds.id,
                    field_name="aadhaar_number",
                    detected_data_type="AADHAAR",
                    sensitivity=DataSensitivity.CRITICAL,
                    sample_value_hash=_hash_sample("XXXXXXXX1234"),
                    location="POST /api/v1/kyc/verify:body.aadhaar",
                    purpose="Statutory Identity Verification",
                    lawful_basis="CONSENT",
                    retention_period="7_YEARS",
                    is_encrypted=True,
                    is_required=True,
                ),
                DataField(
                    id=uuid.UUID("f0000000-0000-0000-0000-000000000002"),
                    data_source_id=ds.id,
                    field_name="pan_card",
                    detected_data_type="PAN",
                    sensitivity=DataSensitivity.HIGH,
                    sample_value_hash=_hash_sample("ABCDE1234F"),
                    location="POST /api/v1/kyc/verify:body.pan",
                    purpose="Tax & Income Compliance",
                    lawful_basis="CONSENT",
                    retention_period="7_YEARS",
                    is_encrypted=True,
                    is_required=True,
                ),
                DataField(
                    id=uuid.UUID("f0000000-0000-0000-0000-000000000003"),
                    data_source_id=ds.id,
                    field_name="phone_number",
                    detected_data_type="PHONE",
                    sensitivity=DataSensitivity.MEDIUM,
                    sample_value_hash=_hash_sample("+919876543210"),
                    location="POST /api/v1/auth/otp:body.phone",
                    purpose="Multi-factor Authentication",
                    lawful_basis="CONSENT",
                    retention_period="3_YEARS",
                    is_encrypted=False,
                    is_required=True,
                ),
            ]
            session.add_all(fields)

            # 3. Create Sample Audit Finding
            finding = Finding(
                id=uuid.UUID("10000000-0000-0000-0000-000000000001"),
                company_id=DEMO_COMPANY_ID,
                data_source_id=ds.id,
                category=FindingCategory.ACCESS_CONTROL,
                severity=FindingSeverity.HIGH,
                title="Unencrypted Phone Numbers in Telemetry Logs",
                description="Phone numbers captured during OTP requests are transmitted in cleartext application telemetry.",
                recommendation="Apply masking (e.g. +91 98XXX XX210) before logging application traces per Section 8(5) safeguards.",
                status=FindingStatus.IN_PROGRESS,
            )
            session.add(finding)

            # 4. Create Scan Job Execution Record
            scan_job = ScanJob(
                id=uuid.UUID("20000000-0000-0000-0000-000000000001"),
                company_id=DEMO_COMPANY_ID,
                data_source_id=ds.id,
                status=ScanJobStatus.COMPLETED,
                started_at=datetime.now(UTC),
                completed_at=datetime.now(UTC),
                result_summary={
                    "total_fields_scanned": 15,
                    "pii_fields_detected": 3,
                    "critical_count": 1,
                    "high_count": 1,
                    "medium_count": 1,
                },
            )
            session.add(scan_job)

            await session.commit()
            print("Successfully seeded scanner demonstration records.")
        else:
            print("Scanner demonstration records already exist.")


if __name__ == "__main__":
    asyncio.run(seed_scanner_data())
