from flask import Blueprint, current_app
from handlers.webhookHandler import handleEvent
from middlewares.eventMiddleware import requireSignedEvent

webhookRoute = Blueprint("webhook", __name__)


@webhookRoute.post("/webhook")
@requireSignedEvent
def receiveWebhook(event):
    isHandled = handleEvent(
        project=current_app.config["project"],
        event=event,
    )
    return {"handled": isHandled}, 200
