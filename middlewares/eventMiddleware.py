from functools import wraps
from flask import current_app, request
from gateways.starkGateway import InvalidEventSignatureError, parseEvent

signatureHeader = "Digital-Signature"


def requireSignedEvent(view):
    @wraps(view)
    def wrapper():
        try:
            # The signature covers the raw body, so it must be verified before any JSON parsing
            event = parseEvent(
                project=current_app.config["project"],
                content=request.get_data(as_text=True),
                signature=request.headers.get(signatureHeader),
            )
        except InvalidEventSignatureError:
            current_app.logger.warning("Rejected webhook with invalid signature")
            return {"error": "Invalid signature"}, 400
        return view(event=event)
    return wrapper
