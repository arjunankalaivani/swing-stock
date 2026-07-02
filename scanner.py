import requests
import json
import re
import datetime
import urllib.parse
from bs4 import BeautifulSoup

import os

url = "https://mcp.tapetide.com/mcp"
mcp_token = os.environ.get("TAPETIDE_TOKEN", "tpt_rt_23af07f9486707cc58384d36cda0e59c36854e03ca3fac8df9f6eb30")
headers = {
    "Authorization": f"Bearer {mcp_token}",
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream"
}


def call_mcp_tool(name, arguments={}):
    payload = {
        "jsonrpc": "2.0",
        "method": "tools/call",
        "params": {
            "name": name,
            "arguments": arguments
        },
        "id": 1
    }
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=20)
        if response.status_code == 200:
            res_json = response.json()
            if "result" in res_json and "content" in res_json["result"]:
                text_content = res_json["result"]["content"][0]["text"]
                return json.loads(text_content)
        return None
    except Exception as e:
        print(f"Error calling MCP tool {name}: {e}")
        return None

def search_duckduckgo(query):
    """Fallback search using DuckDuckGo HTML interface if needed for contract validation"""
    headers_search = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }
    encoded_query = urllib.parse.quote_plus(query)
    search_url = f"https://html.duckduckgo.com/html/?q={encoded_query}"
    try:
        res = requests.get(search_url, headers=headers_search, timeout=10)
        if res.status_code == 200:
            soup = BeautifulSoup(res.text, "html.parser")
            snippets = []
            for link in soup.find_all("a", class_="result__snippet"):
                snippets.append(link.get_text())
            return "\n".join(snippets[:5])
    except Exception as e:
        print(f"DuckDuckGo search error: {e}")
    return ""

def parse_monetary_value(text):
    """Extract numbers matching 'X crore' or 'Rs X Cr' or '₹X Cr'"""
    # Regex to capture patterns like: 1,754 crore, Rs 29,000 crore, Rs.370 crore, 107.61 crore
    matches = re.findall(r'(?:Rs\.?\s*|₹\s*|Rs\s*)?([\d,]+(?:\.\d+)?)\s*(?:crore|cr|Cr|billion|bn|Billion|Billion)', text, re.IGNORECASE)
    if matches:
        # Clean comma separators and convert to float
        values = []
        for m in matches:
            try:
                values.append(float(m.replace(",", "")))
            except ValueError:
                continue
        return max(values) if values else None
    return None

def analyze_catalysts():
    print("Fetching market news and trending stocks...")
    news_response = call_mcp_tool("get_market_news")
    trending_response = call_mcp_tool("get_trending_stocks")
    
    if not news_response or "data" not in news_response:
        print("Failed to fetch news.")
        return []

    articles = news_response["data"]
    results = []
    
    processed_symbols = set()
    
    # Pre-seeded watchlist of interesting stocks to scan if mentioned or in trending
    # This prevents running heavy analysis on all 50+ stocks and focuses on ones with corporate action keywords
    keywords = ["order win", "contract", "acquire", "acquisition", "pledge", "downgrade", "sales of", "AUM", "raised", "disbursements", "slump sale"]
    
    for art in articles:
        symbol = art.get("symbol")
        if not symbol or symbol in processed_symbols:
            continue
            
        title = art.get("title", "")
        body = art.get("body", "")
        full_text = title + " " + body
        
        # Check if contains any catalyst keywords
        has_keyword = any(k.lower() in full_text.lower() for k in keywords)
        if not has_keyword:
            continue
            
        processed_symbols.add(symbol)
        print(f"Processing candidate symbol: {symbol}")
        
        # Call profiles
        profile = call_mcp_tool("get_company_profile", {"symbol": symbol})
        if not profile or "fundamentals" not in profile:
            continue
            
        # Get financials
        financials = call_mcp_tool("get_financials", {"symbol": symbol})
        forecasts = call_mcp_tool("get_forecasts", {"symbol": symbol})
        shareholding = call_mcp_tool("get_shareholding", {"symbol": symbol})
        pledges = call_mcp_tool("get_promoter_pledge", {"symbol": symbol})
        ratings = call_mcp_tool("get_credit_ratings", {"symbol": symbol})
        
        # Base fundamentals
        fundamentals = profile["fundamentals"]
        company = profile["company"]
        quote = profile.get("quote", {})
        
        # Extract financials
        rev_annual = fundamentals.get("yearly_revenue", 0) or 0
        pat_annual = fundamentals.get("net_income", 0) or 0
        
        # Look up monetary values in headline/body
        extracted_value = parse_monetary_value(full_text)
        
        # If it's a slump sale or contract win, perform Web Search to confirm details
        search_data = ""
        if "acquisition" in full_text.lower() or "slump sale" in full_text.lower():
            search_data = search_duckduckgo(f"{company.get('name', symbol)} acquisition deal value revenue 2026")
            if not extracted_value:
                extracted_value = parse_monetary_value(search_data)
                
        # Fallback to general validation if value is still None but mentioned in text
        if not extracted_value:
            # Let's search body for numbers or assign a sensible estimate if found
            num_matches = re.findall(r'(\d+)\s*%', full_text)
            if num_matches:
                extracted_value = float(num_matches[0]) # store percent if no absolute value
                
        # Materiality check
        is_material = False
        rev_impact_pct = 0.0
        pat_impact_pct = 0.0
        
        if extracted_value and rev_annual > 0:
            rev_impact_pct = (extracted_value / rev_annual) * 100
            # Assume 12% EBITDA margin and normal operating leverage (e.g. 25% tax rate) if not specified
            estimated_pat_impact = extracted_value * 0.12 * 0.75
            if pat_annual > 0:
                pat_impact_pct = (estimated_pat_impact / pat_annual) * 100
                
            # Materiality filter check (>5% revenue OR >10% PAT impact)
            if rev_impact_pct >= 5.0 or pat_impact_pct >= 10.0:
                is_material = True
                
        # Special cases like ranking wins or ratings downgrades (which don't have direct crore values but are material)
        if "ranking" in full_text.lower() or "rating" in full_text.lower() or "downgrade" in full_text.lower() or "EV Policy" in full_text.lower():
            is_material = True
            
        # Compile revised forecast before/after
        forecast_estimates = {}
        if forecasts and len(forecasts) > 0:
            # Parse forecasts for FY27/FY28
            for f in forecasts:
                if f.get("period_type") == "A" and "estimates" in f:
                    forecast_estimates = f["estimates"]
                    break
        
        # Compute Quality Score
        is_negative = "downgrade" in full_text.lower() or "pledge" in full_text.lower() or "EV Policy" in full_text.lower() or "drop" in full_text.lower() or "resigned" in full_text.lower()
        
        # Compile result object
        results.append({
            "symbol": symbol,
            "name": company.get("name", symbol),
            "sector": company.get("sector", "Other"),
            "industry": company.get("industry", "Other"),
            "market_cap": fundamentals.get("market_cap", 0),
            "cmp": quote.get("price", fundamentals.get("last_price", 0)),
            "pe": fundamentals.get("stock_pe", 0),
            "pb": fundamentals.get("price_to_book", 0),
            "de": fundamentals.get("debt_to_equity", 0),
            "roe": fundamentals.get("roe", 0),
            "roce": fundamentals.get("roce", 0),
            "fii": list(shareholding[0]["data"]["FIIs"].values())[-1] if shareholding else 0,
            "dii": list(shareholding[0]["data"]["DIIs"].values())[-1] if shareholding else 0,
            "promoter": list(shareholding[0]["data"]["Promoters"].values())[-1] if shareholding else 0,
            "is_negative": is_negative,
            "is_material": is_material,
            "catalyst_text": title,
            "catalyst_body": body,
            "extracted_value_cr": extracted_value,
            "rev_impact_pct": round(rev_impact_pct, 2),
            "pat_impact_pct": round(pat_impact_pct, 2),
            "search_validation": search_data[:500] if search_data else ""
        })
        
    return results
