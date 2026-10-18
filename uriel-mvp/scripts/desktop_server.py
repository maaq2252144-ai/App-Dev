"""Run Uriel for its desktop launcher; stdin 'stop' requests graceful shutdown."""
import argparse
import sys
import threading
from pathlib import Path

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8000)
    args = parser.parse_args()
    server = uvicorn.Server(uvicorn.Config(
        'uriel.api:app', host=args.host, port=args.port, access_log=False,
    ))

    def watch_launcher():
        # A closed launcher pipe also requests shutdown, preventing orphan servers.
        for line in sys.stdin:
            if line.strip() == 'stop':
                break
        server.should_exit = True

    threading.Thread(target=watch_launcher, daemon=True).start()
    server.run()


if __name__ == '__main__':
    main()
