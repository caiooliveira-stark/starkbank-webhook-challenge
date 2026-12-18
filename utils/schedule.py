from datetime import timedelta

issueInterval = timedelta(hours=3)
issueDuration = timedelta(hours=24)


def listSlots(startedAt):
    slotCount = issueDuration // issueInterval
    return [startedAt + issueInterval * slotIndex for slotIndex in range(slotCount)]


def listPendingSlots(startedAt, resumedAt):
    return [slot for slot in listSlots(startedAt) if slot >= resumedAt]
