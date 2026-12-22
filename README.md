# Stock Drop and Recovery Analyzer

A Flask app that looks at how a stock has recovered after past 5-day drops.

## What it does

- Covers SPY, AAPL, TSLA and NVDA.
- Finds 5-day drops of 3% or more and 10% or more in five years of prices.
- Shows average returns one week and three months later, and the average days to recover.
- Warns you when a stock is down 3% or more over the last five trading days.

## Built with

Python, Flask, pandas and yfinance.

## Run it yourself

You need Python 3.

```bash
git clone https://github.com/APullela/StockTracker.git
cd StockTracker
pip install flask pandas yfinance
python app.py
```

Then open http://localhost:5000.

## Notes

This app needs a Python server, so there is no hosted demo. Prices come from Yahoo Finance through yfinance. This is a learning project and not financial advice.
