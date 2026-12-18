from argparse import ArgumentParser
from handlers.webhookHandler import ensureWebhook
from gateways.starkGateway import loadProject


def main():
    parser = ArgumentParser(description="Registers the invoice webhook in the Stark Bank Sandbox")
    parser.add_argument("url", help="Public URL that receives the webhook callbacks")
    webhook = ensureWebhook(
        project=loadProject(),
        url=parser.parse_args().url,
    )
    if webhook is None:
        print("Webhook already registered for this URL")
        return
    print(f"Webhook registered: {webhook.id}")


if __name__ == "__main__":
    main()
