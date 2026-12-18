from datetime import datetime, timedelta, timezone
from pytest import raises
from starkbank.error import StarkError
from utils import schedule
from handlers import scheduleHandler
from handlers.scheduleHandler import runSchedule


def testRunScheduleIssuesInvoicesAtEachSlotNotBeforeItsTime(monkeypatch):
    startedAt = _useShortWindow(monkeypatch)
    issuedAt = _stubIssueInvoices(monkeypatch)
    runSchedule(
        project="project",
        startedAt=startedAt,
        resumedAt=startedAt,
    )
    slots = schedule.listSlots(startedAt)
    assert len(issuedAt) == len(slots) == 3
    for issueTime, slot in zip(issuedAt, slots):
        assert issueTime >= slot - timedelta(milliseconds=5)


def testRunScheduleSkipsSlotsBeforeResumeTime(monkeypatch):
    startedAt = _useShortWindow(monkeypatch)
    issuedAt = _stubIssueInvoices(monkeypatch)
    runSchedule(
        project="project",
        startedAt=startedAt,
        resumedAt=startedAt + timedelta(milliseconds=10),
    )
    assert len(issuedAt) == 2


def testRunSchedulePassesProjectToInvoiceIssuing(monkeypatch):
    startedAt = _useShortWindow(monkeypatch)
    receivedProjects = []
    monkeypatch.setattr(scheduleHandler, "issueInvoices", lambda project: receivedProjects.append(project) or [])
    runSchedule(
        project="project",
        startedAt=startedAt,
        resumedAt=startedAt,
    )
    assert receivedProjects == ["project", "project", "project"]


def testRunScheduleKeepsGoingAfterAStarkBankFailure(monkeypatch):
    startedAt = _useShortWindow(monkeypatch)
    callCount = []

    def failingOnceIssueInvoices(project):
        callCount.append(project)
        if len(callCount) == 1:
            raise StarkError("temporary failure")
        return []

    monkeypatch.setattr(scheduleHandler, "issueInvoices", failingOnceIssueInvoices)
    runSchedule(
        project="project",
        startedAt=startedAt,
        resumedAt=startedAt,
    )
    assert len(callCount) == 3


def testRunScheduleDoesNotHideUnexpectedErrors(monkeypatch):
    startedAt = _useShortWindow(monkeypatch)

    def brokenIssueInvoices(project):
        raise KeyError("bug")

    monkeypatch.setattr(scheduleHandler, "issueInvoices", brokenIssueInvoices)
    with raises(KeyError):
        runSchedule(
            project="project",
            startedAt=startedAt,
            resumedAt=startedAt,
        )


def _useShortWindow(monkeypatch):
    # Same rules at millisecond scale: 3 slots, 20 ms apart, the first one 30 ms from now
    monkeypatch.setattr(schedule, "issueInterval", timedelta(milliseconds=20))
    monkeypatch.setattr(schedule, "issueDuration", timedelta(milliseconds=60))
    return datetime.now(timezone.utc) + timedelta(milliseconds=30)


def _stubIssueInvoices(monkeypatch):
    issuedAt = []

    def fakeIssueInvoices(project):
        issuedAt.append(datetime.now(timezone.utc))
        return []

    monkeypatch.setattr(scheduleHandler, "issueInvoices", fakeIssueInvoices)
    return issuedAt
