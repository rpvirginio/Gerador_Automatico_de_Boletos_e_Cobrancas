from datetime import datetime, timezone


def send_notification(channel: str, recipient: str, subject: str, body: str) -> dict:
    # Neste MVP apenas registramos o envio. Integracoes reais podem ser conectadas aqui.
    timestamp = datetime.now(timezone.utc).isoformat()
    print(
        f"[notification] {timestamp} channel={channel} recipient={recipient} "
        f"subject={subject} body={body}"
    )
    return {"channel": channel, "recipient": recipient, "sent_at": timestamp}
