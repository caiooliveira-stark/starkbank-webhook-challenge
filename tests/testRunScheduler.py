from datetime import datetime, timezone
from pytest import raises
import runScheduler


def testMainStartsNowWhenNoStartIsGiven(monkeypatch):
    receivedCalls = _stubRunSchedule(monkeypatch, arguments=[])
    startedAt, resumedAt = receivedCalls[0]
    assert startedAt == resumedAt
    assert startedAt.tzinfo is not None


def testMainUsesGivenStartAndResumesFromNow(monkeypatch):
    receivedCalls = _stubRunSchedule(monkeypatch, arguments=["--start", "2026-12-18T09:00:00+00:00"])
    startedAt, resumedAt = receivedCalls[0]
    assert startedAt == datetime(2026, 12, 18, 9, 0, tzinfo=timezone.utc)
    assert resumedAt > startedAt


def testMainRejectsStartWithoutTimezone(monkeypatch):
    with raises(SystemExit):
        _stubRunSchedule(monkeypatch, arguments=["--start", "2026-12-18T09:00:00"])


def testMainRejectsStartThatIsNotATimestamp(monkeypatch):
    with raises(SystemExit):
        _stubRunSchedule(monkeypatch, arguments=["--start", "tomorrow"])


def _stubRunSchedule(monkeypatch, arguments):
    receivedCalls = []

    def fakeRunSchedule(project, startedAt, resumedAt):
        receivedCalls.append((startedAt, resumedAt))

    monkeypatch.setattr(runScheduler, "runSchedule", fakeRunSchedule)
    monkeypatch.setattr(runScheduler, "loadProject", lambda: "project")
    monkeypatch.setattr("sys.argv", ["runScheduler.py", *arguments])
    runScheduler.main()
    return receivedCalls
