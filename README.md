# Stark Bank webhook challenge

Sandbox integration that issues Invoices on a schedule and forwards every credited Invoice, minus fees, to a fixed account.

1. Every 3 hours, for 24 hours, it issues 8 to 12 Invoices to random people (8 rounds, the first one at the start).
2. When an Invoice is paid and credited, Stark Bank calls the webhook. The app verifies the signature and creates a Transfer of `amount - fee` to Stark Bank S.A.

## Layout

```
app.py                  Flask app factory (receives the Stark Bank Project)
wsgi.py                 web entrypoint
runScheduler.py         invoice scheduler entrypoint
registerWebhook.py      one-off webhook registration
routes/                 POST /webhook
middlewares/            signature verification
handlers/               invoice issuing, webhook handling, transfer, schedule
gateways/               the only module that talks to the Stark Bank SDK
utils/                  config, schedule slots, random people (valid CPFs)
tests/
```

## Setup

Requires Python 3 and a Sandbox Project (Integrations > Projects) with its key pair.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env
```

Fill `.env`:

| Variable | Value |
| --- | --- |
| `STARKBANK_PROJECT_ID` | Project id |
| `STARKBANK_PRIVATE_KEY_PATH` | Path to the Project private key PEM file (`~` is expanded), kept outside this repository |

The environment is fixed to `sandbox` in code, so a misconfiguration cannot touch real money. Never commit `.env` or the key file; `.env` and `*.pem` are git-ignored.

## Tests

```bash
.venv/bin/python -m pytest
```

No test calls the Stark Bank API. Signature verification is tested with a locally generated key pair.

## Running

Load the environment first:

```bash
set -a; source .env; set +a
```

**1. Webhook server**

```bash
.venv/bin/flask --app wsgi run --port 8000
```

**Public URL (a tunnel is required).** Stark Bank delivers webhooks from its servers, so `localhost` is not reachable and the webhook cannot work without a public HTTPS URL pointing at port 8000. There is no deployment in this project, so run a tunnel next to the server, in a separate terminal, for as long as the scheduler runs:

```bash
ngrok http 8000                                   # needs a free ngrok account and authtoken
cloudflared tunnel --url http://localhost:8000    # no account needed
```

Use the `https://` address it prints, followed by `/webhook`, in the registration step below. Both tools are installed separately and are not part of `requirements.txt`.

The tunnel needs outbound access to its provider. `cloudflared` connects to Cloudflare on port 7844 (UDP, then TCP), and on the network where this project was developed that port was blocked, so the tunnel never came up. `ngrok` connects over port 443 and is the alternative for restricted networks, as is running the tunnel from another network.

Free tunnel addresses change every time the tunnel restarts. After a restart, register the new URL again. While the tunnel is down Stark Bank cannot deliver; it retries failed deliveries for a limited time, so credits can be processed late or, after a long outage, missed.

**2. Register the webhook** (idempotent: a URL already registered is left alone)

```bash
.venv/bin/python registerWebhook.py https://<public-host>/webhook
```

The webhook is subscribed to `invoice` only.

The Sandbox allows at most 5 webhooks per subscription, checked only when one is created. If the workspace already has 5 with `invoice`, the registration is refused, and one of them has to be removed first. Remove the webhook of this app when the run ends, so it does not keep calling a tunnel that is down.

**3. Scheduler**

```bash
.venv/bin/python runScheduler.py
```

Keep the machine awake for the whole run, for example with `caffeinate -i .venv/bin/python runScheduler.py`, because a sleeping laptop pauses the process and shifts the slots.

It logs the window start, for example `Schedule started at 2026-12-18T09:00:00+00:00 with 8 pending slots`. The process must stay alive for 24 hours. If it dies, restart it with the logged value so slots already past are not issued again:

```bash
.venv/bin/python runScheduler.py --start 2026-12-18T09:00:00+00:00
```

## Design notes

- **Only its own invoices.** Every Invoice is issued with the tag `starkbank-webhook-challenge`, and the webhook transfers a credit only if the Invoice carries it. The Sandbox workspace may hold other webhooks and Invoices, and their credits must never move money here.
- **Signature first.** The middleware verifies the `Digital-Signature` header over the raw body before anything is parsed. Invalid or missing signatures get a 400 and never reach the handlers.
- **Net amount.** The Transfer amount is `invoice.amount - invoice.fee` from the `credited` log, so interest or fines paid on the Invoice are included. A net amount of zero or less is skipped.
- **Idempotent Transfer.** Webhooks can be delivered more than once. Each credit is tagged `invoice-<invoice id>`, and the Transfer for it is looked up by that tag first, so a redelivery is a no-op. The first attempt uses `challenge-<invoice id>` as `externalId`.
- **ExternalId.** In the Sandbox, every first Transfer with `externalId` exactly `invoice-<id>` of a credited Invoice was rejected as "Duplicated transfer" (24 of 24). The same Transfer passed with `invoice-<id>-retry1` and with `challenge-<id>`, and `invoice-<id>` also passed for an Invoice that was never paid, for a Transfer id and for an invented id. The prefix `challenge-` avoids the rejected form, and the tag keeps the `invoice-<id>` form.
- **Failed Transfers are retried.** Stark Bank validates a Transfer after `create` returns and may mark it `failed` about a second later, so the handler polls the Transfer until it leaves `created` (at most 10 s) and, if it failed, creates another one with `externalId` `challenge-<id>-retry<n>` and the same tag, up to 3 attempts. Only `failed` Transfers are retried; any other status counts as done. After the last failure it raises and the route answers 500.
- **Lock per invoice.** Transfer creation (status check plus create) runs under a lock chosen by the invoice key from a fixed set of 16, so credits of different invoices do not wait for each other. Without it, two simultaneous deliveries of the same credit could both pass the check, and the rejected copy would then be retried into a second payment.
- **Retries.** If creating the Transfer fails, the route answers 500 and Stark Bank redelivers the event. Events that are not Invoice credits are acknowledged with 200 and ignored.
- **Scheduler without state.** Slots are computed from the start time, nothing is persisted. Invoice creation is repeated, up to 3 attempts, only when the connection itself timed out, because then the request never reached Stark Bank. Any other API failure is logged and the slot is skipped, because repeating it could duplicate Invoices.
- **Gateway boundary.** Only `gateways/starkGateway.py` builds SDK objects and makes API calls; handlers work with plain data (the scheduler only imports the SDK error type to catch API failures).

## Validation status

Verified by the unit tests, which never call the API:

- Invoice issuing, signature verification, credit filtering, net amount, Transfer retry on failure and the schedule slots.

Verified against the Sandbox:

- The Project credentials, and webhook registration.
- Issuing rounds of 8 tagged Invoices, which the Sandbox accepted and, mostly, paid.
- Webhook delivery through a tunnel with a valid signature, and that `fee` and `tags` come back in `log.invoice` of a credited log.
- Transfers of the net amount to the destination account, and the retry: in a round of 12 Invoices, 11 were paid, every first Transfer (`externalId` `invoice-<id>`) was rejected with "Duplicated transfer", and the retry (`invoice-<id>-retry1`) reached `success`. Credits whose handling hit a network timeout got a 500, and Stark Bank redelivered the event minutes later; the status check made the redelivery safe.
- The `externalId` forms, with R$ 0,01 Transfers outside the server: `invoice-<id>` of an unpaid Invoice, `<id>` alone, `invoice-<id of a Transfer>` and `challenge-<id>` of a paid Invoice all reached `success`.

Not verified:

- That `challenge-<id>` is accepted as the first attempt of a credit received through the webhook. Only the rejected form was observed there, and the cause of the rejection is not confirmed: it may be the exact `invoice-<id>` form of a credited Invoice or the Transfer being created right after the credit. The retry covers both.
- The full 24 hour run of `runScheduler.py`.

## Known limits

- The transfer lock holds only inside one process. Several instances need a shared lock or a queue.
- Transfers are retried only while the credit is being handled. A Transfer that fails after the 10 s wait is retried only if Stark Bank redelivers the event, which after a 500 took several minutes in the Sandbox.
- The Transfer, the wait and the retries run inside the webhook request, which can take tens of seconds when Stark Bank rejects. A production setup would queue it and reprocess failures.
- The scheduler is a long-running process, not a managed job.
