from flask import Flask, render_template, request, jsonify
import pandas as pd
import yfinance as yf

app = Flask(__name__, template_folder=".")

def check_live_alert_status(ticker_symbol):
    try:
        ticker = yf.Ticker(ticker_symbol)
        df = ticker.history(period="10d")
        if df.empty or len(df) < 6:
            return False
        
        df = df[["Close"]].copy()
        price_now = df.iloc[-1]["Close"]
        price_5d_ago = df.iloc[-6]["Close"]
        
        return_5d = (price_now - price_5d_ago) / price_5d_ago
        return bool(return_5d <= -0.03)
    except:
        return False

def get_live_ticker_card_data(ticker_symbol):
    try:
        ticker = yf.Ticker(ticker_symbol)
        info = ticker.info or {}
        
        current_price = info.get("regularMarketPrice") or info.get("currentPrice") or info.get("previousClose") or 0.0
        prev_close = info.get("regularMarketPreviousClose") or info.get("previousClose") or current_price
        
        daily_diff = current_price - prev_close
        daily_pct = (daily_diff / prev_close) * 100 if prev_close else 0.0
        
        post_market_price = info.get("postMarketPrice") or current_price
        post_diff = post_market_price - current_price
        post_pct = (post_diff / current_price) * 100 if current_price else 0.0

        mkt_cap_raw = info.get("marketCap")
        if mkt_cap_raw and mkt_cap_raw >= 1e12:
            mkt_cap_str = f"{mkt_cap_raw / 1e12:.2f}T"
        elif mkt_cap_raw and mkt_cap_raw >= 1e9:
            mkt_cap_str = f"{mkt_cap_raw / 1e9:.2f}B"
        else:
            mkt_cap_str = f"{mkt_cap_raw:,}" if mkt_cap_raw else "N/A"

        pe_raw = info.get("trailingPE")
        pe_str = f"{round(pe_raw, 2)}" if pe_raw else "N/A"

        div_yield_raw = info.get("dividendYield")
        div_str = f"{div_yield_raw * 100:.2f}%" if div_yield_raw else "0.00%"
        
        q_div_raw = info.get("lastDividendValue")
        q_div_str = f"{round(q_div_raw, 2)}" if q_div_raw else "0.0"

        return {
            "price": round(current_price, 2),
            "diff": round(daily_diff, 2),
            "pct": round(daily_pct, 2),
            "prev_close": round(prev_close, 2),
            "after_hours": round(post_market_price, 2),
            "ah_diff": round(post_diff, 2),
            "ah_pct": round(post_pct, 2),
            "open": round(info.get("regularMarketOpen") or current_price, 2),
            "high": round(info.get("regularMarketDayHigh") or current_price, 2),
            "low": round(info.get("regularMarketDayLow") or current_price, 2),
            "mkt_cap": mkt_cap_str,
            "pe_ratio": pe_str,
            "high_52wk": round(info.get("fiftyTwoWeekHigh") or current_price, 2),
            "low_52wk": round(info.get("fiftyTwoWeekLow") or current_price, 2),
            "dividend": div_str,
            "q_div": q_div_str
        }
    except Exception as e:
        print(f"Error fetching metadata card: {e}")
        return None

def get_all_combined_metrics(ticker_symbol):
    ticker = yf.Ticker(ticker_symbol)
    df = ticker.history(period="5y")

    if df.empty:
        return {
            "avg_1w": "0.00%", "avg_3m": "0.00%", 
            "avg_days_3pct": "0.0", "avg_days_10pct": "0.0", 
            "live_alert": None, "events": []
        }

    df = df[["Close"]].copy()
    df["Price_5d_Ago"] = df["Close"].shift(5)
    df["Return_5d"] = (df["Close"] - df["Price_5d_Ago"]) / df["Price_5d_Ago"]

    latest_row = df.iloc[-1]
    latest_return_5d = latest_row["Return_5d"]
    
    live_alert = None
    if latest_return_5d <= -0.03:
        live_alert = {
            "drop_pct": round(abs(latest_return_5d * 100), 2),
            "current_price": round(latest_row["Close"], 2),
            "past_price": round(latest_row["Price_5d_Ago"], 2)
        }

    events_list = []
    all_1w_returns = []
    all_3m_returns = []
    days_to_recover_3pct = []
    days_to_recover_10pct = []

    i = 5
    while i < len(df):
        return_5d = df.iloc[i]["Return_5d"]
        trigger_type = None
        if return_5d <= -0.10:
            trigger_type = "10% Deep Drop"
        elif return_5d <= -0.03:
            trigger_type = "3% Short Drop"

        if trigger_type:
            trigger_date = df.index[i]
            price_at_trigger = df.iloc[i]["Close"]

            price_1w, return_1w = 0.0, 0.0
            if i + 5 < len(df):
                price_1w = df.iloc[i + 5]["Close"]
                return_1w = ((price_1w - price_at_trigger) / price_at_trigger) * 100
                if trigger_type == "3% Short Drop":
                    all_1w_returns.append(return_1w)

            price_3m, return_3m = 0.0, 0.0
            if i + 63 < len(df):
                price_3m = df.iloc[i + 63]["Close"]
                return_3m = ((price_3m - price_at_trigger) / price_at_trigger) * 100
                if trigger_type == "10% Deep Drop":
                    all_3m_returns.append(return_3m)

            future_df = df.iloc[i:]
            post_crash_low = price_at_trigger
            recovery_idx = None

            for future_counter, (future_date, row) in enumerate(future_df.iterrows()):
                current_future_price = row["Close"]
                if current_future_price < post_crash_low:
                    post_crash_low = current_future_price
                if future_counter > 0 and current_future_price >= price_at_trigger:
                    recovery_idx = future_counter
                    break

            return_from_low = (((price_at_trigger - post_crash_low) / post_crash_low) * 100)

            days_label = "Never"
            if recovery_idx is not None:
                days_label = f"{recovery_idx} Days"
                if trigger_type == "3% Short Drop":
                    days_to_recover_3pct.append(recovery_idx)
                else:
                    days_to_recover_10pct.append(recovery_idx)

            events_list.append({
                "date": trigger_date.strftime("%Y-%m-%d"),
                "type": trigger_type,
                "startPrice": round(price_at_trigger, 2),
                "price1w": round(price_1w, 2) if price_1w else "N/A",
                "change1w": round(return_1w, 2) if price_1w else 0.0,
                "price3m": round(price_3m, 2) if price_3m else "N/A",
                "change3m": round(return_3m, 2) if price_3m else 0.0,
                "postLow": round(post_crash_low, 2),
                "returnFromLow": round(return_from_low, 2),
                "daysToRecover": days_label
            })
            i += 5
            continue
        i += 1

    events_list = sorted(events_list, key=lambda x: x["date"], reverse=True)

    avg_1w = sum(all_1w_returns) / len(all_1w_returns) if all_1w_returns else 0.0
    avg_3m = sum(all_3m_returns) / len(all_3m_returns) if all_3m_returns else 0.0
    avg_3pct = sum(days_to_recover_3pct) / len(days_to_recover_3pct) if days_to_recover_3pct else 0.0
    avg_10pct = sum(days_to_recover_10pct) / len(days_to_recover_10pct) if days_to_recover_10pct else 0.0

    return {
        "avg_1w": f"{'+' if avg_1w >= 0 else ''}{avg_1w:.2f}%",
        "avg_3m": f"{'+' if avg_3m >= 0 else ''}{avg_3m:.2f}%",
        "avg_days_3pct": f"{avg_3pct:.1f} Days",
        "avg_days_10pct": f"{avg_10pct:.1f} Days",
        "live_alert": live_alert,
        "events": events_list
    }

@app.route("/")
def index():
    selected_ticker = request.args.get("ticker", "SPY")
    stock_analysis = get_all_combined_metrics(selected_ticker)
    card_data = get_live_ticker_card_data(selected_ticker)
    return render_template(
        "index.html",
        ticker=selected_ticker,
        avg_1w=stock_analysis["avg_1w"],
        avg_3m=stock_analysis["avg_3m"],
        avg_days_3pct=stock_analysis["avg_days_3pct"],
        avg_days_10pct=stock_analysis["avg_days_10pct"],
        live_alert=stock_analysis["live_alert"],
        events=stock_analysis["events"],
        card=card_data
    )

@app.route("/api/alerts")
def api_alerts():
    tickers = ["SPY", "AAPL", "TSLA", "NVDA"]
    alert_states = {t: check_live_alert_status(t) for t in tickers}
    return jsonify(alert_states)

if __name__ == "__main__":
    app.run(debug=True)