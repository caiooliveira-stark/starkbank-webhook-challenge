from types import SimpleNamespace
from handlers import webhookHandler
from handlers.webhookHandler import ensureWebhook, handleEvent, isChallengeInvoiceCredit


def testIsChallengeInvoiceCreditAcceptsCreditedInvoiceEvent():
    assert isChallengeInvoiceCredit(_buildEvent(subscription="invoice", logType="credited"))


def testIsChallengeInvoiceCreditRejectsOtherInvoiceLogTypes():
    for logType in ["created", "paid", "canceled", "expired", "overdue", "refunded", "reversed", "updated"]:
        assert not isChallengeInvoiceCredit(_buildEvent(subscription="invoice", logType=logType))


def testIsChallengeInvoiceCreditRejectsOtherSubscriptions():
    assert not isChallengeInvoiceCredit(_buildEvent(subscription="transfer", logType="credited"))


def testIsChallengeInvoiceCreditRejectsInvoicesIssuedByAnyoneElse():
    assert not isChallengeInvoiceCredit(_buildEvent(subscription="invoice", logType="credited", tags=["other-app"]))
    assert not isChallengeInvoiceCredit(_buildEvent(subscription="invoice", logType="credited", tags=[]))
    assert not isChallengeInvoiceCredit(_buildEvent(subscription="invoice", logType="credited", tags=None))


def testHandleEventTransfersCreditAndReportsItWasHandled(monkeypatch):
    transferredEvents = []

    def fakeTransferCredit(project, event):
        transferredEvents.append((project, event))

    monkeypatch.setattr(webhookHandler, "transferCredit", fakeTransferCredit)
    event = _buildEvent(subscription="invoice", logType="credited")
    assert handleEvent(project="project", event=event) is True
    assert transferredEvents == [("project", event)]


def testHandleEventIgnoresOtherEventsWithoutTransferring(monkeypatch):
    def failingTransferCredit(project, event):
        raise AssertionError("must not transfer for a non credit event")

    monkeypatch.setattr(webhookHandler, "transferCredit", failingTransferCredit)
    event = _buildEvent(subscription="invoice", logType="created")
    assert handleEvent(project="project", event=event) is False


def testHandleEventDoesNotTransferCreditOfInvoiceFromAnotherApp(monkeypatch):
    def failingTransferCredit(project, event):
        raise AssertionError("must not transfer a credit that this app did not issue")

    monkeypatch.setattr(webhookHandler, "transferCredit", failingTransferCredit)
    event = _buildEvent(subscription="invoice", logType="credited", tags=["other-app"])
    assert handleEvent(project="project", event=event) is False


def testEnsureWebhookCreatesInvoiceWebhookWhenUrlIsNew(monkeypatch):
    createdWebhooks = []

    def fakeCreateWebhook(project, url, subscriptions):
        createdWebhooks.append((project, url, subscriptions))
        return "webhook"

    monkeypatch.setattr(webhookHandler, "queryWebhookUrls", lambda project: ["https://other.example.com"])
    monkeypatch.setattr(webhookHandler, "createWebhook", fakeCreateWebhook)
    assert ensureWebhook(project="project", url="https://app.example.com/webhook") == "webhook"
    assert createdWebhooks == [("project", "https://app.example.com/webhook", ["invoice"])]


def testEnsureWebhookDoesNothingWhenUrlIsAlreadyRegistered(monkeypatch):
    def failingCreateWebhook(project, url, subscriptions):
        raise AssertionError("must not create a duplicated webhook")

    monkeypatch.setattr(webhookHandler, "queryWebhookUrls", lambda project: ["https://app.example.com/webhook"])
    monkeypatch.setattr(webhookHandler, "createWebhook", failingCreateWebhook)
    assert ensureWebhook(project="project", url="https://app.example.com/webhook") is None


def _buildEvent(subscription, logType, tags=("starkbank-webhook-challenge",)):
    return SimpleNamespace(
        subscription=subscription,
        log=SimpleNamespace(
            type=logType,
            invoice=SimpleNamespace(tags=tags),
        ),
    )
