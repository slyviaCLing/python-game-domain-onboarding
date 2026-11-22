"""A small game-backend workflow for domain setup and moderation notifications."""

from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any, Mapping
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Mapping[str, Any], status: int) -> None:
        super().__init__(f"Infrai request rejected ({status}): {code}")
        self.code = code
        self.detail = detail
        self.status = status


class InfraiClient:
    base_url = "https://api.infrai.cc/v1"

    def __init__(self, key: str, opener: Any = urlopen) -> None:
        self.key = key
        self.opener = opener

    def request(self, method: str, path: str, payload: Mapping[str, Any] | None = None,
                query: str = "", idempotency_key: str | None = None) -> Mapping[str, Any]:
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {"Authorization": f"Bearer {self.key}", "Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        request = Request(f"{self.base_url}{path}{query}", data=body, headers=headers, method=method)
        for attempt in range(3):
            try:
                response = self.opener(request)
                raw = response.read().decode("utf-8")
                status = getattr(response, "status", 200)
                break
            except HTTPError as error:
                raw = error.read().decode("utf-8")
                status = error.code
                if status != 429 or attempt == 2:
                    break
                retry_after = error.headers.get("Retry-After")
                time.sleep(float(retry_after) if retry_after else 2**attempt)
            except URLError:
                raise
        envelope = json.loads(raw)
        if not envelope.get("ok"):
            error = envelope.get("error") or {}
            raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, status)
        return envelope

    def upsert_dns_record(self, zone_id: str, record_type: str, name: str, content: str) -> Mapping[str, Any]:
        return self.request("PUT", "/dns/record/upsert", {
            "zone_id": zone_id, "record_type": record_type, "name": name,
            "content": content, "ttl": 300,
        }, idempotency_key=str(uuid.uuid4()))

    def verify_domain(self, domain: str) -> Mapping[str, Any]:
        return self.request("POST", "/email/domain/verify", {"domain": domain})

    def send_email(self, to: str, subject: str, html: str) -> Mapping[str, Any]:
        return self.request("POST", "/email/send", {"to": to, "subject": subject, "html": html})


@dataclass(frozen=True)
class PlayerAsset:
    player_id: str
    asset_id: str
    title: str
    body: str


@dataclass(frozen=True)
class LiveEvent:
    event_id: str
    title: str
    starts_at: str


@dataclass(frozen=True)
class ModerationQueue:
    asset: PlayerAsset
    reason: str
    priority: int


def moderation_decision(asset: PlayerAsset) -> ModerationQueue | None:
    """Queue assets with a concrete storefront-safe rule: a title is required."""
    if not asset.title.strip():
        return ModerationQueue(asset, "missing title", 1)
    return None


def onboard_sending_domain(client: InfraiClient, zone_id: str, domain: str,
                           spf: str, dkim_name: str, dkim_value: str,
                           dmarc: str) -> Mapping[str, Any]:
    client.upsert_dns_record(zone_id, "TXT", domain, spf)
    client.upsert_dns_record(zone_id, "CNAME", dkim_name, dkim_value)
    client.upsert_dns_record(zone_id, "TXT", f"_dmarc.{domain}", dmarc)
    verification = client.verify_domain(domain)
    status = verification.get("data", {}).get("verification", {}).get("status")
    return {"domain": domain, "verification_status": status}


def client_from_environment() -> InfraiClient:
    key = os.environ.get("INFRAI_API_KEY")
    if not key:
        raise RuntimeError("INFRAI_API_KEY is required")
    return InfraiClient(key)
