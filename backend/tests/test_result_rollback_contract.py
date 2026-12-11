"""Local rollback safety and Cloud reconciliation contract regressions."""

from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.domains.exams.exceptions import ExamStateError
from app.domains.results.models import ResultSyncStatus
from app.domains.results.rollback_schemas import (
    CloudRollbackItem,
    CloudRollbackResponse,
)
from app.domains.results.rollback_service import ResultRollbackService

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


def test_rollback_statuses_stay_distinct_from_sync_retries():
    assert ResultSyncStatus.ROLLBACK_PENDING not in {
        ResultSyncStatus.PENDING,
        ResultSyncStatus.FAILED,
    }
    assert ResultSyncStatus.ROLLED_BACK not in {
        ResultSyncStatus.PENDING,
        ResultSyncStatus.FAILED,
    }


def test_cloud_rollback_acknowledgment_validates_all_members():
    student = uuid4()
    response = CloudRollbackResponse(
        operation_id=uuid4(),
        source_batch_id=uuid4(),
        status="partially_completed",
        target_count=2,
        completed_count=1,
        rejected_count=1,
        items=[
            CloudRollbackItem(student_id=student, status="completed"),
            CloudRollbackItem(
                student_id=uuid4(), status="rejected", error_code="RESULT_NOT_DRAFT"
            ),
        ],
    )
    assert response.items[1].error_code == "RESULT_NOT_DRAFT"


@pytest.mark.parametrize("reason", ["", "a", "   "])
def test_rollback_requires_meaningful_reason(reason):
    with pytest.raises(ExamStateError):
        ResultRollbackService._reason(reason)


async def test_admin_only_rollback():
    with pytest.raises(Exception, match="administrator"):
        await ResultRollbackService.begin(
            AsyncMock(),
            actor=SimpleNamespace(role="teacher", is_active=True),
            reason="Wrong answer key",
            result_id=uuid4(),
        )


async def test_exam_resync_only_releases_latest_withdrawn_results(monkeypatch):
    from app.domains.attempts.repository import AttemptRepository
    from app.domains.audit.repository import AuditRepository
    from app.domains.exams.execution_models import ExamResultDisposition
    from app.domains.exams.execution_repository import ExamExecutionRepository
    from app.domains.exams.models import ExamStatus
    from app.domains.exams.repository import ExamRepository
    from app.domains.results.repository import ResultRepository

    exam_id = uuid4()
    actor = SimpleNamespace(id=uuid4(), role="admin", is_active=True)

    def withdrawn():
        return SimpleNamespace(
            id=uuid4(),
            candidate_id=uuid4(),
            attempt_id=uuid4(),
            sync_status=ResultSyncStatus.ROLLED_BACK,
            sync_batch_id=None,
            rollback_operation_id=uuid4(),
            rollback_original_batch_id=uuid4(),
            synced_at=None,
            sync_error=None,
        )

    eligible, superseded = withdrawn(), withdrawn()
    original_batch = eligible.rollback_original_batch_id
    db = AsyncMock()
    db.execute.return_value = SimpleNamespace(
        scalars=lambda: SimpleNamespace(all=lambda: [eligible, superseded])
    )
    monkeypatch.setattr(
        ExamRepository,
        "get_exam_by_id",
        AsyncMock(return_value=SimpleNamespace(id=exam_id, status=ExamStatus.CLOSED)),
    )
    monkeypatch.setattr(
        ExamExecutionRepository,
        "get_control",
        AsyncMock(
            return_value=SimpleNamespace(
                operation=None, result_disposition=ExamResultDisposition.APPROVED
            )
        ),
    )
    monkeypatch.setattr(
        AttemptRepository,
        "get_attempt_by_candidate_id",
        AsyncMock(
            side_effect=[
                SimpleNamespace(id=eligible.attempt_id),
                SimpleNamespace(id=uuid4()),
            ]
        ),
    )
    save = AsyncMock()
    audit = AsyncMock()
    monkeypatch.setattr(ResultRepository, "save_results", save)
    monkeypatch.setattr(AuditRepository, "add_event", audit)

    assert await ResultRollbackService.resync_exam(
        db, actor=actor, exam_id=exam_id
    ) == (1, 1)
    assert eligible.sync_status == ResultSyncStatus.PENDING
    assert eligible.rollback_operation_id is None
    assert eligible.rollback_original_batch_id == original_batch
    assert superseded.sync_status == ResultSyncStatus.ROLLED_BACK
    save.assert_awaited_once_with(db, [eligible])
    audit.assert_awaited_once()
    db.commit.assert_awaited_once()
    query = str(db.execute.call_args.args[0])
    assert "exam_results.exam_id" in query
    assert "exam_results.sync_status" in query
    assert "exam_results.voided_at IS NULL" in query

    db.execute.return_value = SimpleNamespace(
        scalars=lambda: SimpleNamespace(all=lambda: [])
    )
    assert await ResultRollbackService.resync_exam(
        db, actor=actor, exam_id=exam_id
    ) == (0, 0)
    audit.assert_awaited_once()


async def test_exam_resync_requires_admin():
    with pytest.raises(Exception, match="administrator"):
        await ResultRollbackService.resync_exam(
            AsyncMock(),
            actor=SimpleNamespace(role="teacher", is_active=True),
            exam_id=uuid4(),
        )
