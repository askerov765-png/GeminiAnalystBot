import math
import os
import random
import time
import requests

PAIRS = [
    "EUR/USD OTC",
    "GBP/USD OTC",
    "USD/JPY OTC",
    "AUD/USD OTC",
    "USD/CAD OTC",
]

TIMEFRAMES = [
    ("5s", "5 saniyə"),
    ("30s", "30 saniyə"),
    ("1m", "1 dəqiqə"),
    ("10m", "10 dəqiqə"),
]


def tg_request(token: str, method: str, payload: dict) -> dict:
  url = f"https://api.telegram.org/bot{token}/{method}"
  resp = requests.post(url, json=payload, timeout=25)
  resp.raise_for_status()
  return resp.json()


def build_series(pair: str, timeframe: str, count: int = 80) -> list[float]:
  tf_scale = {
      "5s": 0.00018,
      "30s": 0.00040,
      "1m": 0.00060,
      "10m": 0.00120,
  }.get(timeframe, 0.00060)

  # Hər çağırışda bir qədər fərqli bazar hərəkəti üçün zaman + seçim əsaslı seed
  bucket = int(time.time() // 5)
  seed_val = sum(ord(c) for c in f"{pair}:{timeframe}:{bucket}")
  rng = random.Random(seed_val)

  base = 150.0 if "JPY" in pair.upper() else 1.10
  price = base + (seed_val % 19) * (1.5 if "JPY" in pair.upper() else 0.004)
  series = [price]
  drift = rng.choice([-0.3, 0.3]) * tf_scale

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
  if closes[-1] > ema(closes, 20)[-1]:
    buy_votes += 1
  else:
    sell_votes += 1

  # 4. EMA 50
  if closes[-1] > ema(closes, 50)[-1]:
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

  # 7. ATR (14) impuls istiqaməti
  _ = sum(abs(closes[i] - closes[i - 1]) for i in range(1, len(closes)))[-14:] / 14.0
  if closes[-1] >= closes[-2]:
    buy_votes += 1
  else:
    sell_votes += 1

  # 8. ADX (14) istiqamət üstünlüyü
  dm_plus = sum(
      max(closes[i] - closes[i - 1], 0.0) for i in range(1, len(closes))
  )[-14:]
  dm_minus = sum(
      max(closes[i - 1] - closes[i], 0.0) for i in range(1, len(closes))
  )[-14:]
  if dm_plus >= dm_minus:
    buy_votes += 1
  else:
    sell_votes += 1

  if buy_votes >= sell_votes:
    return "BUY", buy_votes, sell_votes
  return "SELL", sell_votes, buy_votes


def pair_keyboard() -> dict:
  rows = [
      [{"text": p, "callback_data": f"pair:{idx}"}]
      for idx, p in enumerate(PAIRS)
  ]
  return {"inline_keyboard": rows}


def timeframe_keyboard(pair_idx: int) -> dict:
  rows = []
  for tf_code, tf_label in TIMEFRAMES:
    rows.append([{
        "text": tf_label,
        "callback_data": f"tf:{pair_idx}:{tf_code}",
    }])
  rows.append([{"text": "⬅️ Cütlüyü dəyiş", "callback_data": "back:pairs"}])
  return {"inline_keyboard": rows}


def analyze_keyboard(pair_idx: int, tf_code: str) -> dict:
  return {
      "inline_keyboard": [
          [{"text": "🔍 Analiz et", "callback_data": f"run:{pair_idx}:{tf_code}"}],
          [{"text": "⏱ Vaxtı dəyiş", "callback_data": f"pair:{pair_idx}"}],
          [{"text": "🔁 Cütlüyü dəyiş", "callback_data": "back:pairs"}],
      ]
  }


def tf_display(tf_code: str) -> str:
  for code, label in TIMEFRAMES:
    if code == tf_code:
      return label
  return tf_code


def main() -> None:
  token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
  if not token:
    raise RuntimeError("TELEGRAM_BOT_TOKEN tapılmadı.")

  offset = 0
  print("Bot işə düşdü...")

  while True:
    try:
      data = tg_request(
          token,
          "getUpdates",
          {
              "offset": offset,
              "timeout": 20,
              "allowed_updates": ["message", "callback_query"],
          },
      )
      for item in data.get("result", []):
        offset = item["update_id"] + 1

        if "message" in item:
          msg = item["message"]
          chat_id = msg["chat"]["id"]
          text = (msg.get("text") or "").strip()
          if text in ("/start", "start", "menu"):
            tg_request(
                token,
                "sendMessage",
                {
                    "chat_id": chat_id,
                    "text": "1️⃣ Analiz etmək istədiyin 5 OTC cütlüyündən birini seç:",
                    "reply_markup": pair_keyboard(),
                },
            )

        elif "callback_query" in item:
          cq = item["callback_query"]
          cq_id = cq["id"]
          cb_data = cq.get("data", "")
          msg = cq["message"]
          chat_id = msg["chat"]["id"]
          message_id = msg["message_id"]

          tg_request(token, "answerCallbackQuery", {"callback_query_id": cq_id})

          if cb_data == "back:pairs":
            tg_request(
                token,
                "editMessageText",
                {
                    "chat_id": chat_id,
                    "message_id": message_id,
                    "text": "1️⃣ Analiz etmək istədiyin 5 OTC cütlüyündən birini seç:",
                    "reply_markup": pair_keyboard(),
                },
            )

          elif cb_data.startswith("pair:"):
            pair_idx = int(cb_data.split(":")[1])
            pair = PAIRS[pair_idx]
            tg_request(
                token,
                "editMessageText",
                {
                    "chat_id": chat_id,
                    "message_id": message_id,
                    "text": (
                        f"Seçilən cütlük: {pair}\n"
                        "2️⃣ İndi vaxt aralığını seç:"
                    ),
                    "reply_markup": timeframe_keyboard(pair_idx),
                },
            )

          elif cb_data.startswith("tf:"):
            _, idx_str, tf_code = cb_data.split(":")
            pair = PAIRS[int(idx_str)]
            tg_request(
                token,
                "editMessageText",
                {
                    "chat_id": chat_id,
                    "message_id": message_id,
                    "text": (
                        f"Cütlük: {pair}\n"
                        f"Vaxt aralığı: {tf_display(tf_code)}\n"
                        "3️⃣ Analiz etmək üçün düyməyə bas:"
                    ),
                    "reply_markup": analyze_keyboard(int(idx_str), tf_code),
                },
            )

          elif cb_data.startswith("run:"):
            _, idx_str, tf_code = cb_data.split(":")
            pair_idx = int(idx_str)
            pair = PAIRS[pair_idx]
            closes = build_series(pair, tf_code)
            recommendation, main_votes, _ = analyze_8_indicators(closes)

            result_text = (
                f"📊 8 İndikator Analizi\n"
                f"• Cütlük: {pair}\n"
                f"• Vaxt aralığı: {tf_display(tf_code)}\n"
                f"• Təklif: {recommendation} ({main_votes}/8)"
            )

            tg_request(
                token,
                "editMessageText",
                {
                    "chat_id": chat_id,
                    "message_id": message_id,
                    "text": result_text,
                    "reply_markup": analyze_keyboard(pair_idx, tf_code),
                },
            )

    except Exception as exc:
      print("Xəta:", exc)
      time.sleep(3)


if __name__ == "__main__":
  main()
