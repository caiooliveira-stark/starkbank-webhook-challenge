from types import SimpleNamespace
from starkbank.error import StarkError
from app import createApp
from handlers import webhookHandler
from middlewares import eventMiddleware
from gateways.starkGateway import InvalidEventSignatureError


def testWebhookTransfersCreditedInvoiceWithAppProject(monkeypatch):
    event = _buildEvent(logType="credited")
    _stubParseEvent(monkeypatch, event=event)
    transferredEvents = _stubTransferCredit(monkeypatch)
    response = _post(headers={"Digital-Signature": "signature"})
    assert response.status_code == 200
    assert response.get_json() == {"handled": True}
    assert transferredEvents == [("project", event)]


def testWebhookAcknowledgesOtherEventsWithoutHandling(monkeypatch):
    _stubParseEvent(monkeypatch, event=_buildEvent(logType="created"))
    transferredEvents = _stubTransferCredit(monkeypatch)
    response = _post(headers={"Digital-Signature": "signature"})
    assert response.status_code == 200
    assert response.get_json() == {"handled": False}
    assert transferredEvents == []


def testWebhookParsesRawBodyAndHeaderWithProject(monkeypatch):
    receivedCalls = _stubParseEvent(monkeypatch, event=_buildEvent(logType="credited"))
    _stubTransferCredit(monkeypatch)
    _post(
        headers={"Digital-Signature": "signature"},
        body='{"event": {"id": "1"}}',
    )
    assert receivedCalls == [("project", '{"event": {"id": "1"}}', "signature")]


def testWebhookRejectsInvalidSignatureWithoutTransferring(monkeypatch):
    def rejectingParseEvent(project, content, signature):
        raise InvalidEventSignatureError("invalid")

    monkeypatch.setattr(eventMiddleware, "parseEvent", rejectingParseEvent)
    transferredEvents = _stubTransferCredit(monkeypatch)
    response = _post(headers={"Digital-Signature": "forged"})
    assert response.status_code == 400
    assert response.get_json() == {"error": "Invalid signature"}
    assert transferredEvents == []


def testWebhookReturnsServerErrorWhenTransferFailsSoStarkRetries(monkeypatch):
    def failingTransferCredit(project, event):
        raise StarkError("transfer failed")

    _stubParseEvent(monkeypatch, event=_buildEvent(logType="credited"))
    monkeypatch.setattr(webhookHandler, "transferCredit", failingTransferCredit)
    response = _post(headers={"Digital-Signature": "signature"})
    assert response.status_code == 500


def testWebhookSendsMissingSignatureToVerificationAsNone(monkeypatch):
    receivedCalls = _stubParseEvent(monkeypatch, event=_buildEvent(logType="credited"))
    _stubTransferCredit(monkeypatch)
    _post(headers={})
    assert receivedCalls[0][2] is None


def _stubParseEvent(monkeypatch, event):
    receivedCalls = []

    def fakeParseEvent(project, content, signature):
        receivedCalls.append((project, content, signature))
        return event

    monkeypatch.setattr(eventMiddleware, "parseEvent", fakeParseEvent)
    return receivedCalls


def _stubTransferCredit(monkeypatch):
    transferredEvents = []

    def fakeTransferCredit(project, event):
        transferredEvents.append((project, event))

    monkeypatch.setattr(webhookHandler, "transferCredit", fakeTransferCredit)
    return transferredEvents


def _post(headers, body="{}"):
    return createApp(project="project").test_client().post(
        "/webhook",
        data=body,
        headers=headers,
        content_type="application/json",
    )


def _buildEvent(logType):
    return SimpleNamespace(
        subscription="invoice",
        log=SimpleNamespace(
            type=logType,
            invoice=SimpleNamespace(tags=["starkbank-webhook-challenge"]),
        ),
    )
