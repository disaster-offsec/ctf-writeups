import logging
import os
from http.server import ThreadingHTTPServer

from clearing.http import Handler
from clearing.receipts import signing_key


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    signing_key()
    port = int(os.environ.get("PORT", "5000"))
    httpd = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    httpd.daemon_threads = True
    logging.info("Klyr Edge listening on 0.0.0.0:%d", port)
    httpd.serve_forever(poll_interval=0.2)


if __name__ == "__main__":
    main()
