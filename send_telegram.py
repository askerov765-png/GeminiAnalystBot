
import os
import sys
import requests


def send_telegram_message(text: str) -> None:
  token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
  chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()

  if not token or not chat_id:
    raise RuntimeError("TELEGRAM_BOT_TOKEN veya TELEGRAM_CHAT_ID tapılmadı.")

  url = f"https://api.telegram.org/bot{token}/sendMessage"
  response = requests.post(
      url,
      json={"chat_id": chat_id, "text": text},
      timeout=15,
  )
  print("Status:", response.status_code, "Body:", response.text)
  response.raise_for_status()


if __name__ == "__main__":
  message = (
      " ".join(sys.argv[1:]).strip()
      or "GeminiAnalystBot işə düşdü — test mesajı."
  )
  send_telegram_message(message)
