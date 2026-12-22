def build_request(text: str, message_id: str, request_id: int = 1) -> dict:
    return {"jsonrpc": "2.0", "id": request_id, "method": "SendMessage",
            "params": {"message": {"role": "ROLE_USER", "messageId": message_id, "parts": [{"text": text}]}}}


def read_reply(reply: dict) -> tuple[str, dict]:
    parts = reply["result"]["message"]["parts"]
    text = " ".join(p["text"] for p in parts if "text" in p)
    data = next((p["data"] for p in parts if "data" in p), {})
    return text, data
