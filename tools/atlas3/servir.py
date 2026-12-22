"""Local server for the tests: python tools/atlas3/servir.py 8820 [folder]

The same as `python -m http.server`, with room for many connections at once (that one keeps five waiting and refuses the rest, and a page then
comes without its style sheets) and without cache.
"""
import functools
import http.server
import sys


class Server(http.server.ThreadingHTTPServer):
    request_queue_size = 256
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    Server(("127.0.0.1", int(sys.argv[1])), functools.partial(Handler, directory=sys.argv[2] if len(sys.argv) > 2 else ".")).serve_forever()
