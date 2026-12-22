"""An MCP tool server: fixed demo exchange rates (a TOOL: same input -> same output, no conversation).

Started by l6_1 as a subprocess over stdio. You can also try it alone:  uv run s06_mcp/fx_mcp_server.py
"""
from mcp.server import MCPServer

RATES_PER_USD = {"USD": 1.0, "EUR": 0.92, "JPY": 151.0, "CAD": 1.37, "GBP": 0.79}   # fixed demo rates
mcp = MCPServer("fx-rates")


@mcp.tool(structured_output=True)
def convert(amount: float, to_currency: str) -> dict:
    """Convert a USD amount to another currency (EUR, JPY, CAD, GBP) with the demo rates."""
    code = to_currency.upper()
    if code not in RATES_PER_USD:
        raise ValueError(f"unknown currency {code}; known: {sorted(RATES_PER_USD)}")
    return {"usd": amount, "currency": code, "amount": round(amount * RATES_PER_USD[code], 2),
            "rate": RATES_PER_USD[code]}


if __name__ == "__main__":
    mcp.run()
