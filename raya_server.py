"""Single Railway service: Telegram polling worker + Flask Mini App on one persistent volume."""
import os
import threading
from web_app import app as web_app
from raya_gift_bot import main as run_bot

def run_web():
    web_app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8080")),
                threaded=True, use_reloader=False)

if __name__ == "__main__":
    threading.Thread(target=run_web, daemon=True, name="raya-web").start()
    run_bot()
