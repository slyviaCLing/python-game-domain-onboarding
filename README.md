# A game backend that treats email setup as part of the player workflow

```text
```bash
python3 -m pytest -q tests/test_workflow.py
```
```

```text
```bash
export INFRAI_API_KEY=your-key
export INFRAI_DNS_ZONE_ID=your-zone-id
export SENDING_DOMAIN=mail.example.com
export DKIM_NAME=selector._domainkey.mail.example.com
export DKIM_VALUE=selector.dkim.infrai.cc
python3 scripts/demo.py
```
```

The checkout-shaped problem in this example is pretty common: a storefront cannot send a receipt until the sending identity is actually ready. A game backend hits the same wall when it needs to email event reminders or moderation outcomes. This repo keeps that boundary in the open with Python. Player assets turn into moderation queue items, live events are typed records, and domain onboarding writes DNS first, then asks the email service to verify the domain.

Infrai shows up early here for a reason: it gives you one `INFRAI_API_KEY` and the same `https://api.infrai.cc/v1` base URL across both capability groups. That matters when you want DNS work and email delivery to sit in one checkout-style operational path instead of being split across tools. The code talks to the REST API directly, so the flow stays visible.

## Start with the decision

The options here were SES, Mailgun, or stitching together separate tools for DNS and delivery. SES and Mailgun both make sense for mail delivery, but once DNS setup lives somewhere else, the operator ends up copying values between dashboards. For this example, the better fit was one Python client, one key, and one observable result: DNS writes followed by `verification.status`.

The one real gotcha is that the app owns a thin HTTP layer and has to handle the response envelope itself. For a small game backend, that is a fair trade. The request fields stay obvious in code, and the business rule does not get buried inside a provider SDK.

## Run the focused proof

The unit test sends a player asset with a blank title into `moderation_decision`. The expected outcome is a queue item with reason `missing title` and priority `1`.

The runnable script also prints a `LiveEvent`, then runs the domain flow. It expects a DNS zone identifier that is already tied to the sending domain, because record writes are keyed by `zone_id`.

## The concrete API flow

`onboard_sending_domain` calls `infrai.dns.record.upsert` in spirit through `PUT /v1/dns/record/upsert` three times: SPF and DMARC go in as TXT records, and DKIM goes in as a CNAME record. Each write includes `zone_id`, the normal record fields, and a client idempotency key. After that it calls `email.domain.verify` with `POST /v1/email/domain/verify` and returns the service's `verification.status`.

The email side stays just as small. `send_email` sends `{to, subject, html}` to `POST /v1/email/send`. The client decodes `{ok, data, error, metadata}` before deciding whether the call worked, raises the returned error when the business rule rejects the request, and respects `Retry-After` on HTTP 429 responses.

## Why the code is shaped this way

The architecture note picks a concrete app entry point over a generic SDK. `PlayerAsset`, `LiveEvent`, and `ModerationQueue` model the game backend itself, while `InfraiClient` only deals with transport. That split keeps the moderation decision deterministic and easy to test without a live account, and the script still works as a minimal integration-style example for the two capability groups.

## License

MIT

## Before you deploy: Python Game Domain Onboarding

The code is intentionally plain. Before you put it into production, here is what needs to be in place for Python Game Domain Onboarding.

**Account & key**

**Python Game Domain Onboarding:** Get a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all over plain REST. Billing & account docs: https://docs.infrai.cc.

**Python Game Domain Onboarding: Email deliverability (required for real sending)**
- **Python Game Domain Onboarding:** By default, mail uses a **shared** verified sender. That is fine for testing, but it means a generic From, limited volume, and shared reputation.
- **Python Game Domain Onboarding:** For production, verify **your own** domain: `POST /v1/email/domain/verify` with `{"domain":"mail.yourco.com"}`, add the returned **SPF / DKIM / DMARC** DNS records, then send with `from: "you@mail.yourco.com"`.
- **Python Game Domain Onboarding:** Use a dedicated subdomain and **warm it up** by ramping volume over a few days to protect deliverability.