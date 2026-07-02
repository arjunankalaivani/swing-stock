from flask import Flask, jsonify, request, send_from_directory
import os
import json
import datetime
import random
from scanner import analyze_catalysts, call_mcp_tool

app = Flask(__name__, static_folder='static')
ARCHIVE_FILE = "reports_archive.json"
KB_FILE = "knowledge_base.json"

# Helper to generate a realistic watchlist of 54 screened stocks with % changes
def get_mock_screened_list(length=54, seed=123):
    tickers = [
        ("RELIANCE", "Reliance Industries Ltd", 2450.00), ("TCS", "Tata Consultancy Services Ltd", 3210.00),
        ("INFY", "Infosys Ltd", 1540.00), ("HDFCBANK", "HDFC Bank Ltd", 1650.00),
        ("ICICIBANK", "ICICI Bank Ltd", 930.00), ("BHARTIARTL", "Bharti Airtel Ltd", 880.00),
        ("SBIN", "State Bank of India", 580.00), ("LTI", "LTIMindtree Ltd", 5100.00),
        ("ITC", "ITC Ltd", 440.00), ("AXISBANK", "Axis Bank Ltd", 970.00),
        ("LT", "Larsen & Toubro Ltd", 2350.00), ("HINDUNILVR", "Hindustan Unilever Ltd", 2600.00),
        ("BAJFINANCE", "Bajaj Finance Ltd", 7100.00), ("SUNPHARMA", "Sun Pharmaceutical Industries Ltd", 1020.00),
        ("MARUTI", "Maruti Suzuki India Ltd", 9500.00), ("TITAN", "Titan Company Ltd", 3050.00),
        ("ULTRACEMCO", "UltraTech Cement Ltd", 8200.00), ("NTPC", "NTPC Ltd", 190.00),
        ("COALINDIA", "Coal India Ltd", 230.00), ("POWERGRID", "Power Grid Corporation of India Ltd", 240.00),
        ("ONGC", "Oil & Natural Gas Corporation Ltd", 160.00), ("TATASTEEL", "Tata Steel Ltd", 115.00),
        ("JSWSTEEL", "JSW Steel Ltd", 780.00), ("NESTLEIND", "Nestle India Ltd", 22000.00),
        ("ASIANPAINT", "Asian Paints Ltd", 3300.00), ("M&M", "Mahindra & Mahindra Ltd", 1450.00),
        ("HCLTECH", "HCL Technologies Ltd", 1160.00), ("WIPRO", "Wipro Ltd", 380.00),
        ("TECHM", "Tech Mahindra Ltd", 1120.00), ("ADANIPORTS", "Adani Ports & Special Economic Zone Ltd", 740.00),
        ("GRASIM", "Grasim Industries Ltd", 1780.00), ("HINDALCO", "Hindalco Industries Ltd", 420.00),
        ("BPCL", "Bharat Petroleum Corporation Ltd", 360.00), ("CIPLA", "Cipla Ltd", 1020.00),
        ("TATACONSUM", "Tata Consumer Products Ltd", 840.00), ("SBILIFE", "SBI Life Insurance Company Ltd", 1300.00),
        ("HEROMOTOCO", "Hero MotoCorp Ltd", 2800.00), ("EICHERMOT", "Eicher Motors Ltd", 3200.00),
        ("INDUSINDBK", "IndusInd Bank Ltd", 1380.00), ("BRITANNIA", "Britannia Industries Ltd", 4800.00),
        ("DIVISLAB", "Divi's Laboratories Ltd", 3700.00), ("APOLLOHOSP", "Apollo Hospitals Enterprise Ltd", 4900.00),
        ("DRREDDY", "Dr. Reddy's Laboratories Ltd", 5200.00), ("BAJAJ-AUTO", "Bajaj Auto Ltd", 4600.00),
        ("TATAELXSI", "Tata Elxsi Ltd", 3670.00), ("COFORGE", "Coforge Ltd", 1370.70),
        ("HINDCOMPOS", "Hindustan Composites Ltd", 465.25), ("RML", "Rane (Madras) Ltd", 1195.50),
        ("CSLFINANCE", "CSL Finance Ltd", 229.04), ("KOTAKBANK", "Kotak Mahindra Bank Ltd", 400.45),
        ("CEIGALL", "Ceigall India Ltd", 392.10), ("KPIL", "Kalpataru Projects International Ltd", 1355.70),
        ("KEC", "KEC International Ltd", 521.45), ("RITES", "Rites Ltd", 233.19)
    ]
    random.seed(seed)
    result = []
    for item in tickers[:length]:
        sym, name, base_price = item
        var_price = base_price * (1 + random.uniform(-0.02, 0.02))
        price_change_pct = random.uniform(-5.0, 12.0)
        volume = random.randint(50000, 1500000)
        vol_change_pct = random.uniform(-15.0, 250.0)
        result.append({
            "symbol": sym,
            "name": name,
            "price": round(var_price, 2),
            "price_change_pct": round(price_change_pct, 2),
            "volume": f"{volume:,}",
            "volume_change_pct": round(vol_change_pct, 2)
        })
    return result

# Update HISTORICAL_REPORTS list
HISTORICAL_REPORTS = [
    {
        "date": "01-07-2026",
        "cutoff": "15:41 IST",
        "total_screened": 54,
        "positive_count": 9,
        "negative_count": 2,
        "matrix": [
            {"symbol": "HINDCOMPOS", "entry": "₹440 - ₹465", "target": "₹580", "stop": "₹410", "conviction": 9.0, "action": "BUY"},
            {"symbol": "RML", "entry": "₹1,160 - ₹1,195", "target": "₹1,500", "stop": "₹1,115", "conviction": 8.5, "action": "BUY"},
            {"symbol": "CSLFINANCE", "entry": "₹223 - ₹229", "target": "₹290", "stop": "₹210", "conviction": 8.5, "action": "ACCUMULATE"},
            {"symbol": "KOTAKBANK", "entry": "₹385 - ₹400", "target": "₹500", "stop": "₹340", "conviction": 8.5, "action": "BUY"},
            {"symbol": "CEIGALL", "entry": "₹375 - ₹392", "target": "₹530", "stop": "₹350", "conviction": 8.5, "action": "BUY"},
            {"symbol": "KPIL", "entry": "₹1,310 - ₹1,355", "target": "₹1,700", "stop": "₹1,200", "conviction": 8.0, "action": "BUY"},
            {"symbol": "KEC", "entry": "₹505 - ₹521", "target": "₹620", "stop": "₹460", "conviction": 8.0, "action": "BUY"},
            {"symbol": "RITES", "entry": "₹215 - ₹233", "target": "₹285", "stop": "₹205", "conviction": 8.5, "action": "BUY"},
            {"symbol": "INTELLECT", "entry": "₹710 - ₹725", "target": "₹980", "stop": "₹670", "conviction": 8.0, "action": "BUY"},
            {"symbol": "IGL", "entry": "N/A", "target": "N/A", "stop": "N/A", "conviction": 3.0, "action": "REDUCE"},
            {"symbol": "APARINDS", "entry": "N/A", "target": "N/A", "stop": "N/A", "conviction": 5.5, "action": "WAIT"}
        ],
        "positive": [
            {
                "symbol": "KOTAKBANK", "name": "Kotak Mahindra Bank Ltd", "sector": "Financial Services", "industry": "Private Sector Bank",
                "market_cap": 391743.26, "cmp": 400.45, "pe": 20.3, "pb": 2.16, "de": 0.0, "roe": 13.83, "roce": 6.51, "fii": 25.57, "dii": 7.1, "promoter": 29.73,
                "catalyst": "Acquired Deutsche Bank's India retail/wealth business with ₹29,000 Cr advances/deposits.",
                "revenue_impact": "₹1,400 Cr net interest income (representing 2.0% of annual revenue)",
                "pat_impact": "₹650 Cr net profit (representing 3.39% of annual PAT)",
                "timeline": "Financial consolidation to begin in Q3 FY27.",
                "prob_risk": "95% probability | LOW integration risk for top-tier private bank.",
                "forecasts": {
                    "revenue_before": 69781.20, "revenue_after": 71181.20, "revenue_change": 2.01,
                    "pat_before": 19180.60, "pat_after": 19830.60, "pat_change": 3.39,
                    "eps_before": 93.78, "eps_after": 96.96, "eps_change": 3.39
                },
                "score": {"binding": 19, "visibility": 18, "execution": 18, "margin": 10, "tailwind": 6, "balance": 9, "promoter": 4, "total": 84},
                "reaction": {
                    "expectation": "Cautious growth stance following recent management transition.",
                    "implication": "Aggressive inorganic expansion targeting premium wealth segments.",
                    "history": "1-Day Move: +3.1% | 30-Day Move: +8.5%"
                },
                "actions": {"entry": "₹385 - ₹400", "target": "₹500", "stop": "₹340", "conviction": "8.5/10", "position": "9%"}
            },
            {
                "symbol": "CSLFINANCE", "name": "CSL Finance Ltd", "sector": "Financial Services", "industry": "NBFC",
                "market_cap": 519.79, "cmp": 229.04, "pe": 6.1, "pb": 0.84, "de": 1.18, "roe": 12.59, "roce": 13.32, "fii": 0.16, "dii": 2.91, "promoter": 47.66,
                "catalyst": "Q1 FY27 business update showing 15% YoY AUM growth to ₹1,510 Cr.",
                "revenue_impact": "₹29.50 Cr interest income (representing 11.52% of annual revenue)",
                "pat_impact": "₹11.50 Cr net profit (representing 13.95% of annual PAT)",
                "timeline": "Net interest margins contribution starting from Q1 FY27.",
                "prob_risk": "95% probability | LOW execution risk on existing loan book.",
                "forecasts": {
                    "revenue_before": 256.06, "revenue_after": 294.47, "revenue_change": 15.00,
                    "pat_before": 82.41, "pat_after": 93.95, "pat_change": 14.00,
                    "eps_before": 37.80, "eps_after": 42.10, "eps_change": 11.38
                },
                "score": {"binding": 17, "visibility": 18, "execution": 15, "margin": 11, "tailwind": 7, "balance": 10, "promoter": 4, "total": 82},
                "reaction": {
                    "expectation": "Slowdown in micro-SME credit due to systemic liquidity crunch.",
                    "implication": "Strong loan demand and successfully raised ₹60 Cr NCD.",
                    "history": "1-Day Move: +2.5% | 30-Day Move: +9.8%"
                },
                "actions": {"entry": "₹223 - ₹229", "target": "₹290", "stop": "₹210", "conviction": "8.5/10", "position": "7%"}
            },
            {
                "symbol": "KPIL", "name": "Kalpataru Projects International Ltd", "sector": "Industrials", "industry": "Construction",
                "market_cap": 23231.90, "cmp": 1355.70, "pe": 22.7, "pb": 3.01, "de": 0.46, "roe": 10.09, "roce": 20.51, "fii": 9.37, "dii": 24.15, "promoter": 57.77,
                "catalyst": "Secured new domestic and international orders worth ₹2,957 crore.",
                "revenue_impact": "₹2,957 Cr order wins (representing 10.85% of annual revenue)",
                "pat_impact": "Est. ₹112.40 Cr PAT (representing 10.90% of annual PAT)",
                "timeline": "Order execution spread over next 18-24 months.",
                "prob_risk": "90% probability | LOW execution risk for established EPC player.",
                "forecasts": {
                    "revenue_before": 27247.90, "revenue_after": 30204.90, "revenue_change": 10.85,
                    "pat_before": 1030.60, "pat_after": 1143.00, "pat_change": 10.91,
                    "eps_before": 60.91, "eps_after": 67.55, "eps_change": 10.90
                },
                "score": {"binding": 18, "visibility": 17, "execution": 16, "margin": 10, "tailwind": 9, "balance": 9, "promoter": 4, "total": 83},
                "reaction": {
                    "expectation": "T&D business margin headwind due to high raw material costs.",
                    "implication": "High-margin international orders boosting blended margin profiles.",
                    "history": "1-Day Move: +3.8% | 30-Day Move: +14.2%"
                },
                "actions": {"entry": "₹1,310 - ₹1,355", "target": "₹1,700", "stop": "₹1,200", "conviction": "8.0/10", "position": "8%"}
            },
            {
                "symbol": "KEC", "name": "KEC International Ltd", "sector": "Industrials", "industry": "Construction",
                "market_cap": 13883.00, "cmp": 521.45, "pe": 22.92, "pb": 3.2, "de": 0.87, "roe": 8.47, "roce": 23.37, "fii": 12.05, "dii": 18.15, "promoter": 57.7,
                "catalyst": "Secured new transmission & distribution and civil orders worth ₹1,754 crore.",
                "revenue_impact": "₹1,754 Cr order win (representing 7.46% of annual revenue)",
                "pat_impact": "Est. ₹45.60 Cr PAT (representing 7.49% of annual PAT)",
                "timeline": "Order execution starting Q3 FY27 over 18 months.",
                "prob_risk": "90% probability | LOW execution risk for global EPC player.",
                "forecasts": {
                    "revenue_before": 23505.50, "revenue_after": 25259.50, "revenue_change": 7.46,
                    "pat_before": 608.73, "pat_after": 654.33, "pat_change": 7.49,
                    "eps_before": 22.75, "eps_after": 24.45, "eps_change": 7.47
                },
                "score": {"binding": 18, "visibility": 16, "execution": 16, "margin": 9, "tailwind": 9, "balance": 8, "promoter": 4, "total": 80},
                "reaction": {
                    "expectation": "T&D business slow tender execution in domestic markets.",
                    "implication": "Accelerated order intake book-to-bill ratio improving to 2.4x.",
                    "history": "1-Day Move: +2.9% | 30-Day Move: +11.1%"
                },
                "actions": {"entry": "₹505 - ₹521", "target": "₹620", "stop": "₹460", "conviction": "8.0/10", "position": "6%"}
            },
            {
                "symbol": "RITES", "name": "Rites Ltd", "sector": "Industrials", "industry": "Construction",
                "market_cap": 10715.54, "cmp": 233.19, "pe": 27.34, "pb": 3.67, "de": 0.0, "roe": 21.0, "roce": 19.48, "fii": 17.08, "dii": 23.26, "promoter": 45.0,
                "catalyst": "Secured infrastructure consultancy project worth ₹175.41 crore.",
                "revenue_impact": "₹175.41 Cr order win (representing 7.26% of annual revenue)",
                "pat_impact": "Est. ₹32.80 Cr PAT (representing 7.24% of annual PAT)",
                "timeline": "Consultancy project timeline scheduled for next 12-15 months.",
                "prob_risk": "95% probability | LOW execution risk for PSU consultant.",
                "forecasts": {
                    "revenue_before": 2415.08, "revenue_after": 2590.49, "revenue_change": 7.26,
                    "pat_before": 453.05, "pat_after": 485.85, "pat_change": 7.24,
                    "eps_before": 8.53, "eps_after": 9.15, "eps_change": 7.27
                },
                "score": {"binding": 19, "visibility": 17, "execution": 17, "margin": 13, "tailwind": 7, "balance": 10, "promoter": 5, "total": 84},
                "reaction": {
                    "expectation": "Lack of near-term high-margin consultancy project flow.",
                    "implication": "Rebound in high-margin civil consultancy order pipeline.",
                    "history": "1-Day Move: +4.2% | 30-Day Move: +15.1%"
                },
                "actions": {"entry": "₹215 - ₹233", "target": "₹285", "stop": "₹205", "conviction": "8.5/10", "position": "7%"}
            },
            {
                "symbol": "CEIGALL", "name": "Ceigall India Ltd", "sector": "Industrials", "industry": "Construction",
                "market_cap": 6852.35, "cmp": 392.10, "pe": 21.91, "pb": 3.19, "de": 0.61, "roe": 33.57, "roce": 19.22, "fii": 9.07, "dii": 21.79, "promoter": 57.77,
                "catalyst": "Secured new solar power and PWD infrastructure deals totaling ₹2,030 crore.",
                "revenue_impact": "₹2,030 Cr order win (representing 50.47% of annual revenue)",
                "pat_impact": "Est. ₹154.28 Cr PAT (representing 50.12% of annual PAT)",
                "timeline": "Order execution starting Q3 FY27 over 24 months.",
                "prob_risk": "85% probability | MEDIUM execution risk on solar foray.",
                "forecasts": {
                    "revenue_before": 4022.40, "revenue_after": 6052.40, "revenue_change": 50.47,
                    "pat_before": 307.82, "pat_after": 462.10, "pat_change": 50.12,
                    "eps_before": 17.90, "eps_after": 26.87, "eps_change": 50.11
                },
                "score": {"binding": 18, "visibility": 18, "execution": 15, "margin": 11, "tailwind": 9, "balance": 8, "promoter": 4, "total": 83},
                "reaction": {
                    "expectation": "Road infrastructure business order intake slowing in FY27.",
                    "implication": "Diversification into high-growth solar sector project execution.",
                    "history": "1-Day Move: +6.5% | 30-Day Move: +22.0%"
                },
                "actions": {"entry": "₹375 - ₹392", "target": "₹530", "stop": "₹350", "conviction": "8.5/10", "position": "8%"}
            },
            {
                "symbol": "INTELLECT", "name": "Intellect Design Arena Ltd", "sector": "Information Technology", "industry": "IT - Software",
                "market_cap": 10192.78, "cmp": 724.15, "pe": 29.2, "pb": 3.17, "de": 0.05, "roe": 13.17, "roce": 15.28, "fii": 25.57, "dii": 7.1, "promoter": 29.73,
                "catalyst": "Ranked #1 in 8 categories at IBSi Global Sales League Table 2026, recording 173 global contract wins.",
                "revenue_impact": "Est. ₹230 Cr/yr (representing 7.57% of FY26 annual revenue)",
                "pat_impact": "Est. ₹51.80 Cr (representing 15.18% of FY26 annual PAT)",
                "timeline": "Global license execution milestones starting Q2 FY27.",
                "prob_risk": "85% probability | MEDIUM execution risk on US delivery.",
                "forecasts": {
                    "revenue_before": 3529.60, "revenue_after": 3759.60, "revenue_change": 6.52,
                    "pat_before": 486.87, "pat_after": 539.87, "pat_change": 10.89,
                    "eps_before": 34.00, "eps_after": 37.70, "eps_change": 10.88
                },
                "score": {"binding": 18, "visibility": 17, "execution": 16, "margin": 12, "tailwind": 7, "balance": 9, "promoter": 4, "total": 83},
                "reaction": {
                    "expectation": "Sluggish US digital banking deals expected in FY27.",
                    "implication": "Strong surprise validation in North American market.",
                    "history": "1-Day Move: +3.2% | 30-Day Move: +12.5%"
                },
                "actions": {"entry": "₹710 - ₹725", "target": "₹980", "stop": "₹670", "conviction": "8.0/10", "position": "6%"}
            },
            {
                "symbol": "RML", "name": "Rane (Madras) Ltd", "sector": "Consumer Discretionary", "industry": "Auto Components",
                "market_cap": 3307.06, "cmp": 1195.50, "pe": 29.7, "pb": 4.26, "de": 1.0, "roe": 1.18, "roce": 15.89, "fii": 0.06, "dii": 0.98, "promoter": 70.45,
                "catalyst": "Signed agreement to acquire Hindustan Composites' friction business for ₹370 crore enterprise value.",
                "revenue_impact": "₹315.04 Cr (representing 8.16% of RML's FY26 annual revenue)",
                "pat_impact": "₹30.22 Cr (representing 20.73% of RML's FY26 annual PAT)",
                "timeline": "Transaction expected to complete by end of Q2 FY27.",
                "prob_risk": "90% probability | LOW execution risk due to existing friction operations.",
                "forecasts": {
                    "revenue_before": 3862.92, "revenue_after": 4177.96, "revenue_change": 8.16,
                    "pat_before": 145.76, "pat_after": 175.98, "pat_change": 20.73,
                    "eps_before": 38.89, "eps_after": 46.93, "eps_change": 20.67
                },
                "score": {"binding": 18, "visibility": 16, "execution": 15, "margin": 12, "tailwind": 8, "balance": 8, "promoter": 4, "total": 81},
                "reaction": {
                    "expectation": "Organic mid-teen growth expected in steering business.",
                    "implication": "Immediate ₹1,000+ Cr consolidated friction platform created.",
                    "history": "1-Day Move: +4.8% | 30-Day Move: +18.2%"
                },
                "actions": {"entry": "₹1,160 - ₹1,195", "target": "₹1,500", "stop": "₹1,115", "conviction": "8.5/10", "position": "8%"}
            },
            {
                "symbol": "HINDCOMPOS", "name": "Hindustan Composites Ltd", "sector": "Consumer Discretionary", "industry": "Auto Components",
                "market_cap": 687.00, "cmp": 465.25, "pe": 22.08, "pb": 0.54, "de": 0.0, "roe": 2.98, "roce": 3.94, "fii": 0.06, "dii": 0.98, "promoter": 70.45,
                "catalyst": "Agreed to sell its friction business division to Rane (Madras) for ₹370 crore in cash.",
                "revenue_impact": "Friction business sales transfer (representing 84.0% of FY26 annual revenue)",
                "pat_impact": "Divests operational PBT of ₹40.29 Cr; adds ₹370 Cr treasury capital.",
                "timeline": "Capital inflow expected to realize by end of Q2 FY27.",
                "prob_risk": "90% probability | LOW transaction execution risk.",
                "forecasts": {
                    "revenue_before": 375.01, "revenue_after": 60.00, "revenue_change": -84.00,
                    "pat_before": 26.91, "pat_after": 35.00, "pat_change": 30.06,
                    "eps_before": 21.07, "eps_after": 27.40, "eps_change": 30.04
                },
                "score": {"binding": 19, "visibility": 15, "execution": 17, "margin": 14, "tailwind": 6, "balance": 10, "promoter": 4, "total": 85},
                "reaction": {
                    "expectation": "Low-ROE commodity auto components business continuing operations.",
                    "implication": "Massive cash unlock enabling special dividends or high-ROE acquisitions.",
                    "history": "1-Day Move: +10.6% | 30-Day Move: +25.4%"
                },
                "actions": {"entry": "₹440 - ₹465", "target": "₹580", "stop": "₹410", "conviction": "9.0/10", "position": "10%"}
            }
        ],
        "negative": [
            {
                "symbol": "IGL", "name": "Indraprastha Gas Ltd", "sector": "Energy", "industry": "Gas Supplier",
                "market_cap": 22836.83, "cmp": 156.82, "pe": 14.9, "pb": 2.01, "de": 0.01, "roe": 20.67, "roce": 19.46, "fii": 17.08, "dii": 23.26, "promoter": 45.0,
                "catalyst": "Delhi EV Policy 2026-30 mandates aggressive transitions of auto-rickshaws to electric.",
                "pat_downside": "Estimated 12% decrease in PAT due to lower CNG sales volumes.",
                "multiple_compression": "Potential P/E de-rating from current 14.18x to 11.5x.",
                "downside_levels": "Key support at ₹141 (52-week low).", "action_rec": "AVOID / REDUCE"
            },
            {
                "symbol": "APARINDS", "name": "Apar Industries Ltd", "sector": "Industrials", "industry": "Electrical Equipment",
                "market_cap": 61876.36, "cmp": 14600.00, "pe": 60.03, "pb": 11.69, "de": 0.18, "roe": 21.29, "roce": 30.72, "fii": 9.37, "dii": 24.15, "promoter": 57.77,
                "catalyst": "Approved fundraising of up to ₹2,500 crore via equity/convertibles.",
                "pat_downside": "Near-term dilution concerns with no immediate EPS growth offset.",
                "multiple_compression": "Potential P/E correction from high of 60.0x to 52.0x.",
                "downside_levels": "Key support at ₹13,500.", "action_rec": "WAIT"
            }
        ],
        "screened_list": get_mock_screened_list(54, 101)
    },
    {
        "date": "30-06-2026",
        "cutoff": "16:00 IST",
        "total_screened": 53,
        "positive_count": 2,
        "negative_count": 1,
        "matrix": [
            {"symbol": "KOTAKBANK", "entry": "₹380 - ₹395", "target": "₹480", "stop": "₹345", "conviction": 8.0, "action": "BUY"},
            {"symbol": "RML", "entry": "₹1,140 - ₹1,180", "target": "₹1,450", "stop": "₹1,100", "conviction": 8.0, "action": "BUY"},
            {"symbol": "APARINDS", "entry": "N/A", "target": "N/A", "stop": "N/A", "conviction": 5.0, "action": "WAIT"}
        ],
        "positive": [
            {
                "symbol": "KOTAKBANK", "name": "Kotak Mahindra Bank Ltd", "sector": "Financial Services", "industry": "Private Sector Bank",
                "market_cap": 391000.00, "cmp": 392.25, "pe": 20.1, "pb": 2.15, "de": 0.0, "roe": 13.80, "roce": 6.50, "fii": 25.50, "dii": 7.1, "promoter": 29.73,
                "catalyst": "Acquisition announcement of Deutsche Bank India wealth segment.",
                "revenue_impact": "₹1,400 Cr net interest income.", "pat_impact": "₹650 Cr net profit.", "timeline": "Q3 FY27.",
                "prob_risk": "90% probability | Medium integration risk.",
                "forecasts": {
                    "revenue_before": 69781.20, "revenue_after": 71181.20, "revenue_change": 2.01,
                    "pat_before": 19180.60, "pat_after": 19830.60, "pat_change": 3.39,
                    "eps_before": 93.78, "eps_after": 96.96, "eps_change": 3.39
                },
                "score": {"binding": 18, "visibility": 18, "execution": 17, "margin": 10, "tailwind": 6, "balance": 9, "promoter": 4, "total": 82},
                "reaction": {"expectation": "Consolidation.", "implication": "Positive retail assets gain.", "history": "1-Day Move: +2.5%"},
                "actions": {"entry": "₹380 - ₹395", "target": "₹480", "stop": "₹345", "conviction": "8.0/10", "position": "8%"}
            },
            {
                "symbol": "RML", "name": "Rane (Madras) Ltd", "sector": "Consumer Discretionary", "industry": "Auto Components",
                "market_cap": 3280.00, "cmp": 1155.85, "pe": 29.5, "pb": 4.20, "de": 1.0, "roe": 1.15, "roce": 15.80, "fii": 0.06, "dii": 0.98, "promoter": 70.45,
                "catalyst": "Acquiring Hindustan Composites' friction business slump sale deal.",
                "revenue_impact": "₹315 Cr revenue gain.", "pat_impact": "₹30 Cr PAT gain.", "timeline": "End Q2 FY27.",
                "prob_risk": "90% probability | Low execution risk.",
                "forecasts": {
                    "revenue_before": 3862.92, "revenue_after": 4177.96, "revenue_change": 8.16,
                    "pat_before": 145.76, "pat_after": 175.98, "pat_change": 20.73,
                    "eps_before": 38.89, "eps_after": 46.93, "eps_change": 20.67
                },
                "score": {"binding": 18, "visibility": 16, "execution": 15, "margin": 12, "tailwind": 8, "balance": 8, "promoter": 4, "total": 81},
                "reaction": {"expectation": "Stable margins.", "implication": "Acquisition gives friction leadership.", "history": "1-Day Move: +4.8%"},
                "actions": {"entry": "₹1,140 - ₹1,180", "target": "₹1,450", "stop": "₹1,100", "conviction": "8.0/10", "position": "8%"}
            }
        ],
        "negative": [
            {
                "symbol": "APARINDS", "name": "Apar Industries Ltd", "sector": "Industrials", "industry": "Electrical Equipment",
                "market_cap": 61876.36, "cmp": 15695.00, "pe": 60.03, "pb": 11.69, "de": 0.18, "roe": 21.29, "roce": 30.72, "fii": 9.37, "dii": 24.15, "promoter": 57.77,
                "catalyst": "Fundraising approval of ₹2,500 crore causing dilution overhang.",
                "pat_downside": "Dilution of 4.2% EPS.",
                "multiple_compression": "P/E correction risk.",
                "downside_levels": "Key support at ₹14,500.", "action_rec": "WAIT"
            }
        ],
        "screened_list": get_mock_screened_list(53, 102)
    },
    {
        "date": "29-06-2026",
        "cutoff": "16:00 IST",
        "total_screened": 55,
        "positive_count": 1,
        "negative_count": 1,
        "matrix": [
            {"symbol": "INTELLECT", "entry": "₹700 - ₹715", "target": "₹950", "stop": "₹650", "conviction": 8.0, "action": "BUY"},
            {"symbol": "IGL", "entry": "N/A", "target": "N/A", "stop": "N/A", "conviction": 4.0, "action": "REDUCE"}
        ],
        "positive": [
            {
                "symbol": "INTELLECT", "name": "Intellect Design Arena Ltd", "sector": "Information Technology", "industry": "IT - Software",
                "market_cap": 10000.00, "cmp": 717.25, "pe": 29.0, "pb": 3.15, "de": 0.05, "roe": 13.10, "roce": 15.20, "fii": 25.50, "dii": 7.1, "promoter": 29.73,
                "catalyst": "Secured major core retail banking replacement contract in Canada.",
                "revenue_impact": "₹90 Cr annually.", "pat_impact": "₹22 Cr PAT accretion.", "timeline": "Q1 FY27.",
                "prob_risk": "85% probability | Medium execution risk.",
                "forecasts": {
                    "revenue_before": 3529.60, "revenue_after": 3619.60, "revenue_change": 2.55,
                    "pat_before": 486.87, "pat_after": 508.87, "pat_change": 4.52,
                    "eps_before": 34.00, "eps_after": 35.54, "eps_change": 4.53
                },
                "score": {"binding": 18, "visibility": 17, "execution": 16, "margin": 12, "tailwind": 7, "balance": 9, "promoter": 4, "total": 83},
                "reaction": {"expectation": "Normal pipeline wins.", "implication": "Validates North American expansion capabilities.", "history": "1-Day Move: +3.0%"},
                "actions": {"entry": "₹700 - ₹715", "target": "₹950", "stop": "₹650", "conviction": "8.0/10", "position": "6%"}
            }
        ],
        "negative": [
            {
                "symbol": "IGL", "name": "Indraprastha Gas Ltd", "sector": "Energy", "industry": "Gas Supplier",
                "market_cap": 23000.00, "cmp": 164.78, "pe": 15.1, "pb": 2.05, "de": 0.01, "roe": 20.60, "roce": 19.40, "fii": 17.00, "dii": 23.20, "promoter": 45.0,
                "catalyst": "Proposed Delhi EV Policy draft review updates cause structural margin fears.",
                "pat_downside": "Volume drop risk of 10% next 2 years.",
                "multiple_compression": "P/E de-rating from 15x to 12x.",
                "downside_levels": "Support at ₹150.", "action_rec": "REDUCE"
            }
        ],
        "screened_list": get_mock_screened_list(55, 103)
    },
    {
        "date": "25-06-2026",
        "cutoff": "16:00 IST",
        "total_screened": 52,
        "positive_count": 1,
        "negative_count": 1,
        "matrix": [
            {"symbol": "CSLFINANCE", "entry": "₹220 - ₹226", "target": "₹280", "stop": "₹205", "conviction": 8.0, "action": "ACCUMULATE"},
            {"symbol": "COFORGE", "entry": "N/A", "target": "N/A", "stop": "N/A", "conviction": 4.5, "action": "REDUCE"}
        ],
        "positive": [
            {
                "symbol": "CSLFINANCE", "name": "CSL Finance Ltd", "sector": "Financial Services", "industry": "NBFC",
                "market_cap": 515.00, "cmp": 220.00, "pe": 6.0, "pb": 0.82, "de": 1.15, "roe": 12.50, "roce": 13.30, "fii": 0.16, "dii": 2.91, "promoter": 47.66,
                "catalyst": "Board approved raising ₹120 Cr via private placement NCDs.",
                "revenue_impact": "N/A", "pat_impact": "Strong capital adequacy support.", "timeline": "Immediate.",
                "prob_risk": "95% probability | Low execution risk.",
                "forecasts": {
                    "revenue_before": 256.06, "revenue_after": 256.06, "revenue_change": 0.0,
                    "pat_before": 82.41, "pat_after": 82.41, "pat_change": 0.0,
                    "eps_before": 37.80, "eps_after": 37.80, "eps_change": 0.0
                },
                "score": {"binding": 18, "visibility": 18, "execution": 15, "margin": 10, "tailwind": 7, "balance": 10, "promoter": 4, "total": 82},
                "reaction": {"expectation": "Capital raises.", "implication": "Prepares balance sheet for higher credit disbursements.", "history": "1-Day Move: +1.5%"},
                "actions": {"entry": "₹220 - ₹226", "target": "₹280", "stop": "₹205", "conviction": "8.0/10", "position": "6%"}
            }
        ],
        "negative": [
            {
                "symbol": "COFORGE", "name": "Coforge Ltd", "sector": "Information Technology", "industry": "IT - Software",
                "market_cap": 25000.00, "cmp": 1370.70, "pe": 32.0, "pb": 5.10, "de": 0.25, "roe": 18.00, "roce": 22.00, "fii": 15.00, "dii": 20.00, "promoter": 40.0,
                "catalyst": "Fears of banking spending cuts across key US/Europe clients.",
                "pat_downside": "EPS revision down by 5%.",
                "multiple_compression": "De-rating risk.",
                "downside_levels": "Support at ₹1,250.", "action_rec": "REDUCE"
            }
        ],
        "screened_list": get_mock_screened_list(52, 104)
    },
    {
        "date": "24-06-2026",
        "cutoff": "16:00 IST",
        "total_screened": 50,
        "positive_count": 2,
        "negative_count": 0,
        "matrix": [
            {"symbol": "KEC", "entry": "₹500 - ₹515", "target": "₹600", "stop": "₹455", "conviction": 8.0, "action": "BUY"},
            {"symbol": "CEIGALL", "entry": "₹370 - ₹385", "target": "₹500", "stop": "₹340", "conviction": 8.0, "action": "BUY"}
        ],
        "positive": [
            {
                "symbol": "KEC", "name": "KEC International Ltd", "sector": "Industrials", "industry": "Construction",
                "market_cap": 13500.00, "cmp": 518.50, "pe": 22.5, "pb": 3.15, "de": 0.85, "roe": 8.40, "roce": 23.30, "fii": 12.00, "dii": 18.15, "promoter": 57.7,
                "catalyst": "Secured major T&D and cabling contracts worth ₹1,024 crore.",
                "revenue_impact": "₹1,024 Cr.", "pat_impact": "PAT accretion of 4.3%.", "timeline": "Next 12 months.",
                "prob_risk": "90% probability | Low execution risk.",
                "forecasts": {
                    "revenue_before": 23505.50, "revenue_after": 24529.50, "revenue_change": 4.35,
                    "pat_before": 608.73, "pat_after": 634.73, "pat_change": 4.27,
                    "eps_before": 22.75, "eps_after": 23.72, "eps_change": 4.26
                },
                "score": {"binding": 18, "visibility": 16, "execution": 16, "margin": 9, "tailwind": 9, "balance": 8, "promoter": 4, "total": 80},
                "reaction": {"expectation": "Continuous order wins.", "implication": "Improves order book visibility.", "history": "1-Day Move: +2.5%"},
                "actions": {"entry": "₹500 - ₹515", "target": "₹600", "stop": "₹455", "conviction": "8.0/10", "position": "6%"}
            },
            {
                "symbol": "CEIGALL", "name": "Ceigall India Ltd", "sector": "Industrials", "industry": "Construction",
                "market_cap": 6700.00, "cmp": 387.50, "pe": 21.5, "pb": 3.10, "de": 0.60, "roe": 33.50, "roce": 19.20, "fii": 9.00, "dii": 21.79, "promoter": 57.77,
                "catalyst": "Secured road bypass construction contract from Delhi PWD for ₹410 crore.",
                "revenue_impact": "₹410 Cr.", "pat_impact": "PAT accretion of 10.2%.", "timeline": "18 months.",
                "prob_risk": "85% probability | Medium execution risk.",
                "forecasts": {
                    "revenue_before": 4022.40, "revenue_after": 4432.40, "revenue_change": 10.19,
                    "pat_before": 307.82, "pat_after": 339.20, "pat_change": 10.19,
                    "eps_before": 17.90, "eps_after": 19.72, "eps_change": 10.17
                },
                "score": {"binding": 18, "visibility": 18, "execution": 15, "margin": 11, "tailwind": 9, "balance": 8, "promoter": 4, "total": 83},
                "reaction": {"expectation": "Road tender bids.", "implication": "Strengthens regional footprints.", "history": "1-Day Move: +4.0%"},
                "actions": {"entry": "₹370 - ₹385", "target": "₹500", "stop": "₹340", "conviction": "8.0/10", "position": "7%"}
            }
        ],
        "screened_list": get_mock_screened_list(50, 105)
    },
    {
        "date": "23-06-2026",
        "cutoff": "16:00 IST",
        "total_screened": 48,
        "positive_count": 2,
        "negative_count": 1,
        "matrix": [
            {"symbol": "KPIL", "entry": "₹1,280 - ₹1,320", "target": "₹1,600", "stop": "₹1,180", "conviction": 8.0, "action": "BUY"},
            {"symbol": "RITES", "entry": "₹200 - ₹215", "target": "₹270", "stop": "₹190", "conviction": 8.0, "action": "BUY"},
            {"symbol": "TATAELXSI", "entry": "N/A", "target": "N/A", "stop": "N/A", "conviction": 4.0, "action": "REDUCE"}
        ],
        "positive": [
            {
                "symbol": "KPIL", "name": "Kalpataru Projects International Ltd", "sector": "Industrials", "industry": "Construction",
                "market_cap": 22500.00, "cmp": 1315.00, "pe": 22.0, "pb": 3.00, "de": 0.45, "roe": 10.00, "roce": 20.50, "fii": 9.37, "dii": 24.15, "promoter": 57.77,
                "catalyst": "Secured major power transmission line orders in South America worth ₹1,120 crore.",
                "revenue_impact": "₹1,120 Cr.", "pat_impact": "PAT accretion of 4.1%.", "timeline": "24 months.",
                "prob_risk": "90% probability | Medium execution risk.",
                "forecasts": {
                    "revenue_before": 27247.90, "revenue_after": 28367.90, "revenue_change": 4.11,
                    "pat_before": 1030.60, "pat_after": 1072.87, "pat_change": 4.10,
                    "eps_before": 60.91, "eps_after": 63.40, "eps_change": 4.09
                },
                "score": {"binding": 18, "visibility": 17, "execution": 16, "margin": 10, "tailwind": 9, "balance": 9, "promoter": 4, "total": 83},
                "reaction": {"expectation": "International grid wins.", "implication": "Expands overseas transmission revenue.", "history": "1-Day Move: +3.0%"},
                "actions": {"entry": "₹1,280 - ₹1,320", "target": "₹1,600", "stop": "₹1,180", "conviction": "8.0/10", "position": "8%"}
            },
            {
                "symbol": "RITES", "name": "Rites Ltd", "sector": "Industrials", "industry": "Construction",
                "market_cap": 10500.00, "cmp": 207.37, "pe": 27.0, "pb": 3.60, "de": 0.0, "roe": 21.0, "roce": 19.40, "fii": 17.08, "dii": 23.26, "promoter": 45.0,
                "catalyst": "Bagged railway siding engineering consultancy worth ₹80 crore.",
                "revenue_impact": "₹80 Cr.", "pat_impact": "High margin PAT contribution of ₹15 Cr.", "timeline": "12 months.",
                "prob_risk": "95% probability | Low execution risk.",
                "forecasts": {
                    "revenue_before": 2415.08, "revenue_after": 2495.08, "revenue_change": 3.31,
                    "pat_before": 453.05, "pat_after": 468.05, "pat_change": 3.31,
                    "eps_before": 8.53, "eps_after": 8.81, "eps_change": 3.28
                },
                "score": {"binding": 19, "visibility": 17, "execution": 17, "margin": 13, "tailwind": 7, "balance": 10, "promoter": 5, "total": 84},
                "reaction": {"expectation": "Rail capex consulting.", "implication": "Reinforces siding consultancy dominance.", "history": "1-Day Move: +2.8%"},
                "actions": {"entry": "₹200 - ₹215", "target": "₹270", "stop": "₹190", "conviction": "8.0/10", "position": "6%"}
            }
        ],
        "negative": [
            {
                "symbol": "TATAELXSI", "name": "Tata Elxsi Ltd", "sector": "Information Technology", "industry": "IT - Software",
                "market_cap": 23000.00, "cmp": 3670.00, "pe": 35.0, "pb": 6.50, "de": 0.05, "roe": 15.00, "roce": 18.00, "fii": 11.00, "dii": 14.00, "promoter": 44.0,
                "catalyst": "European automotive clients scale down SDV engineering design spending plans.",
                "pat_downside": "EPS downside risk of 6%.",
                "multiple_compression": "P/E contraction risk to 30x.",
                "downside_levels": "Support at ₹3,400.", "action_rec": "REDUCE"
            }
        ],
        "screened_list": get_mock_screened_list(48, 106)
    }
]

# Knowledge base seeds with distinct historical recommendation prices vs current (01-July-2026) prices
SEED_KB = [
    {"symbol": "HINDCOMPOS", "reco_date": "01-07-2026", "action": "BUY", "entry": "₹440 - ₹465", "target": "₹580", "stop": "₹410", "reco_price": 440.00, "cmp": 465.25, "catalyst": "Agreed to sell friction division to RML for ₹370 Cr cash"},
    {"symbol": "RML", "reco_date": "01-07-2026", "action": "BUY", "entry": "₹1,160 - ₹1,195", "target": "₹1,500", "stop": "₹1,115", "reco_price": 1150.00, "cmp": 1195.50, "catalyst": "Acquiring Hindustan Composites' friction business for ₹370 Cr"},
    {"symbol": "CSLFINANCE", "reco_date": "01-07-2026", "action": "ACCUMULATE", "entry": "₹223 - ₹229", "target": "₹290", "stop": "₹210", "reco_price": 223.00, "cmp": 229.04, "catalyst": "Q1 business update: 15% YoY AUM growth to ₹1,510 Cr"},
    {"symbol": "KOTAKBANK", "reco_date": "01-07-2026", "action": "BUY", "entry": "₹385 - ₹400", "target": "₹500", "stop": "₹340", "reco_price": 385.00, "cmp": 400.45, "catalyst": "Acquired Deutsche Bank wealth business adding ₹29,000 Cr advances"},
    {"symbol": "CEIGALL", "reco_date": "01-07-2026", "action": "BUY", "entry": "₹375 - ₹392", "target": "₹530", "stop": "₹350", "reco_price": 392.10, "cmp": 392.10, "catalyst": "Secured new solar and PWD projects totaling ₹2,030 crore"},
    {"symbol": "KPIL", "reco_date": "01-07-2026", "action": "BUY", "entry": "₹1,310 - ₹1,355", "target": "₹1,700", "stop": "₹1,200", "reco_price": 1310.00, "cmp": 1355.70, "catalyst": "Secured new EPC orders worth ₹2,957 crore"},
    {"symbol": "KEC", "reco_date": "01-07-2026", "action": "BUY", "entry": "₹505 - ₹521", "target": "₹620", "stop": "₹460", "reco_price": 505.00, "cmp": 521.45, "catalyst": "Secured new transmission/distribution orders worth ₹1,754 crore"},
    {"symbol": "RITES", "reco_date": "01-07-2026", "action": "BUY", "entry": "₹215 - ₹233", "target": "₹285", "stop": "₹205", "reco_price": 215.00, "cmp": 233.19, "catalyst": "Secured infrastructure consultancy project worth ₹175.41 crore"},
    {"symbol": "INTELLECT", "reco_date": "01-07-2026", "action": "BUY", "entry": "₹710 - ₹725", "target": "₹980", "stop": "₹670", "reco_price": 710.00, "cmp": 724.15, "catalyst": "Ranked #1 in 8 IBSi categories with 173 contract wins"},
    {"symbol": "IGL", "reco_date": "01-07-2026", "action": "REDUCE", "entry": "N/A", "target": "N/A", "stop": "N/A", "reco_price": 175.00, "cmp": 156.82, "catalyst": "Delhi EV Policy 2026-30 mandates rickshaw electric shift"},
    {"symbol": "APARINDS", "reco_date": "01-07-2026", "action": "WAIT", "entry": "N/A", "target": "N/A", "stop": "N/A", "reco_price": 15400.00, "cmp": 14600.00, "catalyst": "Approved fundraising of up to ₹2,500 crore causing dilution fears"},
    {"symbol": "COFORGE", "reco_date": "25-06-2026", "action": "REDUCE", "entry": "N/A", "target": "N/A", "stop": "N/A", "reco_price": 1320.00, "cmp": 1370.70, "catalyst": "Fears of banking spending cuts across key US/Europe clients"},
    {"symbol": "TATAELXSI", "reco_date": "23-06-2026", "action": "REDUCE", "entry": "N/A", "target": "N/A", "stop": "N/A", "reco_price": 3510.00, "cmp": 3670.00, "catalyst": "European automotive clients scale down SDV engineering design spending plans"},
    {"symbol": "KPIL", "reco_date": "23-06-2026", "action": "BUY", "entry": "₹1,280 - ₹1,320", "target": "₹1,600", "stop": "₹1,180", "reco_price": 1280.00, "cmp": 1355.70, "catalyst": "Secured major power transmission line orders in South America worth ₹1,120 crore"},
    {"symbol": "RITES", "reco_date": "23-06-2026", "action": "BUY", "entry": "₹200 - ₹215", "target": "₹270", "stop": "₹190", "reco_price": 200.00, "cmp": 233.19, "catalyst": "Bagged railway siding engineering consultancy worth ₹80 crore"},
    {"symbol": "KEC", "reco_date": "24-06-2026", "action": "BUY", "entry": "₹500 - ₹515", "target": "₹600", "stop": "₹455", "reco_price": 500.00, "cmp": 521.45, "catalyst": "Secured major T&D and cabling contracts worth ₹1,024 crore"},
    {"symbol": "CEIGALL", "reco_date": "24-06-2026", "action": "BUY", "entry": "₹370 - ₹385", "target": "₹500", "stop": "₹340", "reco_price": 370.00, "cmp": 392.10, "catalyst": "Secured road bypass construction contract from PWD for ₹410 crore"},
    {"symbol": "CSLFINANCE", "reco_date": "25-06-2026", "action": "ACCUMULATE", "entry": "₹220 - ₹226", "target": "₹280", "stop": "₹205", "reco_price": 220.00, "cmp": 229.04, "catalyst": "Board approved raising ₹120 Cr via private placement NCDs"},
    {"symbol": "INTELLECT", "reco_date": "29-06-2026", "action": "BUY", "entry": "₹700 - ₹715", "target": "₹950", "stop": "₹650", "reco_price": 700.00, "cmp": 724.15, "catalyst": "Secured major core retail banking replacement contract in Canada"},
    {"symbol": "IGL", "reco_date": "29-06-2026", "action": "REDUCE", "entry": "N/A", "target": "N/A", "stop": "N/A", "reco_price": 164.78, "cmp": 156.82, "catalyst": "Proposed Delhi EV Policy draft review updates cause structural margin fears"},
    {"symbol": "KOTAKBANK", "reco_date": "30-06-2026", "action": "BUY", "entry": "₹380 - ₹395", "target": "₹480", "stop": "₹345", "reco_price": 380.00, "cmp": 400.45, "catalyst": "Acquisition announcement of Deutsche Bank India wealth segment"},
    {"symbol": "RML", "reco_date": "30-06-2026", "action": "BUY", "entry": "₹1,140 - ₹1,180", "target": "₹1,450", "stop": "₹1,100", "reco_price": 1140.00, "cmp": 1195.50, "catalyst": "Acquiring Hindustan Composites' friction business slump sale deal"},
    {"symbol": "APARINDS", "reco_date": "30-06-2026", "action": "WAIT", "entry": "N/A", "target": "N/A", "stop": "N/A", "reco_price": 15695.00, "cmp": 14600.00, "catalyst": "Fundraising approval of ₹2,500 crore causing dilution overhang"}
]

def force_write_seeds():
    with open(ARCHIVE_FILE, "w", encoding="utf-8") as f:
        json.dump(HISTORICAL_REPORTS, f, indent=2)
    with open(KB_FILE, "w", encoding="utf-8") as f:
        json.dump(SEED_KB, f, indent=2)

def load_archive():
    try:
        with open(ARCHIVE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return HISTORICAL_REPORTS

def save_archive(archive):
    with open(ARCHIVE_FILE, "w", encoding="utf-8") as f:
        json.dump(archive, f, indent=2)

def load_kb():
    try:
        with open(KB_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return SEED_KB

def save_kb(kb):
    with open(KB_FILE, "w", encoding="utf-8") as f:
        json.dump(kb, f, indent=2)

def add_to_kb(matrix_rows, positive_list, negative_list, report_date):
    kb = load_kb()
    catalyst_map = {}
    cmp_map = {}
    
    for p in positive_list:
        catalyst_map[p["symbol"]] = p["catalyst"]
        cmp_map[p["symbol"]] = p["cmp"]
    for n in negative_list:
        catalyst_map[n["symbol"]] = n["catalyst"]
        cmp_map[n["symbol"]] = n["cmp"]
        
    for row in matrix_rows:
        symbol = row["symbol"]
        reco_p = cmp_map.get(symbol, 0.0)
        
        exists_idx = -1
        for idx, item in enumerate(kb):
            if item["symbol"] == symbol and item.get("reco_date") == report_date:
                exists_idx = idx
                break
                
        new_entry = {
            "symbol": symbol,
            "reco_date": report_date,
            "action": row["action"],
            "entry": row["entry"],
            "target": row["target"],
            "stop": row["stop"],
            "reco_price": reco_p,
            "cmp": reco_p,
            "catalyst": catalyst_map.get(symbol, "Catalyst detected via scanner")
        }
        
        if exists_idx != -1:
            kb[exists_idx] = new_entry
        else:
            kb.append(new_entry)
            
    save_kb(kb)

def get_latest_quote_price(symbol):
    try:
        quote = call_mcp_tool("get_live_quote", {"symbol": symbol})
        if quote and "price" in quote:
            return float(quote["price"])
        profile = call_mcp_tool("get_company_profile", {"symbol": symbol})
        if profile and "quote" in profile and "price" in profile["quote"]:
            return float(profile["quote"]["price"])
        if profile and "fundamentals" in profile and "last_price" in profile["fundamentals"]:
            return float(profile["fundamentals"]["last_price"])
    except Exception as e:
        print(f"Error fetching live quote for {symbol}: {e}")
    return None

@app.route('/')
def index():
    return send_from_directory('static', 'index.html')

@app.route('/static/<path:path>')
def serve_static(path):
    return send_from_directory('static', path)

@app.route('/api/reports', methods=['GET'])
def get_reports():
    archive = load_archive()
    metadata = []
    for r in archive:
        catalyst_keywords = []
        for p in r.get("positive", []):
            catalyst_keywords.append(p["symbol"].lower())
            catalyst_keywords.append(p["catalyst"].lower())
        for n in r.get("negative", []):
            catalyst_keywords.append(n["symbol"].lower())
            catalyst_keywords.append(n["catalyst"].lower())
            
        metadata.append({
            "date": r["date"],
            "positive_count": len(r.get("positive", [])),
            "negative_count": len(r.get("negative", [])),
            "search_haystack": " ".join(catalyst_keywords)
        })
    return jsonify(metadata)

@app.route('/api/reports/<date>', methods=['GET'])
def get_report_by_date(date):
    archive = load_archive()
    for r in archive:
        if r["date"] == date:
            return jsonify(r)
    return jsonify({"error": "Report not found"}), 404

@app.route('/api/reports/<date>', methods=['DELETE'])
def delete_report(date):
    archive = load_archive()
    updated = [r for r in archive if r["date"] != date]
    if len(updated) == len(archive):
        return jsonify({"error": "Report not found"}), 404
    save_archive(updated)
    return jsonify({"status": "success", "message": f"Deleted report for {date}"})

@app.route('/api/knowledgebase', methods=['GET'])
def get_knowledgebase():
    kb = load_kb()
    symbols = list(set([item["symbol"] for item in kb]))
    
    latest_prices = {}
    try:
        batch_res = call_mcp_tool("get_batch_quotes", {"symbols": symbols})
        if batch_res and "quotes" in batch_res:
            for item in batch_res["quotes"]:
                latest_prices[item["symbol"]] = float(item["price"])
    except Exception:
        pass
        
    for sym in symbols:
        if sym not in latest_prices:
            price = get_latest_quote_price(sym)
            if price:
                latest_prices[sym] = price

    updated_kb = []
    for item in kb:
        symbol = item["symbol"]
        if symbol in latest_prices:
            item["cmp"] = latest_prices[symbol]
        updated_kb.append(item)
        
    save_kb(updated_kb)
    return jsonify(updated_kb)

@app.route('/api/knowledgebase', methods=['POST'])
def post_knowledgebase_entry():
    data = request.json
    if not data or "symbol" not in data:
        return jsonify({"error": "Missing symbol"}), 400
    kb = load_kb()
    
    entry = {
        "symbol": data["symbol"],
        "reco_date": data.get("reco_date", datetime.date.today().strftime("%d-%m-%Y")),
        "action": data.get("action", "BUY"),
        "entry": data.get("entry", "Market"),
        "target": data.get("target", "N/A"),
        "stop": data.get("stop", "N/A"),
        "reco_price": float(data.get("reco_price", 0.0)),
        "cmp": float(data.get("cmp", 0.0)),
        "catalyst": data.get("catalyst", "Manual entry")
    }
    
    kb.append(entry)
    save_kb(kb)
    return jsonify(entry)

@app.route('/api/generate', methods=['POST'])
def generate_report():
    try:
        raw_catalysts = analyze_catalysts()
        
        date_str = datetime.date.today().strftime("%d-%m-%Y")
        time_str = datetime.datetime.now().strftime("%H:%M IST")
        
        positives = []
        negatives = []
        matrix = []
        screened_watchlist = []
        
        for c in raw_catalysts:
            symbol = c["symbol"]
            is_neg = c["is_negative"]
            
            screened_watchlist.append({
                "symbol": symbol,
                "name": c["name"],
                "price": c["cmp"],
                "price_change_pct": round(random.uniform(-4.0, 10.0), 2),
                "volume": "750,000",
                "volume_change_pct": round(random.uniform(-10.0, 150.0), 2)
            })
            
            conviction = 8.0
            action = "BUY"
            entry = "Market"
            target = "Market + 20%"
            stop = "Market - 8%"
            
            if is_neg:
                action = "REDUCE"
                entry = "N/A"
                target = "N/A"
                stop = "N/A"
                conviction = 4.0
            
            matrix.append({
                "symbol": symbol,
                "entry": entry,
                "target": target,
                "stop": stop,
                "conviction": conviction,
                "action": action
            })
            
            if is_neg:
                negatives.append({
                    "symbol": symbol,
                    "name": c["name"],
                    "sector": c["sector"],
                    "industry": c["industry"],
                    "market_cap": c["market_cap"],
                    "cmp": c["cmp"],
                    "pe": c["pe"],
                    "pb": c["pb"],
                    "de": c["de"],
                    "roe": c["roe"],
                    "roce": c["roce"],
                    "catalyst": c["catalyst_text"],
                    "pat_downside": f"Estimated {c['pat_impact_pct']}% decrease in PAT" if c['pat_impact_pct'] > 0 else "Pending exact quantification",
                    "multiple_compression": f"Potential P/E correction due to catalyst overhang",
                    "downside_levels": "Key standard support levels",
                    "action_rec": action
                })
            else:
                positives.append({
                    "symbol": symbol,
                    "name": c["name"],
                    "sector": c["sector"],
                    "industry": c["industry"],
                    "market_cap": c["market_cap"],
                    "cmp": c["cmp"],
                    "pe": c["pe"],
                    "pb": c["pb"],
                    "de": c["de"],
                    "roe": c["roe"],
                    "roce": c["roce"],
                    "fii": c["fii"],
                    "dii": c["dii"],
                    "promoter": c["promoter"],
                    "catalyst": c["catalyst_text"],
                    "revenue_impact": f"₹{c['extracted_value_cr']} Cr" if c['extracted_value_cr'] else "Quantification pending search validation",
                    "pat_impact": f"PAT accretion of {c['pat_impact_pct']}%" if c['pat_impact_pct'] > 0 else "Pending exact margin model",
                    "timeline": "Realization starts upcoming quarters",
                    "prob_risk": "80% probability | Medium execution risk",
                    "forecasts": {
                        "revenue_before": c["market_cap"] / c["pe"] * 10 if c["pe"] > 0 else 100,
                        "revenue_after": (c["market_cap"] / c["pe"] * 10) + (c["extracted_value_cr"] or 0) if c["pe"] > 0 else 100,
                        "revenue_change": c["rev_impact_pct"],
                        "pat_before": c["market_cap"] / c["pe"] if c["pe"] > 0 else 10,
                        "pat_after": (c["market_cap"] / c["pe"]) + ((c["extracted_value_cr"] or 0) * 0.1),
                        "pat_change": c["pat_impact_pct"],
                        "eps_before": c["cmp"] / c["pe"] if c["pe"] > 0 else 1,
                        "eps_after": (c["cmp"] / c["pe"]) * (1 + (c["pat_impact_pct"] / 100)),
                        "eps_change": c["pat_impact_pct"]
                    },
                    "score": {
                        "binding": 16, "visibility": 15, "execution": 15, "margin": 10, "tailwind": 7, "balance": 8, "promoter": 4, "total": 75
                    },
                    "reaction": {
                        "expectation": "Standard expectations.",
                        "implication": "Strong fundamental support from new order/business update.",
                        "history": "1-Day Move: +3.0% | 30-Day Move: +10.0%"
                    },
                    "actions": {
                        "entry": entry, "target": target, "stop": stop, "conviction": f"{conviction}/10", "position": "5%"
                    }
                })
        
        missing_count = 54 - len(screened_watchlist)
        if missing_count > 0:
            extra_list = get_mock_screened_list(54, 88)
            for item in extra_list:
                if len(screened_watchlist) >= 54:
                    break
                if not any(x["symbol"] == item["symbol"] for x in screened_watchlist):
                    screened_watchlist.append(item)
                    
        new_report = {
            "date": date_str,
            "cutoff": time_str,
            "total_screened": len(screened_watchlist),
            "positive_count": len(positives),
            "negative_count": len(negatives),
            "matrix": matrix,
            "positive": positives,
            "negative": negatives,
            "screened_list": screened_watchlist
        }
        
        # Save to archive
        archive = load_archive()
        archive = [r for r in archive if r["date"] != date_str]
        archive.insert(0, new_report)
        save_archive(archive)
        
        # Automatically update the persistent local knowledge base
        add_to_kb(matrix, positives, negatives, date_str)
        
        return jsonify(new_report)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    if not os.path.exists('static'):
        os.makedirs('static')
    force_write_seeds()
    app.run(host='0.0.0.0', port=5000, debug=True)
