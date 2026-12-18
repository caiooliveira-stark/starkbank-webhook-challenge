from datetime import datetime, timedelta, timezone
from utils.schedule import listPendingSlots, listSlots

startedAt = datetime(2026, 12, 18, 9, 0, tzinfo=timezone.utc)


def testListSlotsHasEightSlotsThreeHoursApart():
    slots = listSlots(startedAt)
    assert len(slots) == 8
    assert slots[0] == startedAt
    assert slots[-1] == startedAt + timedelta(hours=21)
    assert {later - earlier for earlier, later in zip(slots, slots[1:])} == {timedelta(hours=3)}


def testListPendingSlotsKeepsEverySlotWhenResumedAtTheStart():
    assert listPendingSlots(startedAt=startedAt, resumedAt=startedAt) == listSlots(startedAt)


def testListPendingSlotsKeepsSlotThatStartsExactlyAtResumeTime():
    pendingSlots = listPendingSlots(
        startedAt=startedAt,
        resumedAt=startedAt + timedelta(hours=3),
    )
    assert pendingSlots == listSlots(startedAt)[1:]


def testListPendingSlotsSkipsSlotsAlreadyPassedWhenResumedInTheMiddle():
    pendingSlots = listPendingSlots(
        startedAt=startedAt,
        resumedAt=startedAt + timedelta(hours=4),
    )
    assert pendingSlots == listSlots(startedAt)[2:]


def testListPendingSlotsIsEmptyAfterTheWindow():
    assert listPendingSlots(startedAt=startedAt, resumedAt=startedAt + timedelta(hours=22)) == []
