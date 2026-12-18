from random import randint
from utils.people import generatePerson
from gateways.starkGateway import createInvoices

# Marks the invoices this app issued, so the webhook ignores credits from anything else in the workspace
challengeTag = "starkbank-webhook-challenge"
minInvoiceCount = 8
maxInvoiceCount = 12
# Amounts are in cents: from R$ 10,00 to R$ 1.000,00
minAmount = 1000
maxAmount = 100000


def issueInvoices(project):
    invoiceCount = randint(minInvoiceCount, maxInvoiceCount)
    invoiceDrafts = [_buildInvoiceDraft() for _ in range(invoiceCount)]
    return createInvoices(
        project=project,
        invoiceDrafts=invoiceDrafts,
    )


def _buildInvoiceDraft():
    person = generatePerson()
    return {
        "amount": randint(minAmount, maxAmount),
        "name": person["name"],
        "taxId": person["taxId"],
        "tags": [challengeTag],
    }
