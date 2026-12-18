# traffic.py
# Records website traffic (page visits, logins, failed logins, sign-ups...)
# into the "traffic_logs" collection so the admin dashboard can chart it.
from datetime import datetime
from flask import request, session
from db import traffic_logs_collection


def log_event(event, user=None, **extra):
    """Save one traffic event. Never raises - logging must not break the site."""
    try:
        traffic_logs_collection.insert_one({
            "event": event,                      # page_view | login | login_failed | login_blocked | register | logout
            "user": user or session.get("user"), # name/email of the person, None for guests
            "path": request.path,
            "ip": request.remote_addr,
            "browser": (request.headers.get("User-Agent") or "")[:120],
            "timestamp": datetime.utcnow(),
            **extra,
        })
    except Exception as e:
        print("Traffic log error:", e)


# Paths that are not real "page visits"
_SKIP_PREFIXES = ("/static", "/api", "/socket.io", "/admin", "/get_", "/favicon")


def register_traffic_logging(app):
    """Logs every successful HTML page load (visitors + logged-in users)."""
    @app.after_request
    def _log_page_view(response):
        if (
            request.method == "GET"
            and response.status_code == 200
            and response.mimetype == "text/html"
            and not request.path.startswith(_SKIP_PREFIXES)
        ):
            log_event("page_view")
        return response
