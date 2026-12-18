from handlers.invoiceHandler import challengeTag
from handlers.transferHandler import transferCredit
from gateways.starkGateway import createWebhook, queryWebhookUrls

invoiceSubscription = "invoice"
creditedLogType = "credited"


def ensureWebhook(project, url):
    if url in queryWebhookUrls(project):
        return None
    return createWebhook(
        project=project,
        url=url,
        subscriptions=[invoiceSubscription],
    )


def handleEvent(project, event):
    if not isChallengeInvoiceCredit(event):
        return False
    transferCredit(
        project=project,
        event=event,
    )
    return True


def isChallengeInvoiceCredit(event):
    return (
        event.subscription == invoiceSubscription
        and event.log.type == creditedLogType
        and challengeTag in (event.log.invoice.tags or [])
    )
