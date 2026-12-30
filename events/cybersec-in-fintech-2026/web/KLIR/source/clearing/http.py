import json
import logging
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler
from pathlib import Path

from clearing.errors import ApiError
from clearing.workflows import (
    endorsement,
    export_document,
    preview,
    registry_response,
    release,
)


ROOT = Path(__file__).resolve().parent.parent
ASSETS = {
    "/": ("web/index.html", "text/html; charset=utf-8"),
    "/assets/app.css": ("web/assets/app.css", "text/css; charset=utf-8"),
    "/assets/app.js": (
        "web/assets/app.js",
        "application/javascript; charset=utf-8",
    ),
}
MAX_BODY_SIZE = 32 * 1024
ACTIONS = {
    "/api/v3/workbench/previews": "preview",
    "/api/v3/controls/endorsements": "endorsement",
    "/api/v3/dispatch/releases": "release",
    "/api/v3/dispatch/exports": "export",
}


class Handler(BaseHTTPRequestHandler):
    server_version = "KlyrEdge/3.1"
    sys_version = ""

    def log_message(self, format_string, *args):
        logging.info("%s %s", self.address_string(), format_string % args)

    def respond(self, status, content, content_type="application/json"):
        body = content
        if not isinstance(body, bytes):
            body = json.dumps(
                body,
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode("utf-8")

        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)

    def fail(self, error):
        self.respond(
            error.status,
            {"error": {"code": error.code, "message": error.message}},
        )

    def body_bytes(self):
        content_type = self.headers.get("Content-Type", "")
        if content_type.split(";", 1)[0].strip() != "application/json":
            raise ApiError(
                415, "media_type_invalid", "Expected application/json"
            )

        if self.headers.get("Transfer-Encoding"):
            raise ApiError(
                400, "transfer_not_supported", "Transfer not supported"
            )

        length_header = self.headers.get("Content-Length", "")
        if not length_header.isascii() or not length_header.isdecimal():
            raise ApiError(
                411, "length_required", "Content-Length is required"
            )

        length = int(length_header)
        if length > MAX_BODY_SIZE:
            raise ApiError(
                413, "request_too_large", "Request exceeds body limit"
            )
        if length == 0:
            raise ApiError(400, "empty_request", "Request must not be empty")

        raw = self.rfile.read(length)
        if len(raw) != length:
            raise ApiError(400, "incomplete_request", "Incomplete request")
        return raw

    def handle_api(self, action):
        try:
            raw = self.body_bytes()
            if action == "preview":
                result = preview(raw)
            else:
                body = json.loads(raw)
                handlers = {
                    "endorsement": endorsement,
                    "release": release,
                    "export": export_document,
                }
                result = handlers[action](body)
            self.respond(HTTPStatus.OK, result)
        except ApiError as error:
            self.fail(error)
        except (json.JSONDecodeError, UnicodeDecodeError):
            self.fail(ApiError(400, "json_invalid", "Invalid JSON request"))
        except Exception:
            logging.exception("Unhandled request")
            self.fail(
                ApiError(500, "internal_error", "Internal processing failed")
            )

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/v3/registry":
            self.respond(HTTPStatus.OK, registry_response())
            return

        if path == "/api/v3/session":
            self.respond(
                HTTPStatus.OK,
                {
                    "actor": "partner-gateway-07",
                    "workspace": "KL-OPS-07",
                    "roles": [
                        "batch:list",
                        "preview:create",
                        "controls:endorse",
                        "dispatch:request",
                    ],
                    "environment": "partner",
                },
            )
            return

        if path == "/api/v3/health":
            self.respond(HTTPStatus.OK, {"service": "klyr", "status": "ok"})
            return

        if path in ASSETS:
            filename, content_type = ASSETS[path]
            self.respond(
                HTTPStatus.OK,
                (ROOT / filename).read_bytes(),
                content_type,
            )
            return

        self.fail(ApiError(404, "route_unknown", "Unknown resource"))

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        action = ACTIONS.get(path)
        if action is not None:
            self.handle_api(action)
            return

        self.fail(ApiError(404, "route_unknown", "Unknown resource"))
