"""Read-only connectivity test for Settrade Open API (settrade-v2) in the UAT environment.

What it does:
  1. Log in as an Investor in UAT (never prod).
  2. Read equity account info and portfolio.
  3. Fetch a quote snapshot via MarketData.
  4. Subscribe to real-time price info for a few seconds, then disconnect.

What it never does: place, change or cancel orders. Those methods are disabled
at runtime, so even an accidental call raises instead of reaching the broker.

Credentials come only from environment variables:
  SETTRADE_APP_ID, SETTRADE_APP_SECRET, SETTRADE_APP_CODE,
  SETTRADE_BROKER_ID, SETTRADE_ACCOUNT_NO

Usage:
  python settrade_readonly_test.py [SYMBOL ...] [--seconds N]
  e.g. python settrade_readonly_test.py PTT AOT --seconds 20
"""

import argparse
import json
import os
import sys
import time

# The SDK reads ~/settradesdkv2_config.txt and defaults to "prod".
# Force UAT in memory *before* anything opens a connection.
from settrade_v2.config import config

config["environment"] = "uat"

from settrade_v2 import Investor  # noqa: E402
from settrade_v2.equity import InvestorEquity  # noqa: E402

REQUIRED_VARS = [
    "SETTRADE_APP_ID",
    "SETTRADE_APP_SECRET",
    "SETTRADE_APP_CODE",
    "SETTRADE_BROKER_ID",
    "SETTRADE_ACCOUNT_NO",
]

# Methods that would touch orders. Disabled for this read-only phase.
_TRADING_METHODS = ["place_order", "change_order", "cancel_order", "cancel_orders"]


def _blocked(name):
    def _raise(*_args, **_kwargs):
        raise RuntimeError(f"{name} is disabled: this script is read-only.")

    return _raise


for _m in _TRADING_METHODS:
    if hasattr(InvestorEquity, _m):
        setattr(InvestorEquity, _m, _blocked(_m))


def load_env():
    missing = [v for v in REQUIRED_VARS if not os.environ.get(v)]
    if missing:
        sys.exit("Missing environment variables: " + ", ".join(missing))
    return {v: os.environ[v] for v in REQUIRED_VARS}


def pretty(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False, default=str)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("symbols", nargs="*", default=["PTT"])
    parser.add_argument("--seconds", type=int, default=15, help="real-time listen time")
    args = parser.parse_args()

    env = load_env()
    if config["environment"] != "uat":
        sys.exit("Refusing to run: environment is not uat.")

    print("Environment:", config["environment"])
    print("Logging in to Settrade UAT...")
    investor = Investor(
        app_id=env["SETTRADE_APP_ID"],
        app_secret=env["SETTRADE_APP_SECRET"],
        app_code=env["SETTRADE_APP_CODE"],
        broker_id=env["SETTRADE_BROKER_ID"],
    )
    print("Login OK.\n")

    equity = investor.Equity(account_no=env["SETTRADE_ACCOUNT_NO"])

    print("=== Account info ===")
    print(pretty(equity.get_account_info()))

    print("\n=== Portfolio ===")
    print(pretty(equity.get_portfolios()))

    market = investor.MarketData()
    for sym in args.symbols:
        print(f"\n=== Quote snapshot: {sym} ===")
        try:
            print(pretty(market.get_quote_symbol(sym)))
        except Exception as e:  # keep going to the real-time test
            print(f"Quote failed for {sym}: {e}")

    print(f"\n=== Real-time price info for {', '.join(args.symbols)} ({args.seconds}s) ===")
    realtime = investor.RealtimeDataConnection()

    def on_message(message):
        print(time.strftime("%H:%M:%S"), pretty(message))

    subscribers = []
    for sym in args.symbols:
        sub = realtime.subscribe_price_info(sym, on_message=on_message)
        sub.start()
        subscribers.append(sub)

    try:
        time.sleep(args.seconds)
    except KeyboardInterrupt:
        pass
    finally:
        for sub in subscribers:
            sub.stop()
    print("\nDone. No orders were sent.")


if __name__ == "__main__":
    main()
