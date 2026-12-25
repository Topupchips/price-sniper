"""Send an alert to your phone.

Two ways, pick one in .env:
  * ntfy  (free, no account): install the ntfy app, subscribe to a topic name only you know,
          set NTFY_TOPIC=that-name
  * SMS   (Twilio): set TWILIO_SID, TWILIO_TOKEN, TWILIO_FROM, TWILIO_TO
If neither is set the alert is just printed.
"""
import os
import requests


def notify(title: str, message: str, url: str | None = None) -> None:
    topic = os.getenv("NTFY_TOPIC")
    sid, token = os.getenv("TWILIO_SID"), os.getenv("TWILIO_TOKEN")
    sent = False
    if topic:
        headers = {"Title": title}
        if url:
            headers["Click"] = url
        requests.post(f"https://ntfy.sh/{topic}", data=message.encode("utf-8"), headers=headers, timeout=15)
        sent = True
    if sid and token:
        body = f"{title}\n{message}" + (f"\n{url}" if url else "")
        requests.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
            data={"From": os.getenv("TWILIO_FROM"), "To": os.getenv("TWILIO_TO"), "Body": body[:1500]},
            auth=(sid, token),
            timeout=15,
        )
        sent = True
    if not sent:
        print(f"[alert] {title}: {message}" + (f" ({url})" if url else ""))
