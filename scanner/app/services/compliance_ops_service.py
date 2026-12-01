from __future__ import annotations

import csv
import io
import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, NotFoundError
from app.models.compliance_ops import (
    BreachIncident,
    ComplianceAuditLog,
    ConsentRecord,
    DataSubjectRequest,
    NotificationRecord,
)
from app.models.enums import (
    BreachSeverity,
    BreachStatus,
    ConsentSource,
    ConsentStatus,
    ConsentType,
    DataSubjectRequestStatus,
    DataSubjectRequestType,
)
from app.models.shared_tables import users_table
from app.schemas.compliance_ops import (
    AuditLogResponse,
    BreachCreateRequest,
    BreachIncidentResponse,
    BreachUpdateRequest,
    ConsentCreateRequest,
    ConsentRecordResponse,
    ConsentUpdateRequest,
    DsrCreateRequest,
    DsrResponse,
    DsrUpdateRequest,
    NotificationRecordResponse,
    ReminderLevel,
)
from app.services.privacy_masking import (
    hash_identifier,
    mask_email,
    mask_phone,
    safe_csv_cell,
    sanitize_free_text,
)

logger = logging.getLogger("dpdp_scanner.compliance_ops")

_OPEN_DSR_STATUSES = frozenset(
    {
        DataSubjectRequestStatus.RECEIVED,
        DataSubjectRequestStatus.IN_REVIEW,
        DataSubjectRequestStatus.AWAITING_INFO,
    }
)
_OPEN_BREACH_STATUSES = frozenset(
    {BreachStatus.OPEN, BreachStatus.INVESTIGATING}
)


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _compute_dsr_reminder(
    status: DataSubjectRequestStatus, due_date: datetime, now: datetime
) -> tuple[bool, int, ReminderLevel]:
    due = _ensure_utc(due_date)
    delta_days = (due.date() - now.date()).days
    if status not in _OPEN_DSR_STATUSES:
        return False, delta_days, "NONE"
    if due < now:
        return True, delta_days, "OVERDUE"
    if delta_days <= 3:
        return False, delta_days, "UPCOMING"
    return False, delta_days, "NONE"


def _compute_breach_reminder(
    status: BreachStatus,
    detected_at: datetime,
    reported_at: datetime | None,
    now: datetime,
) -> tuple[datetime, ReminderLevel]:
    detected = _ensure_utc(detected_at)
    deadline = detected + timedelta(hours=72)
    if status == BreachStatus.RESOLVED or reported_at is not None:
        return deadline, "NONE"
    if now > deadline:
        return deadline, "OVERDUE"
    if (deadline - now).total_seconds() <= 24 * 3600:
        return deadline, "UPCOMING"
    return deadline, "NONE"


class ComplianceOpsService:
    """Tenant-isolated service for Consent Records, DSRs, Breach Incidents, Audit Logs, and Notifications."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # -----------------------------------------------------------------------
    # Consent Records
    # -----------------------------------------------------------------------

    async def create_consent(
        self, company_id: uuid.UUID, payload: ConsentCreateRequest
    ) -> ConsentRecordResponse:
        now = datetime.now(UTC)
        captured_at = _ensure_utc(payload.captured_at) if payload.captured_at else now
        withdrawn_at = (
            _ensure_utc(payload.withdrawn_at)
            if payload.withdrawn_at
            else (now if payload.consent_status == ConsentStatus.WITHDRAWN else None)
        )
        record = ConsentRecord(
            id=uuid.uuid4(),
            company_id=company_id,
            data_subject_name=payload.data_subject_name.strip(),
            data_subject_email=mask_email(payload.data_subject_email),
            data_subject_email_hash=hash_identifier(payload.data_subject_email),
            data_subject_phone=mask_phone(payload.data_subject_phone),
            data_subject_phone_hash=hash_identifier(payload.data_subject_phone),
            consent_type=payload.consent_type,
            consent_status=payload.consent_status,
            consent_text_version=payload.consent_text_version.strip(),
            captured_at=captured_at,
            withdrawn_at=withdrawn_at,
            expires_at=_ensure_utc(payload.expires_at) if payload.expires_at else None,
            source=payload.source,
            evidence_url=payload.evidence_url,
            created_at=now,
            updated_at=now,
        )
        self.db.add(record)

        self._record_audit(
            company_id=company_id,
            entity_type="CONSENT_RECORD",
            entity_id=record.id,
            action="CREATED",
            from_status=None,
            to_status=record.consent_status.value,
            actor_id=payload.actor_id,
            actor_email=payload.actor_email,
            details={
                "consent_type": record.consent_type.value,
                "source": record.source.value,
                "consent_text_version": record.consent_text_version,
            },
        )
        self._queue_notification(
            company_id=company_id,
            entity_type="CONSENT_RECORD",
            entity_id=record.id,
            notification_type="CONSENT_STATUS_NOTICE",
            recipient_role="Data Principal",
            recipient_masked=record.data_subject_email or record.data_subject_phone,
            channel="EMAIL_LOG",
            subject=f"Consent {record.consent_status.value}: {record.consent_type.value}",
            message=(
                f"Recorded {record.consent_type.value} consent ({record.consent_status.value}) "
                f"via {record.source.value} (notice v{record.consent_text_version})."
            ),
        )
        await self.db.commit()
        return self._to_consent_response(record)

    async def list_consents(
        self,
        company_id: uuid.UUID,
        *,
        consent_type: ConsentType | None = None,
        consent_status: ConsentStatus | None = None,
        source: ConsentSource | None = None,
        search: str | None = None,
    ) -> list[ConsentRecordResponse]:
        stmt = select(ConsentRecord).where(ConsentRecord.company_id == company_id)
        if consent_type is not None:
            stmt = stmt.where(ConsentRecord.consent_type == consent_type)
        if consent_status is not None:
            stmt = stmt.where(ConsentRecord.consent_status == consent_status)
        if source is not None:
            stmt = stmt.where(ConsentRecord.source == source)

        res = await self.db.execute(stmt)
        items = list(res.scalars().all())
        if search and search.strip():
            term = search.strip().lower()
            term_hash = hash_identifier(term)
            items = [
                r
                for r in items
                if term in r.data_subject_name.lower()
                or (r.data_subject_email and term in r.data_subject_email.lower())
                or (r.data_subject_phone and term in r.data_subject_phone.lower())
                or term in r.consent_text_version.lower()
                or (term_hash and r.data_subject_email_hash == term_hash)
                or (term_hash and r.data_subject_phone_hash == term_hash)
            ]
        items.sort(key=lambda r: r.captured_at, reverse=True)
        return [self._to_consent_response(r) for r in items]

    async def update_consent(
        self,
        consent_id: uuid.UUID,
        payload: ConsentUpdateRequest,
        company_id: uuid.UUID | None = None,
    ) -> ConsentRecordResponse:
        stmt = select(ConsentRecord).where(ConsentRecord.id == consent_id)
        if company_id is not None:
            stmt = stmt.where(ConsentRecord.company_id == company_id)
        res = await self.db.execute(stmt)
        record = res.scalar_one_or_none()
        if record is None:
            raise NotFoundError("ConsentRecord", consent_id)

        now = datetime.now(UTC)
        prev_status = record.consent_status.value
        if payload.consent_status is not None:
            record.consent_status = payload.consent_status
            if payload.consent_status == ConsentStatus.WITHDRAWN:
                record.withdrawn_at = record.withdrawn_at or now
            elif payload.consent_status == ConsentStatus.GRANTED:
                record.withdrawn_at = None
        if payload.consent_text_version is not None:
            record.consent_text_version = payload.consent_text_version.strip()
        if payload.evidence_url is not None:
            record.evidence_url = payload.evidence_url
        record.updated_at = now

        status_changed = (
            payload.consent_status is not None
            and payload.consent_status.value != prev_status
        )
        self._record_audit(
            company_id=record.company_id,
            entity_type="CONSENT_RECORD",
            entity_id=record.id,
            action="STATUS_CHANGED" if status_changed else "UPDATED",
            from_status=prev_status,
            to_status=record.consent_status.value,
            actor_id=payload.actor_id,
            actor_email=payload.actor_email,
            details={"reason": sanitize_free_text(payload.reason)} if payload.reason else None,
        )
        if status_changed:
            self._queue_notification(
                company_id=record.company_id,
                entity_type="CONSENT_RECORD",
                entity_id=record.id,
                notification_type="CONSENT_STATUS_NOTICE",
                recipient_role="Data Principal",
                recipient_masked=record.data_subject_email or record.data_subject_phone,
                channel="EMAIL_LOG",
                subject=f"Consent updated to {record.consent_status.value}",
                message=(
                    f"Your {record.consent_type.value} consent status is now "
                    f"{record.consent_status.value}."
                ),
            )
        await self.db.commit()
        return self._to_consent_response(record)

    async def export_consents_csv(
        self,
        company_id: uuid.UUID,
        **filters: Any,
    ) -> bytes:
        rows = await self.list_consents(company_id, **filters)
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "id",
                "data_subject_name",
                "data_subject_email",
                "data_subject_phone",
                "consent_type",
                "consent_status",
                "consent_text_version",
                "source",
                "captured_at",
                "withdrawn_at",
                "evidence_url",
            ]
        )
        for r in rows:
            writer.writerow(
                [
                    safe_csv_cell(r.id),
                    safe_csv_cell(r.data_subject_name),
                    safe_csv_cell(r.data_subject_email),
                    safe_csv_cell(r.data_subject_phone),
                    safe_csv_cell(r.consent_type.value),
                    safe_csv_cell(r.consent_status.value),
                    safe_csv_cell(r.consent_text_version),
                    safe_csv_cell(r.source.value),
                    safe_csv_cell(r.captured_at.isoformat()),
                    safe_csv_cell(r.withdrawn_at.isoformat() if r.withdrawn_at else ""),
                    safe_csv_cell(r.evidence_url),
                ]
            )
        return buf.getvalue().encode("utf-8")

    # -----------------------------------------------------------------------
    # Data Subject Requests
    # -----------------------------------------------------------------------

    async def create_request(
        self, company_id: uuid.UUID, payload: DsrCreateRequest
    ) -> DsrResponse:
        now = datetime.now(UTC)
        if payload.assigned_to is not None:
            await self._verify_company_user(company_id, payload.assigned_to)
        received_at = _ensure_utc(payload.received_at) if payload.received_at else now
        due_date = (
            _ensure_utc(payload.due_date)
            if payload.due_date
            else received_at + timedelta(days=30)
        )
        completed_at = (
            now if payload.status == DataSubjectRequestStatus.COMPLETED else None
        )

        req = DataSubjectRequest(
            id=uuid.uuid4(),
            company_id=company_id,
            request_type=payload.request_type,
            requester_name=payload.requester_name.strip(),
            requester_email=mask_email(payload.requester_email) or "***",
            requester_email_hash=hash_identifier(payload.requester_email),
            status=payload.status,
            received_at=received_at,
            due_date=due_date,
            completed_at=completed_at,
            assigned_to=payload.assigned_to,
            notes=sanitize_free_text(payload.notes),
            resolution_summary=None,
            created_at=now,
            updated_at=now,
        )
        self.db.add(req)

        self._record_audit(
            company_id=company_id,
            entity_type="DATA_SUBJECT_REQUEST",
            entity_id=req.id,
            action="CREATED",
            from_status=None,
            to_status=req.status.value,
            actor_id=payload.actor_id,
            actor_email=payload.actor_email,
            details={
                "request_type": req.request_type.value,
                "due_date": due_date.isoformat(),
            },
        )
        self._queue_notification(
            company_id=company_id,
            entity_type="DATA_SUBJECT_REQUEST",
            entity_id=req.id,
            notification_type="DSR_STATUS_NOTICE",
            recipient_role="Data Principal",
            recipient_masked=req.requester_email,
            channel="EMAIL_LOG",
            subject=f"DPDP {req.request_type.value} Request Logged",
            message=(
                f"Request {req.id} ({req.request_type.value}) received; "
                f"target due date is {due_date.strftime('%Y-%m-%d')}."
            ),
            due_at=due_date,
        )
        await self.db.commit()
        return self._to_dsr_response(req, now)

    async def list_requests(
        self,
        company_id: uuid.UUID,
        *,
        request_type: DataSubjectRequestType | None = None,
        status: DataSubjectRequestStatus | None = None,
        overdue_only: bool = False,
        search: str | None = None,
    ) -> list[DsrResponse]:
        stmt = select(DataSubjectRequest).where(
            DataSubjectRequest.company_id == company_id
        )
        if request_type is not None:
            stmt = stmt.where(DataSubjectRequest.request_type == request_type)
        if status is not None:
            stmt = stmt.where(DataSubjectRequest.status == status)

        res = await self.db.execute(stmt)
        items = list(res.scalars().all())
        now = datetime.now(UTC)

        if search and search.strip():
            term = search.strip().lower()
            term_hash = hash_identifier(term)
            items = [
                r
                for r in items
                if term in r.requester_name.lower()
                or term in r.requester_email.lower()
                or (r.notes and term in r.notes.lower())
                or (term_hash and r.requester_email_hash == term_hash)
            ]

        responses = [self._to_dsr_response(r, now) for r in items]
        if overdue_only:
            responses = [r for r in responses if r.is_overdue]

        responses.sort(key=lambda r: (0 if r.is_overdue else 1, r.due_date))
        return responses

    async def update_request(
        self,
        request_id: uuid.UUID,
        payload: DsrUpdateRequest,
        company_id: uuid.UUID | None = None,
    ) -> DsrResponse:
        stmt = select(DataSubjectRequest).where(DataSubjectRequest.id == request_id)
        if company_id is not None:
            stmt = stmt.where(DataSubjectRequest.company_id == company_id)
        res = await self.db.execute(stmt)
        req = res.scalar_one_or_none()
        if req is None:
            raise NotFoundError("DataSubjectRequest", request_id)

        now = datetime.now(UTC)
        prev_status = req.status.value
        if payload.status is not None:
            req.status = payload.status
            if payload.status == DataSubjectRequestStatus.COMPLETED:
                req.completed_at = req.completed_at or now
            elif payload.status in _OPEN_DSR_STATUSES:
                req.completed_at = None
        if payload.due_date is not None:
            req.due_date = _ensure_utc(payload.due_date)
        if payload.assigned_to is not None:
            await self._verify_company_user(req.company_id, payload.assigned_to)
            req.assigned_to = payload.assigned_to
        if payload.notes is not None:
            req.notes = sanitize_free_text(payload.notes)
        if payload.resolution_summary is not None:
            req.resolution_summary = sanitize_free_text(payload.resolution_summary)
        req.updated_at = now

        status_changed = (
            payload.status is not None and payload.status.value != prev_status
        )
        self._record_audit(
            company_id=req.company_id,
            entity_type="DATA_SUBJECT_REQUEST",
            entity_id=req.id,
            action="STATUS_CHANGED" if status_changed else "UPDATED",
            from_status=prev_status,
            to_status=req.status.value,
            actor_id=payload.actor_id,
            actor_email=payload.actor_email,
            details={"reason": sanitize_free_text(payload.reason)} if payload.reason else None,
        )
        if status_changed:
            self._queue_notification(
                company_id=req.company_id,
                entity_type="DATA_SUBJECT_REQUEST",
                entity_id=req.id,
                notification_type="DSR_STATUS_NOTICE",
                recipient_role="Data Principal",
                recipient_masked=req.requester_email,
                channel="EMAIL_LOG",
                subject=f"Request status updated: {req.status.value}",
                message=(
                    f"Your {req.request_type.value} request moved from {prev_status} "
                    f"to {req.status.value}."
                ),
                due_at=req.due_date,
            )
        await self.db.commit()
        return self._to_dsr_response(req, now)

    async def export_requests_csv(
        self,
        company_id: uuid.UUID,
        **filters: Any,
    ) -> bytes:
        rows = await self.list_requests(company_id, **filters)
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "id",
                "request_type",
                "requester_name",
                "requester_email",
                "status",
                "received_at",
                "due_date",
                "completed_at",
                "reminder_level",
                "notes",
                "resolution_summary",
            ]
        )
        for r in rows:
            writer.writerow(
                [
                    safe_csv_cell(r.id),
                    safe_csv_cell(r.request_type.value),
                    safe_csv_cell(r.requester_name),
                    safe_csv_cell(r.requester_email),
                    safe_csv_cell(r.status.value),
                    safe_csv_cell(r.received_at.isoformat()),
                    safe_csv_cell(r.due_date.isoformat()),
                    safe_csv_cell(r.completed_at.isoformat() if r.completed_at else ""),
                    safe_csv_cell(r.reminder_level),
                    safe_csv_cell(r.notes),
                    safe_csv_cell(r.resolution_summary),
                ]
            )
        return buf.getvalue().encode("utf-8")

    # -----------------------------------------------------------------------
    # Breach Incidents
    # -----------------------------------------------------------------------

    async def create_breach(
        self, company_id: uuid.UUID, payload: BreachCreateRequest
    ) -> BreachIncidentResponse:
        now = datetime.now(UTC)
        detected_at = _ensure_utc(payload.detected_at) if payload.detected_at else now
        reported_at = _ensure_utc(payload.reported_at) if payload.reported_at else None

        breach = BreachIncident(
            id=uuid.uuid4(),
            company_id=company_id,
            title=payload.title.strip(),
            description=sanitize_free_text(payload.description) or payload.description,
            detected_at=detected_at,
            reported_at=reported_at,
            affected_data_categories=payload.affected_data_categories,
            affected_data_subject_count=payload.affected_data_subject_count,
            severity=payload.severity,
            status=payload.status,
            actions_taken=sanitize_free_text(payload.actions_taken),
            notifications_sent=1,
            created_by=payload.created_by,
            created_at=now,
            updated_at=now,
        )
        self.db.add(breach)

        self._record_audit(
            company_id=company_id,
            entity_type="BREACH_INCIDENT",
            entity_id=breach.id,
            action="CREATED",
            from_status=None,
            to_status=breach.status.value,
            actor_id=payload.created_by,
            actor_email=payload.actor_email,
            details={
                "severity": breach.severity.value,
                "affected_data_subject_count": breach.affected_data_subject_count,
            },
        )
        self._queue_notification(
            company_id=company_id,
            entity_type="BREACH_INCIDENT",
            entity_id=breach.id,
            notification_type="BREACH_NOTIFICATION",
            recipient_role="Incident Commander & Grievance Officer",
            recipient_masked=None,
            channel="IN_APP",
            subject=f"[{breach.severity.value}] Breach logged: {breach.title}",
            message=(
                f"Incident detected at {detected_at.isoformat()}. "
                "Complete triage and prepare DPBI/Data Principal notifications within 72 hours."
            ),
            due_at=detected_at + timedelta(hours=72),
        )
        await self.db.commit()
        return self._to_breach_response(breach, now)

    async def list_breaches(
        self,
        company_id: uuid.UUID,
        *,
        severity: BreachSeverity | None = None,
        status: BreachStatus | None = None,
        search: str | None = None,
    ) -> list[BreachIncidentResponse]:
        stmt = select(BreachIncident).where(BreachIncident.company_id == company_id)
        if severity is not None:
            stmt = stmt.where(BreachIncident.severity == severity)
        if status is not None:
            stmt = stmt.where(BreachIncident.status == status)

        res = await self.db.execute(stmt)
        items = list(res.scalars().all())
        if search and search.strip():
            term = search.strip().lower()
            items = [
                b
                for b in items
                if term in b.title.lower()
                or term in b.description.lower()
                or any(term in cat.lower() for cat in (b.affected_data_categories or []))
            ]
        items.sort(key=lambda b: b.detected_at, reverse=True)
        now = datetime.now(UTC)
        return [self._to_breach_response(b, now) for b in items]

    async def update_breach(
        self,
        breach_id: uuid.UUID,
        payload: BreachUpdateRequest,
        company_id: uuid.UUID | None = None,
    ) -> BreachIncidentResponse:
        stmt = select(BreachIncident).where(BreachIncident.id == breach_id)
        if company_id is not None:
            stmt = stmt.where(BreachIncident.company_id == company_id)
        res = await self.db.execute(stmt)
        breach = res.scalar_one_or_none()
        if breach is None:
            raise NotFoundError("BreachIncident", breach_id)

        now = datetime.now(UTC)
        prev_status = breach.status.value
        if payload.status is not None:
            breach.status = payload.status
        if payload.severity is not None:
            breach.severity = payload.severity
        if payload.reported_at is not None:
            breach.reported_at = _ensure_utc(payload.reported_at)
        if payload.affected_data_categories is not None:
            breach.affected_data_categories = payload.affected_data_categories
        if payload.affected_data_subject_count is not None:
            breach.affected_data_subject_count = payload.affected_data_subject_count
        if payload.actions_taken is not None:
            breach.actions_taken = sanitize_free_text(payload.actions_taken)

        if payload.record_notification:
            breach.notifications_sent = int(breach.notifications_sent or 0) + 1
            breach.reported_at = breach.reported_at or now
            role = payload.notification_recipient_role or "DPBI & Affected Data Principals"
            self._queue_notification(
                company_id=breach.company_id,
                entity_type="BREACH_INCIDENT",
                entity_id=breach.id,
                notification_type="BREACH_NOTIFICATION",
                recipient_role=role,
                recipient_masked=None,
                channel="REGULATORY_LOG",
                subject=f"Breach Notification Recorded: {breach.title}",
                message=(
                    f"Notification logged for {role} covering "
                    f"{breach.affected_data_subject_count} affected Data Principal(s)."
                ),
            )

        breach.updated_at = now
        status_changed = (
            payload.status is not None and payload.status.value != prev_status
        )
        self._record_audit(
            company_id=breach.company_id,
            entity_type="BREACH_INCIDENT",
            entity_id=breach.id,
            action="STATUS_CHANGED"
            if status_changed
            else ("NOTIFICATION_QUEUED" if payload.record_notification else "UPDATED"),
            from_status=prev_status,
            to_status=breach.status.value,
            actor_id=payload.actor_id,
            actor_email=payload.actor_email,
            details={"reason": sanitize_free_text(payload.reason)} if payload.reason else None,
        )
        await self.db.commit()
        return self._to_breach_response(breach, now)

    async def export_breaches_csv(
        self,
        company_id: uuid.UUID,
        **filters: Any,
    ) -> bytes:
        rows = await self.list_breaches(company_id, **filters)
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "id",
                "title",
                "severity",
                "status",
                "detected_at",
                "reported_at",
                "affected_data_categories",
                "affected_data_subject_count",
                "notifications_sent",
                "actions_taken",
            ]
        )
        for b in rows:
            writer.writerow(
                [
                    safe_csv_cell(b.id),
                    safe_csv_cell(b.title),
                    safe_csv_cell(b.severity.value),
                    safe_csv_cell(b.status.value),
                    safe_csv_cell(b.detected_at.isoformat()),
                    safe_csv_cell(b.reported_at.isoformat() if b.reported_at else ""),
                    safe_csv_cell("; ".join(b.affected_data_categories)),
                    safe_csv_cell(b.affected_data_subject_count),
                    safe_csv_cell(b.notifications_sent),
                    safe_csv_cell(b.actions_taken),
                ]
            )
        return buf.getvalue().encode("utf-8")

    # -----------------------------------------------------------------------
    # Audit Logs & Due-Date Reminders (DB Notification Records)
    # -----------------------------------------------------------------------

    async def list_audit_logs(
        self,
        company_id: uuid.UUID,
        *,
        entity_type: str | None = None,
        entity_id: uuid.UUID | None = None,
    ) -> list[AuditLogResponse]:
        stmt = select(ComplianceAuditLog).where(
            ComplianceAuditLog.company_id == company_id
        )
        if entity_type is not None:
            stmt = stmt.where(ComplianceAuditLog.entity_type == entity_type)
        if entity_id is not None:
            stmt = stmt.where(ComplianceAuditLog.entity_id == entity_id)

        res = await self.db.execute(stmt)
        logs = list(res.scalars().all())
        logs.sort(key=lambda entry: entry.created_at, reverse=True)
        return [AuditLogResponse.model_validate(entry) for entry in logs]

    async def list_notifications(
        self,
        company_id: uuid.UUID,
        *,
        entity_type: str | None = None,
        status: str | None = None,
    ) -> list[NotificationRecordResponse]:
        stmt = select(NotificationRecord).where(
            NotificationRecord.company_id == company_id
        )
        if entity_type is not None:
            stmt = stmt.where(NotificationRecord.entity_type == entity_type)
        if status is not None:
            stmt = stmt.where(NotificationRecord.status == status)

        res = await self.db.execute(stmt)
        items = list(res.scalars().all())
        items.sort(key=lambda item: item.created_at, reverse=True)
        return [NotificationRecordResponse.model_validate(item) for item in items]

    async def generate_due_date_reminders(
        self, company_id: uuid.UUID
    ) -> list[NotificationRecordResponse]:
        """Scan open DSRs & unreported breaches and persist due-date reminder records in DB."""
        existing = await self.list_notifications(company_id)
        existing_keys = {
            (n.entity_type, n.entity_id, n.notification_type)
            for n in existing
            if n.status == "QUEUED"
        }

        created: list[NotificationRecord] = []

        # 1. Data Subject Requests approaching or past due_date
        dsrs = await self.list_requests(company_id)
        for dsr in dsrs:
            if dsr.reminder_level == "NONE":
                continue
            notif_type = (
                "OVERDUE_ALERT"
                if dsr.reminder_level == "OVERDUE"
                else "DUE_DATE_REMINDER"
            )
            key = ("DATA_SUBJECT_REQUEST", dsr.id, notif_type)
            if key in existing_keys:
                continue
            notif = self._queue_notification(
                company_id=company_id,
                entity_type="DATA_SUBJECT_REQUEST",
                entity_id=dsr.id,
                notification_type=notif_type,
                recipient_role="Privacy Coordinator",
                recipient_masked=dsr.requester_email,
                channel="IN_APP",
                subject=(
                    f"{'OVERDUE' if dsr.is_overdue else 'Due Soon'}: "
                    f"{dsr.request_type.value} request ({dsr.requester_name})"
                ),
                message=(
                    f"DSR due on {dsr.due_date.strftime('%Y-%m-%d')} "
                    f"(status: {dsr.status.value})."
                ),
                due_at=dsr.due_date,
            )
            created.append(notif)

        # 2. Unreported open breaches approaching/past 72-hour window
        breaches = await self.list_breaches(company_id)
        for breach in breaches:
            if breach.reminder_level == "NONE":
                continue
            notif_type = (
                "OVERDUE_ALERT"
                if breach.reminder_level == "OVERDUE"
                else "DUE_DATE_REMINDER"
            )
            key = ("BREACH_INCIDENT", breach.id, notif_type)
            if key in existing_keys:
                continue
            notif = self._queue_notification(
                company_id=company_id,
                entity_type="BREACH_INCIDENT",
                entity_id=breach.id,
                notification_type=notif_type,
                recipient_role="Incident Commander",
                recipient_masked=None,
                channel="IN_APP",
                subject=f"72h Breach Reporting Reminder: {breach.title}",
                message=(
                    f"Breach detected {breach.detected_at.strftime('%Y-%m-%d %H:%M UTC')} "
                    "still has no recorded external notification."
                ),
                due_at=breach.reporting_deadline_at,
            )
            created.append(notif)

        if created:
            await self.db.commit()
        return [NotificationRecordResponse.model_validate(item) for item in created]

    async def acknowledge_notification(
        self,
        notification_id: uuid.UUID,
        company_id: uuid.UUID | None = None,
    ) -> NotificationRecordResponse:
        stmt = select(NotificationRecord).where(NotificationRecord.id == notification_id)
        if company_id is not None:
            stmt = stmt.where(NotificationRecord.company_id == company_id)
        res = await self.db.execute(stmt)
        notif = res.scalar_one_or_none()
        if notif is None:
            raise NotFoundError("NotificationRecord", notification_id)
        notif.status = "ACKNOWLEDGED"
        await self.db.commit()
        return NotificationRecordResponse.model_validate(notif)

    # -----------------------------------------------------------------------
    # Helpers
    # -----------------------------------------------------------------------

    async def _verify_company_user(
        self, company_id: uuid.UUID, user_id: uuid.UUID
    ) -> None:
        res = await self.db.execute(
            select(users_table.c.id).where(
                users_table.c.id == user_id,
                users_table.c.company_id == company_id,
            )
        )
        if res.fetchone() is None:
            raise AppError(
                message="Assigned user does not belong to this organization.",
                status_code=403,
            )

    def _record_audit(
        self,
        *,
        company_id: uuid.UUID,
        entity_type: str,
        entity_id: uuid.UUID,
        action: str,
        from_status: str | None,
        to_status: str | None,
        actor_id: uuid.UUID | None,
        actor_email: str | None,
        details: dict[str, Any] | None = None,
    ) -> ComplianceAuditLog:
        entry = ComplianceAuditLog(
            id=uuid.uuid4(),
            company_id=company_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            from_status=from_status,
            to_status=to_status,
            actor_id=actor_id,
            actor_email=mask_email(actor_email),
            details=details,
            created_at=datetime.now(UTC),
        )
        self.db.add(entry)
        return entry

    def _queue_notification(
        self,
        *,
        company_id: uuid.UUID,
        entity_type: str,
        entity_id: uuid.UUID,
        notification_type: str,
        recipient_role: str,
        recipient_masked: str | None,
        channel: str,
        subject: str,
        message: str,
        due_at: datetime | None = None,
    ) -> NotificationRecord:
        notif = NotificationRecord(
            id=uuid.uuid4(),
            company_id=company_id,
            entity_type=entity_type,
            entity_id=entity_id,
            notification_type=notification_type,
            recipient_role=recipient_role,
            recipient_masked=recipient_masked,
            channel=channel,
            subject=subject[:255],
            message=message,
            status="QUEUED",
            due_at=due_at,
            created_at=datetime.now(UTC),
        )
        self.db.add(notif)
        return notif

    @staticmethod
    def _to_consent_response(record: ConsentRecord) -> ConsentRecordResponse:
        return ConsentRecordResponse.model_validate(record)

    @staticmethod
    def _to_dsr_response(req: DataSubjectRequest, now: datetime) -> DsrResponse:
        is_overdue, days_until_due, reminder_level = _compute_dsr_reminder(
            req.status, req.due_date, now
        )
        return DsrResponse(
            id=req.id,
            company_id=req.company_id,
            request_type=req.request_type,
            requester_name=req.requester_name,
            requester_email=req.requester_email,
            status=req.status,
            received_at=req.received_at,
            due_date=req.due_date,
            completed_at=req.completed_at,
            assigned_to=req.assigned_to,
            notes=req.notes,
            resolution_summary=req.resolution_summary,
            is_overdue=is_overdue,
            days_until_due=days_until_due,
            reminder_level=reminder_level,
            created_at=req.created_at,
            updated_at=req.updated_at,
        )

    @staticmethod
    def _to_breach_response(
        breach: BreachIncident, now: datetime
    ) -> BreachIncidentResponse:
        deadline, reminder_level = _compute_breach_reminder(
            breach.status, breach.detected_at, breach.reported_at, now
        )
        return BreachIncidentResponse(
            id=breach.id,
            company_id=breach.company_id,
            title=breach.title,
            description=breach.description,
            detected_at=breach.detected_at,
            reported_at=breach.reported_at,
            affected_data_categories=list(breach.affected_data_categories or []),
            affected_data_subject_count=breach.affected_data_subject_count,
            severity=breach.severity,
            status=breach.status,
            actions_taken=breach.actions_taken,
            notifications_sent=breach.notifications_sent,
            created_by=breach.created_by,
            reporting_deadline_at=deadline,
            reminder_level=reminder_level,
            created_at=breach.created_at,
            updated_at=breach.updated_at,
        )
