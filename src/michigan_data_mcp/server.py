"""MCP server exposing Michigan open data to AI agents."""
from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from .socrata import DOMAIN, SocrataClient

mcp = FastMCP(
    "michigan-data",
    instructions=(
        "Query Michigan state government open data from data.michigan.gov.\n"
        "Typical workflow:\n"
        "  1. search_datasets(query) to discover relevant datasets and get their dataset_id.\n"
        "  2. get_dataset_info(dataset_id) to inspect columns and their field names.\n"
        "  3. query_dataset(dataset_id, select=..., where=..., order=..., limit=...) using SoQL.\n"
        "SoQL uses the column field_names (snake_case), not display names. Wrap string literals in single quotes."
    ),
)


@mcp.tool()
async def search_datasets(query: str | None = None, limit: int = 10, offset: int = 0) -> list[dict[str, Any]]:
    """Search data.michigan.gov for datasets matching a free-text query.

    Returns a list of {dataset_id, name, description, category, tags, permalink}.
    Use the returned dataset_id with get_dataset_info or query_dataset.
    """
    async with SocrataClient() as client:
        return await client.search_datasets(query=query, limit=limit, offset=offset)


@mcp.tool()
async def list_categories() -> list[dict[str, Any]]:
    """List the categories used to classify Michigan open datasets (e.g. 'Health', 'Transportation')."""
    async with SocrataClient() as client:
        return await client.list_categories()


@mcp.tool()
async def get_dataset_info(dataset_id: str) -> dict[str, Any]:
    """Fetch metadata and column schema for a Michigan dataset.

    dataset_id is the Socrata 4x4 identifier (e.g. 'abcd-1234') returned by search_datasets.
    Returned columns include field_name (use in SoQL), data_type, and description.
    """
    async with SocrataClient() as client:
        return await client.get_dataset_info(dataset_id)


@mcp.tool()
async def query_dataset(
    dataset_id: str,
    select: str | None = None,
    where: str | None = None,
    group: str | None = None,
    order: str | None = None,
    q: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[dict[str, Any]]:
    """Run a SoQL query against a Michigan dataset and return rows as JSON.

    Parameters map to Socrata SoQL clauses:
      select: comma-separated fields/aggregates, e.g. 'county, count(*) AS n'
      where:  filter predicate, e.g. "year >= 2020 AND county = 'Wayne'"
      group:  group-by fields, e.g. 'county'
      order:  sort, e.g. 'n DESC'
      q:      full-text search across the row
      limit:  max rows (<=50000)
      offset: pagination offset

    Use get_dataset_info first to learn the exact field_name values.
    """
    async with SocrataClient() as client:
        return await client.query_dataset(
            dataset_id,
            select=select,
            where=where,
            group=group,
            order=order,
            q=q,
            limit=limit,
            offset=offset,
        )


@mcp.resource("michigan://portal")
def portal_info() -> str:
    """Human-readable pointer to the underlying data portal."""
    return (
        f"Michigan Open Data Portal: https://{DOMAIN}\n"
        "API: Socrata SODA 2.1 (https://dev.socrata.com/docs/queries/)\n"
        "Set SOCRATA_APP_TOKEN env var to raise rate limits."
    )


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
