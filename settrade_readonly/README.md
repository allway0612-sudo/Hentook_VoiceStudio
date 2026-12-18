# Settrade Open API: read-only UAT test

Installs the `settrade-v2` SDK and checks your account and live prices in **UAT**. It sends no orders.

## Setup (on your own computer)

```bash
python3 -m venv .venv-settrade
.venv-settrade/bin/pip install --upgrade pip setuptools wheel   # without this, paho-mqtt 1.6 fails to build on Python 3.12+
.venv-settrade/bin/pip install -r settrade_readonly/requirements.txt
```

Set these in your shell yourself (don't paste them into chat or commit them):

```bash
export SETTRADE_APP_ID=...
export SETTRADE_APP_SECRET=...
export SETTRADE_APP_CODE=...
export SETTRADE_BROKER_ID=...      # use SANDBOX for Settrade's sandbox (broker 098)
export SETTRADE_ACCOUNT_NO=...
```

## Run

```bash
.venv-settrade/bin/python settrade_readonly/settrade_readonly_test.py PTT AOT --seconds 20
```

Output: account info, portfolio, a quote snapshot for each symbol, then about 20 s of real-time `price_info` messages.

## Safety notes
- The SDK defaults to **prod** (`~/settradesdkv2_config.txt`). The script sets `uat` in memory before logging in and stops if the environment is anything else.
- `place_order`, `change_order`, `cancel_order` and `cancel_orders` are replaced with methods that raise an error.
- Network access needed: `open-api-test.settrade.com`, `marketapi-test.settrade.com`, the real-time WSS host that the dispatcher returns, and NTP (`2.asia.pool.ntp.org`, UDP 123, used for clock sync).
