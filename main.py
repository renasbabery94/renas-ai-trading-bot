
import os
import requests
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
)

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
SYMBOL = "BTCUSDT"
INTERVAL = "15m"
CHAT_IDS = set()


def market_data():
    url = "https://api.mexc.com/api/v3/klines"
    response = requests.get(
        url,
        params={"symbol": SYMBOL, "interval": INTERVAL, "limit": 100},
        timeout=15,
    )
    response.raise_for_status()
    return response.json()


def ema(values, period):
    alpha = 2 / (period + 1)
    result = values[0]
    for value in values[1:]:
        result = alpha * value + (1 - alpha) * result
    return result


def analyze():
    candles = market_data()
    closes = [float(c[4]) for c in candles]
    highs = [float(c[2]) for c in candles]
    lows = [float(c[3]) for c in candles]

    price = closes[-1]
    ema20 = ema(closes[-60:], 20)
    ema50 = ema(closes[-80:], 50)

    changes = [
        closes[i] - closes[i - 1]
        for i in range(1, len(closes))
    ]
    gains = [max(x, 0) for x in changes[-14:]]
    losses = [max(-x, 0) for x in changes[-14:]]

    avg_gain = sum(gains) / 14
    avg_loss = sum(losses) / 14

    if avg_loss == 0:
        rsi = 100
    else:
        rsi = 100 - (100 / (1 + avg_gain / avg_loss))

    ranges = [
        max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1]),
        )
        for i in range(1, len(candles))
    ]
    atr = sum(ranges[-14:]) / 14

    if ema20 > ema50 and 50 <= rsi <= 68:
        signal = "BUY"
        stop = price - 1.5 * atr
        risk = price - stop
    elif ema20 < ema50 or rsi > 75:
        signal = "SELL"
        stop = price + 1.5 * atr
        risk = stop - price
    else:
        signal = "WAIT"
        stop = price - 1.5 * atr
        risk = 1.5 * atr

    if signal == "BUY":
        tp1 = price + risk
        tp2 = price + 2 * risk
        tp3 = price + 3 * risk
    else:
        tp1 = price - risk
        tp2 = price - 2 * risk
        tp3 = price - 3 * risk

    return (
        f"BTC/USDT — {INTERVAL}\n\n"
        f"Signal: {signal}\n"
        f"Entry: ${price:,.2f}\n"
        f"Stop Loss: ${stop:,.2f}\n"
        f"TP1: ${tp1:,.2f}\n"
        f"TP2: ${tp2:,.2f}\n"
        f"TP3: ${tp3:,.2f}\n\n"
        f"RSI: {rsi:.1f}\n"
        f"EMA20: ${ema20:,.2f}\n"
        f"EMA50: ${ema50:,.2f}\n\n"
        "Paper Trading Only — No live orders."
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    CHAT_IDS.add(update.effective_chat.id)
    await update.message.reply_text(
        "Renas AI Trading Bot is active.\n"
        "Commands:\n"
        "/price - Current BTC price\n"
        "/analyze - Analyze BTC market\n"
        "/status - Bot status"
    )


async def price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        data = requests.get(
            "https://api.mexc.com/api/v3/ticker/price",
            params={"symbol": SYMBOL},
            timeout=15,
        ).json()
        await update.message.reply_text(
            f"BTC/USDT: ${float(data['price']):,.2f}"
        )
    except Exception:
        await update.message.reply_text("Price unavailable. Try again.")


async def analyze_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    try:
        result = await __import__("asyncio").to_thread(analyze)
        await update.message.reply_text(result)
    except Exception as error:
        await update.message.reply_text(
            f"Analysis error: {str(error)[:200]}"
        )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Bot: Online\n"
        "Market: BTC/USDT\n"
        "Exchange: MEXC Spot\n"
        "Mode: Paper Trading\n"
        "Live trading: Disabled"
    )


async def scheduled_analysis(context: ContextTypes.DEFAULT_TYPE):
    try:
        result = await __import__("asyncio").to_thread(analyze)
        for chat_id in list(CHAT_IDS):
            await context.bot.send_message(chat_id, result)
    except Exception:
        pass


def main():
    if not TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is missing")

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("price", price))
    app.add_handler(CommandHandler("analyze", analyze_command))
    app.add_handler(CommandHandler("status", status))

    app.job_queue.run_repeating(
        scheduled_analysis,
        interval=300,
        first=30,
    )

    app.run_polling()


if __name__ == "__main__":
    main()

