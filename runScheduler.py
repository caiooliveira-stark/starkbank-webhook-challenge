from logging import INFO, basicConfig
from argparse import ArgumentParser, ArgumentTypeError
from datetime import datetime, timezone
from handlers.scheduleHandler import runSchedule
from gateways.starkGateway import loadProject


def main():
    basicConfig(level=INFO)
    parser = ArgumentParser(description="Issues invoices every 3 hours during 24 hours")
    parser.add_argument(
        "--start",
        type=_parseTimestamp,
        help="ISO-8601 timestamp with timezone of the first slot, defaults to now. "
        "Pass the logged value again to resume after a restart without repeating slots",
    )
    arguments = parser.parse_args()
    now = datetime.now(timezone.utc)
    runSchedule(
        project=loadProject(),
        startedAt=arguments.start or now,
        resumedAt=now,
    )


def _parseTimestamp(text):
    try:
        timestamp = datetime.fromisoformat(text)
    except ValueError as valueError:
        raise ArgumentTypeError(f"not an ISO-8601 timestamp: {text}") from valueError
    if timestamp.tzinfo is None:
        raise ArgumentTypeError(f"timestamp needs a timezone, for example 2026-12-18T09:00:00+00:00: {text}")
    return timestamp


if __name__ == "__main__":
    main()
