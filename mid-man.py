"""
Streamlit Zerodha-like Demo (NOT Zerodha's source code)

This is a simplified, educational Streamlit app that mimics
basic features of a trading dashboard: watchlist, charts,
mock buy/sell orders, and a persistent portfolio file.

DO NOT use this for real trading. This is for learning & demo only.

Files produced:
 - streamlit_zerodha_clone.py  (this file)
 - requirements.txt (see below)

How to run:
 1. Create a new GitHub repo and add this file.
 2. Create a virtualenv and install requirements:
    pip install -r requirements.txt
 3. Run Streamlit:
    streamlit run streamlit_zerodha_clone.py

requirements.txt contents:
streamlit
yfinance
pandas
matplotlib
requests

Features implemented:
 - Mock login (no auth)
 - Add/remove tickers to a watchlist
 - Fetch live-ish quote & 1y historical data with yfinance
 - Simple matplotlib price chart embedded in Streamlit
 - Place mock BUY/SELL orders that update a local portfolio JSON
 - View portfolio P/L (unrealistic) and order history

Notes:
 - This does NOT connect to Zerodha, Kite API, or any brokerage.
 - For live trading you must use official APIs and comply with regulations.

"""

import streamlit as st
import yfinance as yf
import pandas as pd
import matplotlib.pyplot as plt
import json
import os
from datetime import datetime

PORTFOLIO_FILE = "portfolio.json"

# ---------- Utilities ----------

def load_portfolio():
    if os.path.exists(PORTFOLIO_FILE):
        try:
            with open(PORTFOLIO_FILE, "r") as f:
                return json.load(f)
        except Exception:
            return {"positions": {}, "orders": []}
    return {"positions": {}, "orders": []}


def save_portfolio(p):
    with open(PORTFOLIO_FILE, "w") as f:
        json.dump(p, f, indent=2, default=str)


def fetch_quote(ticker):
    try:
        t = yf.Ticker(ticker)
        info = t.history(period="2d")
        last = None
        change = None
        if not info.empty:
            last = float(info['Close'].iloc[-1])
            prev = float(info['Close'].iloc[-2]) if len(info) > 1 else last
            change = last - prev
        return {"last": last, "change": change}
    except Exception as e:
        return {"last": None, "change": None}


def fetch_history(ticker, period="1y", interval="1d"):
    try:
        return yf.download(ticker, period=period, interval=interval, progress=False)
    except Exception:
        return pd.DataFrame()


def place_order(portfolio, ticker, side, qty, price):
    """Place a mock order: updates positions and appends to order history."""
    timestamp = datetime.utcnow().isoformat() + 'Z'
    order = {"timestamp": timestamp, "ticker": ticker.upper(), "side": side, "qty": qty, "price": price}

    positions = portfolio.setdefault("positions", {})
    pos = positions.get(ticker.upper(), {"qty": 0, "avg_price": 0.0})

    if side == "BUY":
        total_cost = pos['avg_price'] * pos['qty'] + price * qty
        new_qty = pos['qty'] + qty
        pos['qty'] = new_qty
        pos['avg_price'] = (total_cost / new_qty) if new_qty > 0 else 0.0
    else:  # SELL
        # naive: allow short selling
        new_qty = pos['qty'] - qty
        pos['qty'] = new_qty
        # keep avg_price unchanged for simplicity

    positions[ticker.upper()] = pos
    portfolio.setdefault("orders", []).append(order)
    save_portfolio(portfolio)
    return order

# ---------- Streamlit UI ----------

st.set_page_config(page_title="Zerodha-like Demo", layout="wide")

st.title("Zerodha-like Trading Dashboard — Demo")
st.markdown("**Note:** This is a demo app for learning. It is *not* Zerodha's code and does not place real trades.")

# Mock login
with st.sidebar:
    st.header("Account")
    username = st.text_input("Username", value=st.session_state.get('username', 'demo_user'))
    if st.button("Login / Use Demo Account"):
        st.session_state['username'] = username
        st.success(f"Signed in as {username}")

# Load portfolio
portfolio = st.session_state.get('portfolio') or load_portfolio()
st.session_state['portfolio'] = portfolio

# Watchlist management
with st.sidebar.expander("Watchlist"):
    if 'watchlist' not in st.session_state:
        st.session_state['watchlist'] = ["AAPL", "TSLA", "NIFTY50"]

    new_ticker = st.text_input("Add ticker (e.g. AAPL, TCS.NS)")
    if st.button("Add to watchlist") and new_ticker:
        t = new_ticker.strip().upper()
        if t not in st.session_state['watchlist']:
            st.session_state['watchlist'].append(t)
            st.success(f"Added {t}")
    for t in st.session_state['watchlist']:
        col1, col2 = st.columns([3,1])
        with col1:
            q = fetch_quote(t)
            st.markdown(f"**{t}** — {q['last']} ({q['change']})")
        with col2:
            if st.button("Remove", key=f"rm_{t}"):
                st.session_state['watchlist'].remove(t)
                st.experimental_rerun()

# Main layout
col_left, col_right = st.columns([2,1])

with col_left:
    st.subheader("Market Chart")
    ticker = st.selectbox("Select ticker", options=st.session_state['watchlist'])
    hist = fetch_history(ticker, period="1y")
    if hist.empty:
        st.warning("No data available for this ticker.")
    else:
        fig, ax = plt.subplots(figsize=(10,4))
        ax.plot(hist.index, hist['Close'])
        ax.set_title(f"{ticker} — Close Price (1y)")
        ax.set_xlabel("Date")
        ax.set_ylabel("Price")
        st.pyplot(fig)

    st.markdown("---")
    st.subheader("Place Order (Mock)")
    order_col1, order_col2 = st.columns(2)
    with order_col1:
        side = st.radio("Side", options=["BUY", "SELL"], horizontal=True)
        qty = st.number_input("Quantity", min_value=1, value=1, step=1)
    with order_col2:
        price_input = st.number_input("Price (use market last price if blank)", value=0.0, format="%.2f")

    q = fetch_quote(ticker)
    market_price = q['last'] or 0.0
    final_price = price_input if price_input > 0 else market_price

    if st.button("Place Order"):
        if final_price == 0.0:
            st.error("Cannot place order: price unavailable.")
        else:
            order = place_order(portfolio, ticker, side, int(qty), float(final_price))
            st.success(f"Order placed: {order}")

with col_right:
    st.subheader("Portfolio")
    positions = portfolio.get('positions', {})
    if not positions:
        st.info("No positions yet — place a mock BUY order to see positions appear.")
    else:
        rows = []
        for tk, p in positions.items():
            quote = fetch_quote(tk)
            last = quote['last'] or 0.0
            qty = p.get('qty', 0)
            avg = p.get('avg_price', 0.0)
            market_value = last * qty
            cost = avg * qty
            pl = market_value - cost
            rows.append({"Ticker": tk, "Qty": qty, "Avg Price": round(avg,2), "Last": last, "Mkt Value": round(market_value,2), "Cost": round(cost,2), "P/L": round(pl,2)})
        df = pd.DataFrame(rows)
        st.dataframe(df)

    st.markdown("---")
    st.subheader("Order History")
    orders = portfolio.get('orders', [])[::-1]
    if not orders:
        st.write("(no orders placed yet)")
    else:
        st.table(pd.DataFrame(orders))

# Small utilities
st.sidebar.markdown("---")
if st.sidebar.button("Save portfolio now"):
    save_portfolio(portfolio)
    st.sidebar.success("Saved")

if st.sidebar.button("Reset demo portfolio"):
    if os.path.exists(PORTFOLIO_FILE):
        os.remove(PORTFOLIO_FILE)
    st.session_state['portfolio'] = {"positions": {}, "orders": []}
    st.sidebar.success("Reset done. Reloading...")
    st.experimental_rerun()

# Footer
st.markdown("---")
st.caption("This demo uses yfinance to fetch market data. For real brokerage integration, use official APIs and follow security best practices.")
