# london-mcp

London MCP server, exposed over remote HTTP. It is public: no login or
token is required to connect.

## Running locally

```bash
uv sync
uv run london-mcp
```

The server listens on `LONDON_MCP_HOST:LONDON_MCP_PORT` (default
`0.0.0.0:8000`, see `.env.example`) using the streamable-HTTP MCP transport
at `/mcp`.

## Tools

- `ping` — health check, returns `pong`.
- `tfl_status` — live status of every Tube, DLR, Overground and Elizabeth
  line line from the TfL API, disruptions first.
- `things_to_do_in_london_this_weekend` and `things_to_do_in_london_this_week`
  scrape londonist.com/things-to-do, follow the current "Things To Do In
  London This Weekend" / "This Week" article link, and return its events
  grouped by section.

Add more with `@mcp.tool()`-decorated functions in `src/london_mcp/server.py`.

## Connecting a client

Use the full MCP endpoint URL, including the path:
`https://london-mcp.nomaitech.com/mcp`. The bare domain returns 404.
