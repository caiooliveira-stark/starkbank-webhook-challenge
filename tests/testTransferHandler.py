from time import sleep
from threading import Thread
from types import SimpleNamespace
from pytest import raises
from handlers import transferHandler
from handlers.transferHandler import TransferFailedError, transferCredit


def testTransferCreditSendsNetAmountToDestinationAccount(monkeypatch):
    gateway = _stubGateway(monkeypatch)
    transfer = transferCredit(
        project="project",
        event=_buildEvent(invoiceId="3", amount=1000, fee=10),
    )
    assert transfer.id == "transfer-1"
    assert gateway.createdDrafts == [
        {
            "name": "Stark Bank S.A.",
            "taxId": "20.018.183/0001-80",
            "bankCode": "20018183",
            "branchCode": "0001",
            "accountNumber": "6341320293482496",
            "accountType": "payment",
            "amount": 990,
            "externalId": "challenge-3",
            "tags": ["invoice-3"],
        },
    ]


def testTransferCreditUsesPaidAmountWhenItDiffersFromNominal(monkeypatch):
    gateway = _stubGateway(monkeypatch)
    transferCredit(
        project="project",
        event=_buildEvent(invoiceId="3", amount=1025, fee=10),
    )
    assert gateway.createdDrafts[0]["amount"] == 1015


def testTransferCreditDoesNothingWhenInvoiceWasAlreadyTransferred(monkeypatch):
    for status in ["created", "processing", "sending", "success"]:
        gateway = _stubGateway(monkeypatch, previousStatuses=[status])
        transfer = transferCredit(
            project="project",
            event=_buildEvent(invoiceId="3", amount=1000, fee=10),
        )
        assert transfer is None
        assert gateway.createdDrafts == []


def testTransferCreditSkipsWhenFeeConsumesWholeAmount(monkeypatch):
    gateway = _stubGateway(monkeypatch)
    for amount, fee in [(10, 10), (5, 10)]:
        assert transferCredit(
            project="project",
            event=_buildEvent(invoiceId="3", amount=amount, fee=fee),
        ) is None
    assert gateway.createdDrafts == []


def testTransferCreditChecksPreviousTransfersByInvoiceTagWithProject(monkeypatch):
    gateway = _stubGateway(monkeypatch)
    transferCredit(
        project="project",
        event=_buildEvent(invoiceId="3", amount=1000, fee=10),
    )
    assert gateway.queriedTags == [("project", "invoice-3")]


def testTransferCreditRetriesFailedTransferWithNewExternalIdKeepingTheTag(monkeypatch):
    gateway = _stubGateway(monkeypatch, statusesByTransferId={"transfer-1": ["failed"]})
    transfer = transferCredit(
        project="project",
        event=_buildEvent(invoiceId="3", amount=1000, fee=10),
    )
    assert transfer.id == "transfer-2"
    assert [draft["externalId"] for draft in gateway.createdDrafts] == ["challenge-3", "challenge-3-retry1"]
    assert [draft["tags"] for draft in gateway.createdDrafts] == [["invoice-3"], ["invoice-3"]]


def testTransferCreditRetriesAFailedTransferFoundOnRedelivery(monkeypatch):
    gateway = _stubGateway(monkeypatch, previousStatuses=["failed", "failed"])
    transfer = transferCredit(
        project="project",
        event=_buildEvent(invoiceId="3", amount=1000, fee=10),
    )
    assert transfer.id == "transfer-1"
    assert [draft["externalId"] for draft in gateway.createdDrafts] == ["challenge-3-retry2"]


def testTransferCreditRaisesAfterTheLastFailedAttempt(monkeypatch):
    gateway = _stubGateway(
        monkeypatch,
        statusesByTransferId={"transfer-1": ["failed"], "transfer-2": ["failed"], "transfer-3": ["failed"]},
    )
    with raises(TransferFailedError):
        transferCredit(
            project="project",
            event=_buildEvent(invoiceId="3", amount=1000, fee=10),
        )
    assert len(gateway.createdDrafts) == 3


def testTransferCreditDoesNotCreateAnotherTransferWhenAllAttemptsAlreadyFailed(monkeypatch):
    gateway = _stubGateway(monkeypatch, previousStatuses=["failed", "failed", "failed"])
    with raises(TransferFailedError):
        transferCredit(
            project="project",
            event=_buildEvent(invoiceId="3", amount=1000, fee=10),
        )
    assert gateway.createdDrafts == []


def testTransferCreditWaitsWhileTheTransferIsStillBeingValidated(monkeypatch):
    gateway = _stubGateway(monkeypatch, statusesByTransferId={"transfer-1": ["created", "created", "processing"]})
    transfer = transferCredit(
        project="project",
        event=_buildEvent(invoiceId="3", amount=1000, fee=10),
    )
    assert transfer.id == "transfer-1"
    assert gateway.sleeps == [transferHandler.statusPollSeconds] * 2


def testTransferCreditAcceptsTheTransferWhenValidationOutlastsTheWait(monkeypatch):
    gateway = _stubGateway(monkeypatch, statusesByTransferId={"transfer-1": ["created"] * 20})
    transfer = transferCredit(
        project="project",
        event=_buildEvent(invoiceId="3", amount=1000, fee=10),
    )
    assert transfer.id == "transfer-1"
    assert len(gateway.createdDrafts) == 1
    assert len(gateway.sleeps) == transferHandler.statusPollCount


def testTransferCreditCreatesOnlyOneTransferWhenTheSameCreditArrivesTwiceAtOnce(monkeypatch):
    createdTags = []

    def slowCreateTransfer(project, transferDraft):
        sleep(0.02)
        createdTags.append(transferDraft["tags"][0])
        return SimpleNamespace(id="transfer")

    monkeypatch.setattr(
        transferHandler,
        "queryTransferStatuses",
        lambda project, tag: ["processing"] if tag in createdTags else [],
    )
    monkeypatch.setattr(transferHandler, "createTransfer", slowCreateTransfer)
    monkeypatch.setattr(transferHandler, "getTransferStatus", lambda project, transferId: "processing")
    threads = [
        Thread(
            target=transferCredit,
            kwargs={"project": "project", "event": _buildEvent(invoiceId="7", amount=1000, fee=10)},
        )
        for _ in range(4)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert createdTags == ["invoice-7"]


def testTransferCreditPicksTheSameLockForTheSameInvoice():
    assert transferHandler._lockFor("invoice-7") is transferHandler._lockFor("invoice-7")


def testTransferCreditDoesNotWaitForTheLockOfAnotherInvoice(monkeypatch):
    _stubGateway(monkeypatch)
    busyKey, freeInvoiceId = _findInvoicesWithDifferentLocks()
    with transferHandler._lockFor(busyKey):
        transfer = transferCredit(
            project="project",
            event=_buildEvent(invoiceId=freeInvoiceId, amount=1000, fee=10),
        )
    assert transfer.id == "transfer-1"


def _findInvoicesWithDifferentLocks():
    busyKey = "invoice-0"
    for candidate in range(1, 1000):
        if transferHandler._lockFor(f"invoice-{candidate}") is not transferHandler._lockFor(busyKey):
            return busyKey, str(candidate)
    raise AssertionError("every key hashed to the same lock")


def _stubGateway(monkeypatch, previousStatuses=None, statusesByTransferId=None):
    gateway = SimpleNamespace(createdDrafts=[], queriedTags=[], sleeps=[])
    pendingStatuses = {key: list(statuses) for key, statuses in (statusesByTransferId or {}).items()}

    def fakeQueryTransferStatuses(project, tag):
        gateway.queriedTags.append((project, tag))
        return list(previousStatuses or [])

    def fakeCreateTransfer(project, transferDraft):
        gateway.createdDrafts.append(transferDraft)
        return SimpleNamespace(id=f"transfer-{len(gateway.createdDrafts)}")

    def fakeGetTransferStatus(project, transferId):
        statuses = pendingStatuses.get(transferId, ["processing"])
        return statuses.pop(0) if len(statuses) > 1 else statuses[0]

    monkeypatch.setattr(transferHandler, "queryTransferStatuses", fakeQueryTransferStatuses)
    monkeypatch.setattr(transferHandler, "createTransfer", fakeCreateTransfer)
    monkeypatch.setattr(transferHandler, "getTransferStatus", fakeGetTransferStatus)
    monkeypatch.setattr(transferHandler, "sleep", gateway.sleeps.append)
    return gateway


def _buildEvent(invoiceId, amount, fee):
    return SimpleNamespace(
        log=SimpleNamespace(
            invoice=SimpleNamespace(
                id=invoiceId,
                amount=amount,
                fee=fee,
            ),
        ),
    )
