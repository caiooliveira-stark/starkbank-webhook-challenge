from json import dumps
from types import SimpleNamespace
from pytest import raises
from ellipticcurve import Ecdsa, PrivateKey
from starkbank.key import create
from starkcore.error import UnknownError
from starkcore.utils import parse
from starkcore.utils.cache import cache
from gateways import starkGateway
from gateways.starkGateway import (
    InvalidEventSignatureError,
    buildProject,
    createInvoices,
    createTransfer,
    createWebhook,
    getTransferStatus,
    parseEvent,
    queryTransferStatuses,
    queryWebhookUrls,
)


def testBuildProjectTargetsSandboxWithGivenCredentials():
    privateKey, _ = create()
    project = buildProject(
        projectId="5656565656565656",
        privateKey=privateKey,
    )
    assert project.environment == "sandbox"
    assert project.id == "5656565656565656"
    assert project.pem == privateKey


def testCreateInvoicesBuildsSdkInvoicesAndSendsWithProject(monkeypatch):
    receivedCalls = []

    def fakeCreateStarkInvoices(invoices, user):
        receivedCalls.append((invoices, user))
        return invoices

    monkeypatch.setattr(starkGateway, "createStarkInvoices", fakeCreateStarkInvoices)
    createdInvoices = createInvoices(
        project="project",
        invoiceDrafts=[
            {"amount": 1500, "name": "Ana Silva", "taxId": "012.345.678-90", "tags": ["a"]},
            {"amount": 2500, "name": "Bruno Lima", "taxId": "098.765.432-10", "tags": ["b"]},
        ],
    )
    sentInvoices, sentUser = receivedCalls[0]
    assert sentUser == "project"
    assert [(invoice.amount, invoice.name, invoice.tax_id, invoice.tags) for invoice in sentInvoices] == [
        (1500, "Ana Silva", "012.345.678-90", ["a"]),
        (2500, "Bruno Lima", "098.765.432-10", ["b"]),
    ]
    assert createdInvoices == sentInvoices


def testCreateInvoicesRepeatsTheRequestWhenTheConnectionTimesOut(monkeypatch):
    attempts = _stubInvoiceCreation(
        monkeypatch,
        failures=[_buildConnectTimeout(), _buildConnectTimeout()],
    )
    createdInvoices = createInvoices(
        project="project",
        invoiceDrafts=[{"amount": 1500, "name": "Ana Silva", "taxId": "012.345.678-90", "tags": ["a"]}],
    )
    assert len(attempts.calls) == 3
    assert attempts.sleeps == [starkGateway.invoiceRetrySeconds] * 2
    assert createdInvoices == attempts.calls[-1]


def testCreateInvoicesGivesUpAfterTheLastConnectTimeout(monkeypatch):
    attempts = _stubInvoiceCreation(
        monkeypatch,
        failures=[_buildConnectTimeout()] * 3,
    )
    with raises(UnknownError):
        createInvoices(
            project="project",
            invoiceDrafts=[{"amount": 1500, "name": "Ana Silva", "taxId": "012.345.678-90", "tags": ["a"]}],
        )
    assert len(attempts.calls) == starkGateway.maxInvoiceAttempts


def testCreateInvoicesNeverRepeatsAFailureThatMayHaveCreatedInvoices(monkeypatch):
    attempts = _stubInvoiceCreation(
        monkeypatch,
        failures=[UnknownError("ReadTimeout: HTTPSConnectionPool read timed out")],
    )
    with raises(UnknownError):
        createInvoices(
            project="project",
            invoiceDrafts=[{"amount": 1500, "name": "Ana Silva", "taxId": "012.345.678-90", "tags": ["a"]}],
        )
    assert len(attempts.calls) == 1
    assert attempts.sleeps == []


def testParseEventReturnsEventWhenSignatureMatchesStarkPublicKey(monkeypatch):
    content, signature = _signEventContent(monkeypatch)
    event = parseEvent(
        project="project",
        content=content,
        signature=signature,
    )
    assert event.subscription == "invoice"
    assert event.log.type == "credited"
    assert event.log.invoice.amount == 1000


def testParseEventRaisesWhenContentWasTampered(monkeypatch):
    content, signature = _signEventContent(monkeypatch)
    with raises(InvalidEventSignatureError):
        parseEvent(
            project="project",
            content=content.replace("1000", "9999"),
            signature=signature,
        )


def testParseEventRaisesWhenSignatureIsMissing(monkeypatch):
    content, _ = _signEventContent(monkeypatch)
    with raises(InvalidEventSignatureError):
        parseEvent(
            project="project",
            content=content,
            signature=None,
        )


def testQueryWebhookUrlsReturnsOnlyUrls(monkeypatch):
    monkeypatch.setattr(
        starkGateway,
        "queryStarkWebhooks",
        lambda user: iter([SimpleNamespace(url="https://a.example.com"), SimpleNamespace(url="https://b.example.com")]),
    )
    assert queryWebhookUrls("project") == ["https://a.example.com", "https://b.example.com"]


def testCreateWebhookSendsUrlSubscriptionsAndProject(monkeypatch):
    receivedCalls = []

    def fakeCreateStarkWebhook(url, subscriptions, user):
        receivedCalls.append((url, subscriptions, user))
        return "webhook"

    monkeypatch.setattr(starkGateway, "createStarkWebhook", fakeCreateStarkWebhook)
    webhook = createWebhook(
        project="project",
        url="https://app.example.com/webhook",
        subscriptions=["invoice"],
    )
    assert webhook == "webhook"
    assert receivedCalls == [("https://app.example.com/webhook", ["invoice"], "project")]


def testQueryTransferStatusesQueriesByTagAndReturnsEveryStatus(monkeypatch):
    receivedQueries = []

    def fakeQueryStarkTransfers(tags, user):
        receivedQueries.append((tags, user))
        return iter([SimpleNamespace(status="failed"), SimpleNamespace(status="success")])

    monkeypatch.setattr(starkGateway, "queryStarkTransfers", fakeQueryStarkTransfers)
    statuses = queryTransferStatuses(project="project", tag="invoice-3")
    assert statuses == ["failed", "success"]
    assert receivedQueries == [(["invoice-3"], "project")]


def testQueryTransferStatusesReturnsNothingWhenThereIsNoTransfer(monkeypatch):
    monkeypatch.setattr(starkGateway, "queryStarkTransfers", lambda tags, user: iter([]))
    assert queryTransferStatuses(project="project", tag="invoice-3") == []


def testGetTransferStatusFetchesTheTransferWithProject(monkeypatch):
    receivedCalls = []

    def fakeGetStarkTransfer(id, user):
        receivedCalls.append((id, user))
        return SimpleNamespace(status="processing")

    monkeypatch.setattr(starkGateway, "getStarkTransfer", fakeGetStarkTransfer)
    assert getTransferStatus(project="project", transferId="55") == "processing"
    assert receivedCalls == [("55", "project")]


def testCreateTransferBuildsSdkTransferAndReturnsTheCreatedOne(monkeypatch):
    receivedCalls = []

    def fakeCreateStarkTransfers(transfers, user):
        receivedCalls.append((transfers, user))
        return transfers

    monkeypatch.setattr(starkGateway, "createStarkTransfers", fakeCreateStarkTransfers)
    transfer = createTransfer(
        project="project",
        transferDraft={
            "amount": 990,
            "name": "Stark Bank S.A.",
            "taxId": "20.018.183/0001-80",
            "bankCode": "20018183",
            "branchCode": "0001",
            "accountNumber": "6341320293482496",
            "accountType": "payment",
            "externalId": "invoice-3",
            "tags": ["invoice-3"],
        },
    )
    sentTransfers, sentUser = receivedCalls[0]
    assert sentUser == "project"
    assert sentTransfers == [transfer]
    assert (transfer.amount, transfer.name, transfer.tax_id) == (990, "Stark Bank S.A.", "20.018.183/0001-80")
    assert (transfer.bank_code, transfer.branch_code) == ("20018183", "0001")
    assert (transfer.account_number, transfer.account_type) == ("6341320293482496", "payment")
    assert (transfer.external_id, transfer.tags) == ("invoice-3", ["invoice-3"])


def _signEventContent(monkeypatch):
    # Stands in for Stark Bank: signs with a fresh key whose public half is the one the SDK has cached.
    # A failed check makes the SDK refetch public keys, so that request is answered locally with the same key.
    privateKey = PrivateKey()
    publicKeyResponse = SimpleNamespace(json=lambda: {"publicKeys": [{"content": privateKey.publicKey().toPem()}]})
    monkeypatch.setitem(cache, "stark-public-key", privateKey.publicKey())
    monkeypatch.setattr(parse, "get_raw", lambda **requestArguments: publicKeyResponse)
    content = dumps({
        "event": {
            "id": "1",
            "log": {
                "id": "2",
                "created": "2026-01-01T00:00:00.000000+00:00",
                "type": "credited",
                "errors": [],
                "invoice": {
                    "id": "3",
                    "amount": 1000,
                    "fee": 10,
                    "name": "Ana Silva",
                    "taxId": "012.345.678-90",
                    "status": "paid",
                },
            },
            "created": "2026-01-01T00:00:00.000000+00:00",
            "isDelivered": False,
            "subscription": "invoice",
            "workspaceId": "4",
        },
    })
    return content, Ecdsa.sign(message=content, privateKey=privateKey).toBase64()


def _buildConnectTimeout():
    return UnknownError("ConnectTimeout: HTTPSConnectionPool(host='sandbox.api.starkbank.com', port=443)")


def _stubInvoiceCreation(monkeypatch, failures):
    attempts = SimpleNamespace(calls=[], sleeps=[])
    pendingFailures = list(failures)

    def fakeCreateStarkInvoices(invoices, user):
        attempts.calls.append(invoices)
        if pendingFailures:
            raise pendingFailures.pop(0)
        return invoices

    monkeypatch.setattr(starkGateway, "createStarkInvoices", fakeCreateStarkInvoices)
    monkeypatch.setattr(starkGateway, "sleep", attempts.sleeps.append)
    return attempts
