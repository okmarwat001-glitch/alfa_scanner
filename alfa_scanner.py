import streamlit as st
import ccxt
import pandas as pd
import requests
import time
from datetime import datetime

# Mobile Layout Setup
st.set_page_config(page_title="Alpha Telegram Scanner", layout="centered")

st.title("🚀 Real-Time Alpha Telegram Scanner")
st.caption("Binance Spot • Built-in Pandas (No Numba Error)")

# --- CONFIGURATION ---
TELEGRAM_TOKEN = "YOUR_BOT_TOKEN_HERE"   # Apna token lagayein
TELEGRAM_CHAT_ID = "YOUR_CHAT_ID_HERE"   # Apni chat id lagayein
# ---------------------

tf_choice = st.selectbox("Timeframe Select Krein", ["5m", "15m", "1h", "4h"], index=1)
top_n = st.number_input("Top Volume Coins (Alfa)", min_value=10, max_value=100, value=30)

exchange = ccxt.binance({'enableRateLimit': True})

if 'sent_alerts' not in st.session_state:
    st.session_state.sent_alerts = set()

def send_telegram_message(message):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "Markdown"}
    try:
        requests.post(url, json=payload)
    except Exception as e:
        print(f"Telegram Send Error: {e}")

def get_alpha_coins(limit_coins):
    try:
        tickers = exchange.fetch_tickers()
        usdt_pairs = []
        for symbol, data in tickers.items():
            if symbol.endswith('/USDT') and 'UP/' not in symbol and 'DOWN/' not in symbol:
                volume = data.get('quoteVolume', 0)
                if volume > 0:
                    usdt_pairs.append({'symbol': symbol, 'volume': volume})
        df_pairs = pd.DataFrame(usdt_pairs)
        return df_pairs.sort_values(by='volume', ascending=False).head(limit_coins)['symbol'].tolist()
    except Exception:
        return []

def scan_symbol(symbol, timeframe):
    try:
        klines = exchange.fetch_ohlcv(symbol, timeframe, limit=100)
        if len(klines) < 60: return None
        
        df = pd.DataFrame(klines, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
        
        # Pure Pandas Native EMA Calculation (Bypassing pandas_ta & Numba)
        df['ema12'] = df['close'].ewm(span=12, adjust=False).mean()
        df['ema53'] = df['close'].ewm(span=53, adjust=False).mean()
        
        # Recent 20-candle High (Excluding current live candle)
        df['recent_high'] = df['high'].shift(1).rolling(window=20).max()
        
        last = df.iloc[-1]
        
        is_breakout = last['close'] > last['recent_high']
        is_trend_bullish = last['ema12'] > last['ema53']
        is_bullish_candle = last['close'] > last['open']
        
        if is_breakout and is_trend_bullish and is_bullish_candle:
            return {"Symbol": symbol, "Price": last['close'], "High": last['recent_high'], "Time": last['timestamp']}
    except Exception as e:
        return None
    return None

# Execution Mode
mode = st.radio("Scanner Mode", ["Manual Scan", "🔄 Run Auto-Pilot (Every 5 Mins)"])

if mode == "Manual Scan":
    if st.button("🚀 Scan Market Now"):
        with st.spinner("Scanning..."):
            symbols = get_alpha_coins(top_n)
            found = False
            for sym in symbols:
                res = scan_symbol(sym, tf_choice)
                if res:
                    st.success(f"🟢 {res['Symbol']} - Breakout at {res['Price']}")
                    found = True
            if not found:
                st.info("Koi breakout setup nahi mila.")
                    
elif mode == "🔄 Run Auto-Pilot (Every 5 Mins)":
    st.warning("Auto-Pilot active hy. Is tab ko browser mai open chor dein.")
    run_scanner = st.checkbox("Start Automation Loop", value=False)
    placeholder = st.empty()
    
    while run_scanner:
        current_time = datetime.now().strftime('%H:%M:%S')
        placeholder.info(f"🔄 Scanning Market... Last updated: {current_time}")
        
        symbols = get_alpha_coins(top_n)
        for sym in symbols:
            res = scan_symbol(sym, tf_choice)
            if res:
                alert_key = f"{res['Symbol']}_{res['Time']}_{tf_choice}"
                
                if alert_key not in st.session_state.sent_alerts:
                    msg = (f"🔥 *ALFA COIN BREAKOUT* 🔥\n\n"
                           f"🪙 *Coin:* {res['Symbol'].split('/')[0]}\n"
                           f"📊 *Timeframe:* {tf_choice}\n"
                           f"💰 *Current Price:* {res['Price']:.4f} USDT\n"
                           f"📈 *Broken High:* {res['High']:.4f} USDT\n\n"
                           f"⚡ _Check Structure for 5-10% Scalp Entry!_")
                    
                    send_telegram_message(msg)
                    st.session_state.sent_alerts.add(alert_key)
                    st.write(f"📢 Alert sent for {res['Symbol']} at {current_time}")
        
        placeholder.success(f"💤 Sleeping for 5 minutes... Next scan in 5 mins.")
        time.sleep(300)