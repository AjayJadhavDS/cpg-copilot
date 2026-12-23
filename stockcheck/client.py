"""Tiny A2A client.  Usage: python client.py "what is low on stock?" [port or full URL]
Examples:  ... 8001     ... https://inventory-xxxx.asia-south1.run.app"""
import sys, uuid, httpx

question = sys.argv[1] if len(sys.argv) > 1 else "What is low on stock?"
target = sys.argv[2] if len(sys.argv) > 2 else "8001"
base = (target if target.startswith("http") else f"http://127.0.0.1:{target}").rstrip("/")

card = httpx.get(f"{base}/.well-known/agent-card.json").json()
print("Agent:", card["name"], "-", card.get("description"), "\n")

body = {"jsonrpc": "2.0", "id": 1, "method": "message/send",
        "params": {"message": {"role": "user", "messageId": uuid.uuid4().hex,
                               "parts": [{"kind": "text", "text": question}]}}}
res = httpx.post(base, json=body, timeout=120).json()
if "error" in res:
    sys.exit(f"A2A error: {res['error']}")
task = res["result"]
parts = [p.get("text", "") for a in task.get("artifacts", []) for p in a["parts"]] or \
        [p.get("text", "") for p in task.get("status", {}).get("message", {}).get("parts", [])]
print("\n".join(parts) or task)
