# michigan-data-mcp

An [MCP](https://modelcontextprotocol.io) server that exposes Michigan state
government open data (from [data.michigan.gov](https://data.michigan.gov)) to
AI agents. It wraps the Socrata Open Data API (SODA) so a model can discover
datasets, inspect their schema, and run SoQL queries without needing to know
the underlying URLs.

## Tools

| Tool | Purpose |
| --- | --- |
| `search_datasets(query, limit, offset)` | Free-text search over the Michigan catalog. Returns `dataset_id`, name, description, tags, permalink. |
| `list_categories()` | Enumerate the categories used to classify datasets (Health, Transportation, etc.). |
| `get_dataset_info(dataset_id)` | Metadata for a dataset, including column `field_name`s and data types — **always call this before querying** so you use correct field names. |
| `query_dataset(dataset_id, select, where, group, order, q, limit, offset)` | Run a SoQL query. Parameters map 1:1 to Socrata `$select`/`$where`/`$group`/`$order`/`$q`. |

A `michigan://portal` resource is also exposed with a pointer to the portal.

## Typical agent workflow

1. `search_datasets("traffic crashes")` → pick a `dataset_id`.
2. `get_dataset_info("<dataset_id>")` → read the columns and note the `field_name`s.
3. `query_dataset("<dataset_id>", select="county, count(*) AS n", group="county", order="n DESC", limit=10)`.

SoQL uses the snake_case `field_name` from step 2, **not** the display name.
Wrap string literals in single quotes (`where="county = 'Wayne'"`).

## Install

```bash
pip install -e .
# or with dev deps
pip install -e '.[dev]'
```

## Run

```bash
michigan-data-mcp
```

The server speaks MCP over stdio. Set `SOCRATA_APP_TOKEN` to raise rate limits
(register a free token at https://data.michigan.gov/profile/edit/developer_settings).

## Claude Desktop / Claude Code config

Add to your MCP client config (e.g. `~/.config/claude/claude_desktop_config.json`
or `~/.claude.json` under `mcpServers`):

```json
{
  "mcpServers": {
    "michigan-data": {
      "command": "michigan-data-mcp",
      "env": {
        "SOCRATA_APP_TOKEN": "your-optional-token"
      }
    }
  }
}
```

## Development

```bash
pip install -e '.[dev]'
pytest
```

## License

MIT
