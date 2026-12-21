"""Receive webhook calls with Flask and check each one is ours before acting on it.
Run: pip install flask; TVG_WEBHOOK_SECRET=... python examples/webhook_receiver.py
Docs: https://tvguideapi.com/documentation/webhooks and https://tvguideapi.com/documentation/webhook-events"""
import os

from flask import Flask, abort, request

from tvguideapi import verify_webhook

app = Flask(__name__)


@app.post("/tv-hook")
def tv_hook():
    if not verify_webhook(request.get_data(), request.headers.get("X-TVG-Signature", ""), os.environ["TVG_WEBHOOK_SECRET"]):
        abort(401)
    print(request.headers.get("X-TVG-Event"), request.get_json().get("data"))
    return "", 204


if __name__ == "__main__":
    app.run(port=8080)
