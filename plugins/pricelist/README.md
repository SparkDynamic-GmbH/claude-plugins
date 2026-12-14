# pricelist

Skills for Claude Code that drive the price-list MCP tools of SparkDynamic's help desk.

| Skill | Use it when |
|---|---|
| `merge-sync-conflict` | The SharePoint workbook and the app both changed and the sync reports a conflict |
| `load-vendor-price-list` | A vendor sent a new price list (PDF, xlsx, csv) |
| `schedule-price-change` | A vendor's price list or price change arrived in a help-desk conversation: `/pricelist:schedule-price-change <conversation id> [yyyy-MM-dd]`, the command in the conversation's "Price list change" note |
| `review-exchange-rates` | Checking the commercial exchange rates against the ECB and adopting a suggestion |

## Connect the help desk first

The skills only work with the help desk's MCP server, which needs an account there.
In the app, open **Account › Agent tokens › New token**; the page shows the command
to paste, with your token:

```bash
claude mcp add --transport http helpdesk https://<app-host>/mcp \
  --header "Authorization: Bearer hsdb_agent_…"
```

The plugin ships no MCP configuration, because the token is personal.
