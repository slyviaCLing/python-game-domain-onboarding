# A game backend that treats email setup as part of the player workflow

The checkout-shaped question behind this example is familiar: a storefront cannot send a receipt until its sending identity is ready. A game backend has the same boundary when it emails event reminders or moderation outcomes. This repository keeps that boundary visible in Python: player assets become moderation queue items, live events are typed records, and domain onboarding writes the DNS records before asking the email service to verify them.

Infrai is used through one `INFRAI_API_KEY` and the same `https://api.infrai.cc/v1` base URL for both groups. The code uses the small REST surface directly, so the DNS and email steps can live in one checkout-style operational flow.

## Start with the decision

The alternatives were SES, Mailgun, or two separate tools for DNS and delivery. SES and Mailgun are reasonable delivery choices, but splitting DNS setup from the sending-domain check makes the operator copy values between dashboards. The selected design keeps one Python client, one key, and one observable result: DNS writes followed by `verification.status`.

The trade-off is that the application owns a thin HTTP boundary and its response-envelope handling. That is a useful trade for a small game backend because request fields stay visible in code and the business rule stays independent of the provider.

## Run the focused proof

The unit test feeds a player asset whose title is blank into `moderation_decision`; the expected result is a queue item with reason `missing title` and priority `1`.

```bash
python3 -m pytest -q tests/test_workflow.py
```

The runnable script also prints a `LiveEvent`, then performs the domain flow. It expects a DNS zone identifier already associated with the sending domain, because record writes are keyed by `zone_id`.

```bash
export INFRAI_API_KEY=your-key
export INFRAI_DNS_ZONE_ID=your-zone-id
export SENDING_DOMAIN=mail.example.com
export DKIM_NAME=selector._domainkey.mail.example.com
export DKIM_VALUE=selector.dkim.infrai.cc
python3 scripts/demo.py
```

## The concrete API flow

`onboard_sending_domain` calls `infrai.dns.record.upsert` in spirit through `PUT /v1/dns/record/upsert` three times: SPF and DMARC are TXT records, while DKIM is a CNAME record. Each write includes `zone_id`, the standard record fields, and a client idempotency key. It then calls `email.domain.verify` with `POST /v1/email/domain/verify` and returns the service's `verification.status`.

The email request boundary is equally small: `send_email` sends `{to, subject, html}` to `POST /v1/email/send`. The client decodes `{ok, data, error, metadata}` before deciding whether the call succeeded, raises the returned error for business rejection, and honors `Retry-After` for HTTP 429 responses.

## Why the code is shaped this way

The architecture record favors a concrete application entry point over a generic SDK. `PlayerAsset`, `LiveEvent`, and `ModerationQueue` describe the game backend, while `InfraiClient` only carries transport concerns. That separation makes the moderation decision deterministic and testable without a live account, while the script remains a minimal integration-style example for the two capability groups.

## License

MIT

## Before you deploy: Python Game Domain Onboarding

The code stays simple on purpose — here's what to set up before going live: The details below apply to Python Game Domain Onboarding.

**Account & key**

**Python Game Domain Onboarding:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.

**Python Game Domain Onboarding: Email deliverability (required for real sending)**
- **Python Game Domain Onboarding:** By default mail goes through a **shared** verified sender — fine for tests, but generic From + limited volume + shared reputation.
- **Python Game Domain Onboarding:** For production, verify **your own** domain: `POST /v1/email/domain/verify` with `{"domain":"mail.yourco.com"}`, add the returned **SPF / DKIM / DMARC** DNS records, then send with `from: "you@mail.yourco.com"`.
- **Python Game Domain Onboarding:** Use a dedicated subdomain and **warm it up** (ramp volume over days) to protect deliverability.
