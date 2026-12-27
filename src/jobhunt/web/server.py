"""Local dashboard.

    python app.py          ->  this computer only: http://127.0.0.1:5000
    python app.py --lan    ->  also phones/laptops on the same Wi-Fi (password = DASHBOARD_PASSWORD in .env)
"""
import argparse
import socket

from jobhunt.core import config
from jobhunt.web import create_app


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "your-computer-ip"
    finally:
        s.close()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lan", action="store_true", help="allow other devices on the same Wi-Fi")
    ap.add_argument("--port", type=int, default=5000)
    args = ap.parse_args(argv)
    host = "127.0.0.1"
    if args.lan:
        if not config.DASHBOARD_PASSWORD:
            raise SystemExit("Set DASHBOARD_PASSWORD in .env before using --lan.")
        host = "0.0.0.0"
        print(f"\n  On this computer:  http://127.0.0.1:{args.port}")
        print(f"  On your phone:     http://{lan_ip()}:{args.port}   (same Wi-Fi; any username + your password)\n")
    create_app().run(host=host, port=args.port, debug=False, threaded=True)
