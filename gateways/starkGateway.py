from time import sleep
from utils.config import loadSettings
from starkbank import Invoice, Project, Transfer
from starkbank.error import InvalidSignatureError, UnknownError
from starkbank.event import parse as parseStarkEvent
from starkbank.webhook import create as createStarkWebhook
from starkbank.webhook import query as queryStarkWebhooks
from starkbank.invoice import create as createStarkInvoices
from starkbank.transfer import get as getStarkTransfer
from starkbank.transfer import create as createStarkTransfers
from starkbank.transfer import query as queryStarkTransfers

sandboxEnvironment = "sandbox"
connectTimeoutMarker = "ConnectTimeout"
maxInvoiceAttempts = 3
invoiceRetrySeconds = 3


class InvalidEventSignatureError(Exception):
    pass


def buildProject(projectId, privateKey):
    return Project(
        environment=sandboxEnvironment,
        id=projectId,
        private_key=privateKey,
    )


def loadProject():
    settings = loadSettings()
    return buildProject(
        projectId=settings.projectId,
        privateKey=settings.privateKey,
    )


def createInvoices(project, invoiceDrafts):
    invoices = [
        Invoice(
            amount=invoiceDraft["amount"],
            name=invoiceDraft["name"],
            tax_id=invoiceDraft["taxId"],
            tags=invoiceDraft["tags"],
        )
        for invoiceDraft in invoiceDrafts
    ]
    for attempt in range(maxInvoiceAttempts):
        try:
            return createStarkInvoices(
                invoices=invoices,
                user=project,
            )
        except UnknownError as unknownError:
            # Only a connection that never opened is safe to repeat: any other failure may have created the invoices
            isLastAttempt = attempt == maxInvoiceAttempts - 1
            if isLastAttempt or connectTimeoutMarker not in str(unknownError):
                raise
            sleep(invoiceRetrySeconds)


def parseEvent(project, content, signature):
    try:
        return parseStarkEvent(
            content=content,
            signature=signature,
            user=project,
        )
    except InvalidSignatureError as invalidSignatureError:
        raise InvalidEventSignatureError("Event signature does not match the Stark Bank public key") from (
            invalidSignatureError
        )


def queryWebhookUrls(project):
    return [webhook.url for webhook in queryStarkWebhooks(user=project)]


def createWebhook(project, url, subscriptions):
    return createStarkWebhook(
        url=url,
        subscriptions=subscriptions,
        user=project,
    )


def queryTransferStatuses(project, tag):
    return [transfer.status for transfer in queryStarkTransfers(tags=[tag], user=project)]


def getTransferStatus(project, transferId):
    return getStarkTransfer(id=transferId, user=project).status


def createTransfer(project, transferDraft):
    transfer = Transfer(
        amount=transferDraft["amount"],
        name=transferDraft["name"],
        tax_id=transferDraft["taxId"],
        bank_code=transferDraft["bankCode"],
        branch_code=transferDraft["branchCode"],
        account_number=transferDraft["accountNumber"],
        account_type=transferDraft["accountType"],
        external_id=transferDraft["externalId"],
        tags=transferDraft["tags"],
    )
    return createStarkTransfers(
        transfers=[transfer],
        user=project,
    )[0]
