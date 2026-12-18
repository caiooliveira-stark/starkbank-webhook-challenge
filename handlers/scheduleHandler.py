from time import sleep
from logging import getLogger
from datetime import datetime, timezone
from starkbank.error import StarkError
from utils.schedule import listPendingSlots
from handlers.invoiceHandler import issueInvoices

logger = getLogger(__name__)


def runSchedule(project, startedAt, resumedAt):
    pendingSlots = listPendingSlots(
        startedAt=startedAt,
        resumedAt=resumedAt,
    )
    logger.info(f"Schedule started at {startedAt.isoformat()} with {len(pendingSlots)} pending slots")
    for slot in pendingSlots:
        _sleepUntil(slot)
        _issueInvoicesForSlot(
            project=project,
            slot=slot,
        )


def _issueInvoicesForSlot(project, slot):
    # Connection timeouts are already repeated by the gateway. Any other failure loses the slot on purpose: repeating it
    # could duplicate invoices, and the next slots must still run
    try:
        invoices = issueInvoices(project)
    except StarkError as starkError:
        logger.error(f"Failed to issue invoices for slot {slot.isoformat()}: {starkError!r}")
        return
    logger.info(f"Issued {len(invoices)} invoices for slot {slot.isoformat()}")


def _sleepUntil(moment):
    secondsToWait = (moment - datetime.now(timezone.utc)).total_seconds()
    if secondsToWait > 0:
        sleep(secondsToWait)
