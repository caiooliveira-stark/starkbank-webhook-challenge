from time import sleep
from threading import Lock
from logging import getLogger
from gateways.starkGateway import createTransfer, getTransferStatus, queryTransferStatuses

logger = getLogger(__name__)
destinationAccount = {
    "name": "Stark Bank S.A.",
    "taxId": "20.018.183/0001-80",
    "bankCode": "20018183",
    "branchCode": "0001",
    "accountNumber": "6341320293482496",
    "accountType": "payment",
}
# Stark Bank rejected as "Duplicated transfer" every first Transfer whose externalId was exactly `invoice-<id>` of a
# credited Invoice, while `invoice-<id>-retry1` and `challenge-<id>` were accepted. The tag keeps the `invoice-` form.
externalIdPrefix = "challenge"
failedStatus = "failed"
pendingStatus = "created"
maxAttempts = 3
statusPollCount = 10
statusPollSeconds = 1
# Stark Bank validates a Transfer after create returns. A rejection (observed as "Duplicated transfer") shows up within
# about a second as `failed`, while an accepted one leaves `created` for `processing` or `sending`.
# Two deliveries of the same credit must not both pass the status check, or a rejected copy would trigger a retry that
# pays twice. A lock per invoice key closes that gap inside one process. A fixed set of locks picked by hash keeps
# unrelated credits from waiting on each other without growing state.
lockCount = 16
transferLocks = tuple(Lock() for _ in range(lockCount))


class TransferFailedError(Exception):
    pass


def transferCredit(project, event):
    invoice = event.log.invoice
    netAmount = invoice.amount - invoice.fee
    if netAmount <= 0:
        logger.warning(
            f"Skipping transfer: invoice {invoice.id} has no net amount (amount={invoice.amount}, fee={invoice.fee})"
        )
        return None
    # One credit per invoice: the id is stable across webhook redeliveries, which makes the transfer idempotent
    transferKey = f"invoice-{invoice.id}"
    with _lockFor(transferKey):
        return _transferOnce(
            project=project,
            invoiceId=invoice.id,
            netAmount=netAmount,
            transferKey=transferKey,
        )


def _transferOnce(project, invoiceId, netAmount, transferKey):
    # Failed attempts keep their externalId, so each new attempt needs its own. Anything not failed counts as done.
    statuses = queryTransferStatuses(project=project, tag=transferKey)
    if any(status != failedStatus for status in statuses):
        logger.info(f"Skipping transfer: invoice {invoiceId} was already transferred")
        return None
    for attempt in range(len(statuses), maxAttempts):
        transfer = createTransfer(
            project=project,
            transferDraft={
                **destinationAccount,
                "amount": netAmount,
                "externalId": _buildExternalId(invoiceId=invoiceId, attempt=attempt),
                "tags": [transferKey],
            },
        )
        if _waitForValidation(project=project, transferId=transfer.id) != failedStatus:
            logger.info(f"Transfer {transfer.id} of {netAmount} created for invoice {invoiceId}")
            return transfer
        logger.warning(f"Transfer {transfer.id} for invoice {invoiceId} failed on attempt {attempt + 1}")
    raise TransferFailedError(f"Transfer for invoice {invoiceId} failed {maxAttempts} times")


def _buildExternalId(invoiceId, attempt):
    externalId = f"{externalIdPrefix}-{invoiceId}"
    if attempt == 0:
        return externalId
    return f"{externalId}-retry{attempt}"


def _waitForValidation(project, transferId):
    status = pendingStatus
    for _ in range(statusPollCount):
        status = getTransferStatus(project=project, transferId=transferId)
        if status != pendingStatus:
            return status
        sleep(statusPollSeconds)
    return status


def _lockFor(transferKey):
    return transferLocks[hash(transferKey) % lockCount]
