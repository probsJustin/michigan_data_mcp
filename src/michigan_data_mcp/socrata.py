"""Thin async client over the Socrata Open Data API at data.michigan.gov."""
from __future__ import annotations

import os
from typing import Any

import httpx

DOMAIN = "data.michigan.gov"
CATALOG_URL = "https://api.us.socrata.com/api/catalog/v1"
RESOURCE_BASE = f"https://{DOMAIN}/resource"
METADATA_BASE = f"https://{DOMAIN}/api/views"

DEFAULT_TIMEOUT = httpx.Timeout(20.0, connect=10.0)


def _headers() -> dict[str, str]:
    headers = {"Accept": "application/json", "User-Agent": "michigan-data-mcp/0.1"}
    token = os.getenv("SOCRATA_APP_TOKEN")
    if token:
        headers["X-App-Token"] = token
    return headers


class SocrataClient:
    """Minimal async Socrata client scoped to data.michigan.gov."""

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(timeout=DEFAULT_TIMEOUT, headers=_headers())

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def __aenter__(self) -> "SocrataClient":
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

    async def search_datasets(
        self,
        query: str | None = None,
        *,
        categories: list[str] | None = None,
        limit: int = 10,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"domains": DOMAIN, "search_context": DOMAIN, "limit": limit, "offset": offset}
        if query:
            params["q"] = query
        if categories:
            params["categories"] = ",".join(categories)
        r = await self._client.get(CATALOG_URL, params=params)
        r.raise_for_status()
        payload = r.json()
        return [_format_catalog_entry(e) for e in payload.get("results", [])]

    async def list_categories(self) -> list[dict[str, Any]]:
        params = {"domains": DOMAIN, "search_context": DOMAIN}
        r = await self._client.get(f"{CATALOG_URL}/categories", params=params)
        r.raise_for_status()
        return r.json().get("results", [])

    async def get_dataset_info(self, dataset_id: str) -> dict[str, Any]:
        _validate_dataset_id(dataset_id)
        r = await self._client.get(f"{METADATA_BASE}/{dataset_id}.json")
        r.raise_for_status()
        meta = r.json()
        columns = [
            {
                "field_name": c.get("fieldName"),
                "name": c.get("name"),
                "data_type": c.get("dataTypeName"),
                "description": c.get("description"),
            }
            for c in meta.get("columns", [])
        ]
        return {
            "id": meta.get("id"),
            "name": meta.get("name"),
            "description": meta.get("description"),
            "category": meta.get("category"),
            "attribution": meta.get("attribution"),
            "row_count": meta.get("rowsUpdatedAt") and meta.get("viewCount"),
            "updated_at": meta.get("rowsUpdatedAt"),
            "columns": columns,
            "permalink": f"https://{DOMAIN}/d/{meta.get('id')}",
        }

    async def query_dataset(
        self,
        dataset_id: str,
        *,
        select: str | None = None,
        where: str | None = None,
        group: str | None = None,
        order: str | None = None,
        limit: int = 100,
        offset: int = 0,
        q: str | None = None,
    ) -> list[dict[str, Any]]:
        _validate_dataset_id(dataset_id)
        if limit > 50_000:
            raise ValueError("limit cannot exceed 50000 (Socrata hard cap)")
        params: dict[str, Any] = {"$limit": limit, "$offset": offset}
        if select:
            params["$select"] = select
        if where:
            params["$where"] = where
        if group:
            params["$group"] = group
        if order:
            params["$order"] = order
        if q:
            params["$q"] = q
        r = await self._client.get(f"{RESOURCE_BASE}/{dataset_id}.json", params=params)
        r.raise_for_status()
        return r.json()


def _format_catalog_entry(entry: dict[str, Any]) -> dict[str, Any]:
    resource = entry.get("resource", {}) or {}
    classification = entry.get("classification", {}) or {}
    return {
        "dataset_id": resource.get("id"),
        "name": resource.get("name"),
        "description": resource.get("description"),
        "type": resource.get("type"),
        "updated_at": resource.get("updatedAt"),
        "category": classification.get("domain_category"),
        "tags": classification.get("domain_tags", []),
        "permalink": entry.get("permalink"),
    }


def _validate_dataset_id(dataset_id: str) -> None:
    """Socrata 4x4 IDs look like 'abcd-1234'. Reject anything else early."""
    if not isinstance(dataset_id, str) or len(dataset_id) != 9 or dataset_id[4] != "-":
        raise ValueError(f"invalid Socrata dataset id: {dataset_id!r} (expected format 'xxxx-xxxx')")
    left, right = dataset_id.split("-", 1)
    if not (left.isalnum() and right.isalnum()):
        raise ValueError(f"invalid Socrata dataset id: {dataset_id!r}")
