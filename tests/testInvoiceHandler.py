from handlers import invoiceHandler
from handlers.invoiceHandler import issueInvoices


def testIssueInvoicesSendsBetweenEightAndTwelveDrafts(monkeypatch):
    sentDrafts = _captureCreatedInvoices(monkeypatch)
    for _ in range(300):
        issueInvoices(project="project")
    assert {len(drafts) for drafts in sentDrafts} == {8, 9, 10, 11, 12}


def testIssueInvoicesBuildsDraftsWithAmountWithinRange(monkeypatch):
    sentDrafts = _captureCreatedInvoices(monkeypatch)
    issueInvoices(project="project")
    for invoiceDraft in sentDrafts[0]:
        assert 1000 <= invoiceDraft["amount"] <= 100000
        assert invoiceDraft["name"]
        assert invoiceDraft["taxId"]
        assert invoiceDraft["tags"] == ["starkbank-webhook-challenge"]


def testIssueInvoicesPassesProjectAndReturnsGatewayResult(monkeypatch):
    receivedProjects = []

    def fakeCreateInvoices(project, invoiceDrafts):
        receivedProjects.append(project)
        return "created"

    monkeypatch.setattr(invoiceHandler, "createInvoices", fakeCreateInvoices)
    assert issueInvoices(project="project") == "created"
    assert receivedProjects == ["project"]


def _captureCreatedInvoices(monkeypatch):
    sentDrafts = []

    def fakeCreateInvoices(project, invoiceDrafts):
        sentDrafts.append(invoiceDrafts)
        return invoiceDrafts

    monkeypatch.setattr(invoiceHandler, "createInvoices", fakeCreateInvoices)
    return sentDrafts
