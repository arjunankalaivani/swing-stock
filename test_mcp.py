import requests
import json
import sys

url = "https://mcp.tapetide.com/mcp"
headers = {
    "Authorization": "Bearer tpt_rt_23af07f9486707cc58384d36cda0e59c36854e03ca3fac8df9f6eb30",
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream"
}

# Let's test calling a tool, say, get_trending_stocks
# In JSON-RPC format, the method for executing tools is "tools/call"
payload = {
    "jsonrpc": "2.0",
    "method": "tools/call",
    "params": {
        "name": "get_trending_stocks",
        "arguments": {}
    },
    "id": 2
}

try:
    print("Testing tool call to Tapetide MCP...")
    response = requests.post(url, json=payload, headers=headers, timeout=10)
    print(f"Status Code: {response.status_code}")
    data = response.json()
    # Save the output to verify
    with open("response_debug.json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print("Successfully saved response to response_debug.json")
except Exception as e:
    print("Error:", e)
