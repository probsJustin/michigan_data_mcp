from __future__ import annotations

import httpx
import pytest
import respx

from michigan_data_mcp.socrata import (
    CATALOG_URL,
    DOMAIN,
    METADATA_BASE,
    RESOURCE_BASE,
    SocrataClient,
    _validate_dataset_id,
)


@respx.mock
async def test_search_datasets_formats_entries() -> None:
    respx.get(CATALOG_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "results": [
                    {
                        "resource": {
                            "id": "abcd-1234",
                            "name": "Crash Data",
                            "description": "Reported crashes",
                            "type": "dataset",
                            "updatedAt": "2025-01-02T00:00:00Z",
                        },
                        "classification": {"domain_category": "Transportation", "domain_tags": ["crash"]},
                        "permalink": f"https://{DOMAIN}/d/abcd-1234",
                    }
                ]
            },
        )
    )
    async with SocrataClient() as client:
        out = await client.search_datasets(query="crash", limit=5)
    assert out == [
        {
            "dataset_id": "abcd-1234",
            "name": "Crash Data",
            "description": "Reported crashes",
            "type": "dataset",
            "updated_at": "2025-01-02T00:00:00Z",
            "category": "Transportation",
            "tags": ["crash"],
            "permalink": f"https://{DOMAIN}/d/abcd-1234",
        }
    ]


@respx.mock
async def test_get_dataset_info_returns_columns() -> None:
    respx.get(f"{METADATA_BASE}/abcd-1234.json").mock(
        return_value=httpx.Response(
            200,
            json={
                "id": "abcd-1234",
                "name": "Crash Data",
                "description": "Reported crashes",
                "category": "Transportation",
                "columns": [
                    {"fieldName": "county", "name": "County", "dataTypeName": "text", "description": "County name"},
                    {"fieldName": "year", "name": "Year", "dataTypeName": "number", "description": None},
                ],
            },
        )
    )
    async with SocrataClient() as client:
        info = await client.get_dataset_info("abcd-1234")
    assert info["id"] == "abcd-1234"
    assert [c["field_name"] for c in info["columns"]] == ["county", "year"]
    assert info["permalink"] == f"https://{DOMAIN}/d/abcd-1234"


@respx.mock
async def test_query_dataset_passes_soql_params() -> None:
    route = respx.get(f"{RESOURCE_BASE}/abcd-1234.json").mock(
        return_value=httpx.Response(200, json=[{"county": "Wayne", "n": 42}])
    )
    async with SocrataClient() as client:
        rows = await client.query_dataset(
            "abcd-1234",
            select="county, count(*) AS n",
            where="year >= 2020",
            group="county",
            order="n DESC",
            limit=10,
        )
    assert rows == [{"county": "Wayne", "n": 42}]
    request = route.calls.last.request
    assert request.url.params["$select"] == "county, count(*) AS n"
    assert request.url.params["$where"] == "year >= 2020"
    assert request.url.params["$group"] == "county"
    assert request.url.params["$order"] == "n DESC"
    assert request.url.params["$limit"] == "10"


def test_validate_dataset_id_rejects_garbage() -> None:
    with pytest.raises(ValueError):
        _validate_dataset_id("not-a-valid-id")
    with pytest.raises(ValueError):
        _validate_dataset_id("abcd_1234")
    _validate_dataset_id("abcd-1234")


async def test_query_dataset_rejects_huge_limit() -> None:
    async with SocrataClient() as client:
        with pytest.raises(ValueError):
            await client.query_dataset("abcd-1234", limit=60_000)
