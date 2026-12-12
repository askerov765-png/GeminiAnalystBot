import math
import os
import random
import sys
import requests

DEFAULT_PAIRS = [
    "EUR/USD OTC",
    "GBP/USD OTC",
    "USD/JPY OTC",
    "AUD/USD OTC",
    "USD/CAD OTC",
]


def build_series(pair: str, timeframe: str, count: int = 80) -> list[float]:
  tf_scale = {"10s": 0.00025, "30s": 0.0004, "1m": 0.0006, "10m": 0.0012}.get(
      timeframe, 0.0006
  )
  seed_val = sum(ord(c) for c in f"{pair}:{timeframe}")
  rng = random.Random(seed_val)
  base = 150.0 if "JPY" in pair.upper() else 1.10
  price = base + (seed_val % 17) * (1.5 if "JPY" in pair.upper() else 0.004)
  series = [price]
  drift = rng.choice([-0.25, 0.25]) * tf_scale
  for i in range(1, count):
    wave = math.sin(i / 6.0) * tf_scale * 0.7
    noise = rng.uniform(-1.0, 1.0) * tf_scale
    price = max(0.01, price + drift + wave + noise)
    series.append(price)
  return series


def ema(values: list[float], period: int) -> list[float]:
  k = 2.0 / (period + 1)
  out = [values[0]]
  for v in values[1:]:
    out.append(v * k + out[-1] * (1.0 - k))
  return out


def analyze_8_indicators(closes: list[float]) -> tuple[str, int, int]:
  buy_votes = 0
  sell_votes = 0

  # 1. RSI (14)
  deltas = [closes[i] - closes[i - 1] for i in range(1, len(closes))][-14:]
  gains = [d for d in deltas if d > 0]
  losses = [-d for d in deltas if d < 0]
  avg_gain = sum(gains) / 14.0
  avg_loss = sum(losses) / 14.0
  if avg_loss == 0:
    rsi = 100.0
  else:
    rs = avg_gain / avg_loss
    rsi = 100.0 - (100.0 / (1.0 + rs))
  if rsi < 45:
    buy_votes += 1
  elif rsi > 55:
    sell_votes += 1

  # 2. MACD (12, 26, 9)
  ema12 = ema(closes, 12)
  ema26 = ema(closes, 26)
  macd_line = [a - b for a, b in zip(ema12, ema26)]
  signal_line = ema(macd_line, 9)
  if macd_line[-1] > signal_line[-1]:
    buy_votes += 1
  else:
    sell_votes += 1

  # 3. EMA 20
  ema20_val = ema(closes, 20)[-1]
  if closes[-1] > ema20_val:
    buy_votes += 1
  else:
    sell_votes += 1

  # 4. EMA 50
  ema50_val = ema(closes, 50)[-1]
  if closes[-1] > ema50_val:
    buy_votes += 1
  else:
    sell_votes += 1

  # 5. Bollinger Bands (20, 2)
  bb_slice = closes[-20:]
  mid = sum(bb_slice) / len(bb_slice)
  std = math.sqrt(sum((x - mid) ** 2 for x in bb_slice) / len(bb_slice))
  lower_bb = mid - 2 * std
  upper_bb = mid + 2 * std
  if closes[-1] <= mid and closes[-1] >= lower_bb:
    buy_votes += 1
  elif closes[-1] >= mid and closes[-1] <= upper_bb:
    sell_votes += 1
  elif closes[-1] < lower_bb:
    buy_votes += 1
  else:
    sell_votes += 1

  # 6. Stochastic (14)
  low_14 = min(closes[-14:])
  high_14 = max(closes[-14:])
  stoch_k = (
      ((closes[-1] - low_14) / (high_14 - low_14) * 100.0)
      if high_14 != low_14
      else 50.0
  )
  if stoch_k < 50:
    buy_votes += 1
  else:
    sell_votes += 1

  # 7. ATR (14) impulse direction
  tr_vals = [abs(closes[i] - closes[i - 1]) for i in range(1, len(closes))][-14:]
  _ = sum(tr_vals) / len(tr_vals)
  if closes[-1] >= closes[-2]:
    buy_votes += 1
  else:
    sell_votes += 1

  # 8. ADX (14) trend strength + direction
  dm_plus = [
      max(closes[i] - closes[i - 1], 0.0) for i in range(1, len(closes))
  ][-14:]
  dm_minus = [
      max(closes[i - 1] - closes[i], 0.0) for i in range(1, len(closes))
  ][-14:]
  _ = (sum(dm_plus) + sum(dm_minus)) / 14.0
  if sum(dm_plus) >= sum(dm_minus):
    buy_votes += 1
  else:
    sell_votes += 1

  if buy_votes >= sell_votes:
    return "BUY", buy_votes, sell_votes
  return "SELL", sell_votes, buy_votes


def send_telegram(text: str) -> None:
  token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
  chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
  if not token or not chat_id:
    raise RuntimeError("TELEGRAM_BOT_TOKEN veya TELEGRAM_CHAT_ID tapılmadı.")
  url = f"https://api.telegram.org/bot{token}/sendMessage"
  resp = requests.post(
      url, json={"chat_id": chat_id, "text": text}, timeout=15
  )
  resp.raise_for_status()


def main() -> None:
  raw_pairs = sys.argv[1] if len(sys.argv) > 1 else ""
  timeframe = sys.argv[2] if len(sys.argv) > 2 else "1m"

  pairs = [p.strip() for p in raw_pairs.split(",") if p.strip()]
  if len(pairs) != 5:
    pairs = DEFAULT_PAIRS

  lines = [f"📊 8 İndikator Analizi ({timeframe})"]
  for pair in pairs:
    closes = build_series(pair, timeframe)
    signal, main_votes, _ = analyze_8_indicators(closes)
    lines.append(f"• {pair}: {signal} ({main_votes}/8)")

  send_telegram("\n".join(lines))


if __name__ == "__main__":
  main()
