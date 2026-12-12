import json
import math
import os
import urllib.parse
import urllib.request

PAIRS = [
    {"label": "EUR/USD OTC", "symbol": "EURUSD=X", "base": 1.0850, "step": 0.0004},
    {"label": "GBP/USD OTC", "symbol": "GBPUSD=X", "base": 1.2720, "step": 0.0005},
    {"label": "USD/JPY OTC", "symbol": "USDJPY=X", "base": 154.20, "step": 0.06},
    {"label": "AUD/USD OTC", "symbol": "AUDUSD=X", "base": 0.6580, "step": 0.0004},
    {"label": "USD/CAD OTC", "symbol": "USDCAD=X", "base": 1.3890, "step": 0.0005},
]


def fallback_series(pair: dict, count: int = 80):
    price = pair["base"]
    closes, highs, lows = [], [], []
    for i in range(count):
        wave = math.sin(i * 0.28) * pair["step"] * 2.5
        drift = math.cos(i * 0.15) * pair["step"] * 1.1
        price = max(0.0001, price + wave + drift)
        wick = abs(math.cos(i * 0.5)) * pair["step"] * 1.4 + pair["step"] * 0.2
        closes.append(price)
        highs.append(price + wick)
        lows.append(max(0.0001, price - wick))
    return closes, highs, lows, "Ehtiyat Seriya"


def fetch_series(pair: dict):
    symbol = urllib.parse.quote(pair["symbol"])
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=1d&interval=1m"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        quote = data["chart"]["result"][0]["indicators"]["quote"][0]
        raw_c = quote.get("close") or []
        raw_h = quote.get("high") or []
        raw_l = quote.get("low") or []
        closes, highs, lows = [], [], []
        for c, h, l in zip(raw_c, raw_h, raw_l):
            if isinstance(c, (int, float)) and not math.isnan(c):
                closes.append(float(c))
                highs.append(float(h) if isinstance(h, (int, float)) and not math.isnan(h) else float(c))
                lows.append(float(l) if isinstance(l, (int, float)) and not math.isnan(l) else float(c))
        if len(closes) >= 30:
            return closes[-80:], highs[-80:], lows[-80:], "Real Bazar"
    except Exception:
        pass
    return fallback_series(pair)


def ema(values, period: int):
    k = 2.0 / (period + 1.0)
    val = values[0]
    out = [val]
    for x in values[1:]:
        val = x * k + val * (1.0 - k)
        out.append(val)
    return out


def rsi(closes, period: int = 14) -> float:
    gains = 0.0
    losses = 0.0
    for i in range(len(closes) - period, len(closes)):
        diff = closes[i] - closes[i - 1]
        if diff >= 0:
            gains += diff
        else:
            losses += abs(diff)
    avg_gain = gains / period
    avg_loss = losses / period
    if avg_loss == 0:
        return 70.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def macd_hist(closes) -> float:
    ema12 = ema(closes, 12)
    ema26 = ema(closes, 26)
    macd_line = [a - b for a, b in zip(ema12, ema26)]
    signal_line = ema(macd_line, 9)
    return macd_line[-1] - signal_line[-1]


def bollinger_mid(closes, period: int = 20) -> float:
    s = closes[-period:]
    return sum(s) / len(s)


def stochastic_k(closes, highs, lows, period: int = 14) -> float:
    highest = max(highs[-period:])
    lowest = min(lows[-period:])
    if highest == lowest:
        return 50.0
    return ((closes[-1] - lowest) / (highest - lowest)) * 100.0


def atr(closes, highs, lows, period: int = 14) -> float:
    trs = []
    for i in range(1, len(closes)):
        tr = max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1]))
        trs.append(tr)
    s = trs[-period:]
    return sum(s) / len(s)


def adx(closes, highs, lows, period: int = 14) -> float:
    plus_dm = 0.0
    minus_dm = 0.0
    tr_sum = 0.0
    for i in range(len(closes) - period, len(closes)):
        up = highs[i] - highs[i - 1]
        down = lows[i - 1] - lows[i]
        plus_dm += up if (up > down and up > 0) else 0.0
        minus_dm += down if (down > up and down > 0) else 0.0
        tr = max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1]))
        tr_sum += tr if tr > 0 else 1e-6
    pdi = (plus_dm / tr_sum) * 100.0
    mdi = (minus_dm / tr_sum) * 100.0
    denom = pdi + mdi if (pdi + mdi) != 0 else 1.0
    return min(100.0, (abs(pdi - mdi) / denom) * 100.0)


def analyze_pair(pair: dict, timeframe: str = "1m") -> str:
    closes, highs, lows, source = fetch_series(pair)
    price = closes[-1]
    dec = 3 if price > 10 else 5

    r = rsi(closes, 14)
    m_hist = macd_hist(closes)
    e20 = ema(closes, 20)[-1]
    e50 = ema(closes, 50)[-1]
    bb_mid = bollinger_mid(closes, 20)
    st_k = stochastic_k(closes, highs, lows, 14)
    a_val = atr(closes, highs, lows, 14)
    d_val = adx(closes, highs, lows, 14)

    votes = [
        "BUY" if (r < 35 or (35 <= r <= 65 and r >= 50)) else "SELL",
        "BUY" if m_hist >= 0 else "SELL",
        "BUY" if price >= e20 else "SELL",
        "BUY" if price >= e50 else "SELL",
        "BUY" if price >= bb_mid else "SELL",
        "BUY" if (st_k < 25 or (25 <= st_k <= 75 and st_k >= 50)) else "SELL",
        "BUY" if closes[-1] >= closes[-2] else "SELL",
        "BUY" if e20 >= e50 else "SELL",
    ]

    buy_cnt = votes.count("BUY")
    sell_cnt = votes.count("SELL")
    decision = "BUY" if buy_cnt >= sell_cnt else "SELL"

    lines = [
        f"📊 *{pair['label']}* ({timeframe}) — *{decision}* ({buy_cnt}/8 BUY)",
        f"Qiymət: `{price:.{dec}f}` | Mənbə: _{source}_",
        f"• RSI: `{r:.1f}` | MACD Hist: `{m_hist:+.{dec}f}`",
        f"• EMA20: `{e20:.{dec}f}` | EMA50: `{e50:.{dec}f}`",
        f"• BB Orta: `{bb_mid:.{dec}f}` | Stoch: `{st_k:.1f}%`",
        f"• ATR: `{a_val:.{dec}f}` | ADX: `{d_val:.1f}`",
    ]
    return "\n".join(lines)


def send_telegram_message(text: str):
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("TELEGRAM_BOT_TOKEN və ya TELEGRAM_CHAT_ID təyin olunmayıb; yalnız konsola yazıldı.")
        print(text)
        return

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = json.dumps({
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "Markdown"
    }).encode("utf-8")

    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        resp.read()


def main():
    timeframe = os.getenv("TIMEFRAME", "1m").strip() or "1m"
    reports = [analyze_pair(p, timeframe) for p in PAIRS]
    final_msg = "🤖 *OTC 8-İndikator Analiz Hesabatı*\n\n" + "\n\n".join(reports)
    send_telegram_message(final_msg)


if __name__ == "__main__":
    main()
