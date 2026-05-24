# Zentria Flow MCP Server

> Real-time landed cost, HS code classification, tariff rates, and supply chain intelligence — directly inside Claude, Cursor, and any MCP-compatible AI client.

[![MCP](https://img.shields.io/badge/MCP-compatible-blue)](https://modelcontextprotocol.io)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://python.org)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

---

## What this does

Ask Claude questions about import costs and get real answers — powered by live Zentria Flow data:

**Without Zentria Flow MCP:**
> "What's the landed cost of importing 500 wireless headphones from China to Germany?"
> → Claude gives a generic estimate based on training data

**With Zentria Flow MCP:**
> Same question → Claude calls `calculate_landed_cost` and returns:
```
Unit value:        $24.00
HS Code:           8518.30 (headphones)
EU duty rate:      3.7%
IEEPA surcharge:   145% (China origin)
VAT (Germany):     19%
Freight per unit:  $1.20
Landed cost/unit:  $71.84
Total (500 units): $35,920
```

---

## Quick start (Claude Desktop)

**1. Install the server**
```bash
pip install mcp httpx
```

**2. Get a Zentria Flow API key**

Sign up free at [zentriaflow.com](https://zentriaflow.com) → Dashboard → API Keys → Generate key (`zf_live_xxx`)

**3. Add to Claude Desktop config**

Open `~/Library/Application Support/Claude/claude_desktop_config.json` (Mac) or `%APPDATA%\Claude\claude_desktop_config.json` (Windows):

```json
{
  "mcpServers": {
    "zentria-flow": {
      "command": "python",
      "args": ["/path/to/mcp_server.py"],
      "env": {
        "MCP_API_BASE_URL": "https://api.zentriaflow.com/api"
      }
    }
  }
}
```

**4. Restart Claude Desktop**

You'll see "zentria-flow" appear in the tools panel. Start asking.

---

## Available tools

| Tool | What it does |
|------|-------------|
| `calculate_landed_cost` | Full landed cost breakdown: duty + VAT + freight + insurance |
| `lookup_hs_code` | AI classification of any product → 6-digit HS code + duty rate |
| `analyze_product` | Demand forecast, reorder point, safety stock recommendation |
| `supply_chain_status` | Health overview: platforms, orders, inventory alerts |
| `list_orders` | Orders from Shopify, WooCommerce, or İkas |
| `get_order` | Single order details by ID |
| `list_products` | Products across all connected stores |
| `inventory_alerts` | Products below low-stock threshold |
| `register_webhook` | Subscribe to order/inventory/billing events |
| `list_webhooks` | View registered webhooks |
| `get_me` | Account info, plan, API scopes |

---

## Example prompts

Once connected, these work natively in Claude:

```
"What's the landed cost of 200 units of ceramic mugs from China to the US?"

"Look up the HS code for a Bluetooth speaker — origin China, destination Germany"

"What's my current supply chain health status?"

"Show me my last 10 WooCommerce orders"

"Which of my products are below 10 units in stock?"

"Analyze reorder timing for wireless earbuds — I sell 300/month"

"Register a webhook to notify me when inventory goes below safety stock"

"What's the duty rate on furniture imported from Vietnam to Canada?"
```

---

## Tariff coverage

| What | Detail |
|------|--------|
| Countries | 190+ origin + destination combinations |
| HS classification | 6-digit international + 8–10 digit country-specific |
| US tariff stacking | MFN base + Section 301 + IEEPA (145% China surcharge) |
| EU | TARIC + CCT + CBAM (2026) |
| Anti-dumping | Checked automatically per product + country pair |
| FTAs | USMCA, EU-Korea, CPTPP, GSP, Alianza del Pacífico, and more |
| VAT/GST | Included in landed cost for all major markets |

---

## Using with other MCP clients

**Cursor**

Add to `.cursor/mcp.json` in your project root:
```json
{
  "mcpServers": {
    "zentria-flow": {
      "command": "python",
      "args": ["path/to/mcp_server.py"]
    }
  }
}
```

**Continue.dev**

```json
{
  "experimental": {
    "modelContextProtocolServers": [
      {
        "transport": {
          "type": "stdio",
          "command": "python",
          "args": ["path/to/mcp_server.py"]
        }
      }
    ]
  }
}
```

---

## Building an app with the API

If you're building a SaaS and want to embed tariff calculations:

```python
import httpx

headers = {"X-API-Key": "zf_live_your_key"}

# Calculate landed cost
response = httpx.post(
    "https://api.zentriaflow.com/api/v1/landed-cost/calculate",
    headers=headers,
    json={
        "product_description": "Bluetooth wireless headphones",
        "origin_country": "CN",
        "destination_country": "DE",
        "unit_value_usd": 24.00,
        "quantity": 500,
        "freight_cost_usd": 600,
    }
)
print(response.json())
```

```javascript
// Node.js
const response = await fetch('https://api.zentriaflow.com/api/v1/hs-code/lookup', {
  method: 'POST',
  headers: {
    'X-API-Key': 'zf_live_your_key',
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({
    product_description: 'Ceramic coffee mug with handle',
    destination_country: 'US'
  })
});
const data = await response.json();
console.log(data.hs_code, data.duty_rate);
```

**API plans:** Growth ($49/mo · 10k calls) · Scale ($149/mo · 100k calls)
Full docs → [docs.zentriaflow.com](https://docs.zentriaflow.com)

---

## Run locally for development

```bash
git clone https://github.com/zentriaflow/mcp-server
cd mcp-server
pip install -r requirements.txt

# Point at local backend
export MCP_API_BASE_URL=http://localhost:8000/api

python mcp_server.py
```

**requirements.txt**
```
mcp>=1.0.0
httpx>=0.27.0
```

---

## API key security

- Never commit your `zf_live_xxx` key to git
- Each MCP session uses the key you provide per-call
- Keys can be scoped (read-only, specific endpoints) from the dashboard
- Rotate keys anytime from [zentriaflow.com/dashboard/api](https://zentriaflow.com/dashboard/api)

---

## Links

- **Website:** [zentriaflow.com](https://zentriaflow.com)
- **API Docs:** [docs.zentriaflow.com](https://docs.zentriaflow.com)
- **Free trial:** No credit card · 100 API calls free · [Sign up](https://zentriaflow.com/signup)
- **Issues:** [github.com/zentriaflow/mcp-server/issues](https://github.com/zentriaflow/mcp-server/issues)

---

## License

MIT — use freely in commercial and personal projects.
