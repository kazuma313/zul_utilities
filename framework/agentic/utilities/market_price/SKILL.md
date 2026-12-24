---
name: market-price
description: Gold (USD or rupiah), indices (S&P 500, IHSG), IDX stocks (BBCA, BMRI), exchange rates (USD/IDR) or any Yahoo Finance symbol -> the current price with recent price action (changes over 1 week to 1 year, SMA 20/50/200, RSI 14, 52-week range), or historical candles as CSV, or how much of another asset a holding becomes at the latest prices (10 grams of gold into BBCA shares, rupiah into gold). Every number is computed by code from Yahoo Finance's public chart data. Use when the user asks for the current price, the trend, how the price moved over a period, historical prices, or what they would get by moving wealth from one asset to another ("pindah aset", "emas ke saham"), for gold, "harga emas", "emas per gram", gold/idr, gold/usd, spx, ihsg, usd/idr, a stock such as BBCA or BMRI, or says "cek harga", "price action", "data historis" - even with only a name. Not for news, fundamentals or price predictions, and not investment advice. Needs network access to query1.finance.yahoo.com; standard library only.
---

# market-price

Turns an instrument name into three things: the current price with its recent price action, the historical candles as a CSV file, or what a holding of one asset becomes in another asset at the latest prices.

No language model is used anywhere in this skill. The candles come from Yahoo Finance's public chart endpoint, the figures and the readings (above or below an average, overbought, oversold) are computed by `scripts/market_price.py` with fixed thresholds, and the script also prints the one-line summary per instrument. A person can run it from a terminal; an agent only passes the instrument.

Never compute the figures yourself or take prices from memory or web search: run the skill. Prices go stale in minutes.

## Names the skill understands

| Input | Instrument | Unit |
|---|---|---|
| `gold/usd` | gold futures, nearest COMEX month (`GC=F`), not the spot price | USD per troy ounce |
| `gold/idr` | gold in rupiah: `GC=F` x `USDIDR=X` / 31.1035 | IDR per gram |
| `gold/idr-oz` | the same without the division by grams | IDR per troy ounce |
| `spx` | S&P 500 (`^GSPC`) | index points |
| `ihsg` | IHSG, the Jakarta Composite (`^JKSE`) | index points |
| `usd/idr` | dollar rate (`USDIDR=X`) | IDR per USD |
| `idx:BBCA`, `idx:BMRI` | an IDX stock: `idx:` plus the code becomes `BBCA.JK` | IDR per share |
| `AAPL`, `^GSPC`, `BBCA.JK` | any Yahoo Finance symbol as it is | the symbol's currency |

Synonyms: `gold`, `xauusd`, `xau/usd` (gold/usd), `xauidr`, `xau/idr` (gold/idr), `sp500` (spx), `jkse` (ihsg), `usdidr` (usd/idr). With `--market idx`, a bare name such as `bbca` is read as an IDX stock.

Gold in rupiah is the international price converted at the dollar rate, not the retail price of a gold dealer (no spread, premium or tax). Say so when the user compares it with a shop price.

## Current price and price action: `now`

```
python scripts/market_price.py now gold/idr gold/usd spx ihsg idx:BBCA idx:BMRI
python scripts/market_price.py now bbca bmri --market idx -o snapshots
```

The log has an `OK` line and a summary line per instrument, then `Selesai: N sukses, N gagal`:

```
INFO OK    gold/idr
INFO       GOLD/IDR: 2,359,446 IDR per gram (+0.50% sesi terakhir) | 1 bulan -3.28% | 1 tahun +10.00% | harga di bawah SMA 50 dan 200 | RSI 14 41.6 netral | posisi 52 minggu 34%
```

With `-o DIR` it also writes one `<name>-snapshot.txt` per instrument (a `name`/`description` header, then Harga, Perubahan, Tren, Rentang 52 minggu, Volume and the last 5 candles).

## Historical candles: `history`

```
python scripts/market_price.py history gold/idr spx -r 5y -i 1wk -o prices
python scripts/market_price.py history idx:BBCA --start 2026-01-01 --end 2026-10-27
```

Writes `<name>-<interval>-<range>.csv` (or `...-<start>-<end>.csv`) with the columns `time,open,high,low,close,volume`: `time` is a date for daily and longer intervals, and a date-time with the exchange's offset for intraday ones.

| Option | Values |
|---|---|
| `-r` / `--range` | `1d 5d 1mo 3mo 6mo 1y 2y 5y 10y ytd max` (default `1y`) |
| `-i` / `--interval` | `1m 2m 5m 15m 30m 60m 90m 1h 1d 5d 1wk 1mo 3mo` (default `1d`) |
| `--start`, `--end` | `YYYY-MM-DD`, the end day included; they replace `--range` |

Yahoo limits intraday data: `1m` only about 8 days per request, `2m 5m 15m 30m 90m` the last 60 days, `60m` and `1h` up to 2 years. A request beyond the limit fails with Yahoo's own message.

Exit code 0 all succeeded, 1 something failed (the others still ran), 2 invalid input. Report every `GAGAL` line with its reason.

## Moving one asset into another: `move`

```
python scripts/market_price.py move 10 gold/idr idx:BBCA --fee 1
python scripts/market_price.py move 50000000 cash:IDR gold/idr
```

`move QUANTITY FROM TO` answers what a holding becomes in another asset at the latest prices. `QUANTITY` is in the holding's own unit: grams for `gold/idr`, troy ounces for `gold/usd` and `gold/idr-oz`, shares for `idx:BBCA` or `AAPL`, money for cash. Cash is `cash:` plus a three-letter currency code, such as `cash:IDR` or `cash:USD`. An index such as `spx` or `ihsg` is refused because it cannot be held; use the symbol of a fund or ETF that follows it.

When the currencies differ, the value is converted through the latest dollar rates (`USDIDR=X`, `USDEUR=X`, ...). Then `--fee` percent (spread, broker fee and tax; default 0) is taken off the value before buying. For an IDX stock target, the result also shows whole lots of 100 shares and what is left over. Output on 2026-12-24 at 18:16 UTC:

```
INFO OK    10 gram GOLD/IDR = 21,518,448 IDR -> 3,580.3805 saham IDX:BBCA (setelah biaya 1%)
INFO       - Dari: 10 gram Emas dalam rupiah
INFO       - Harga asal: 2,151,845 IDR per gram, dari GC=F (Gold Feb 27) x USDIDR=X / 31.1035, diperbarui 2026-12-24 16:34 UTC
INFO       - Nilai: 21,518,448 IDR
INFO       - Biaya 1%: 215,184 IDR
INFO       - Harga tujuan: 5,950 IDR per saham, dari BBCA.JK, diperbarui 2026-12-23 09:14 UTC
INFO       - Menjadi: 3,580.3805 saham PT Bank Central Asia Tbk
INFO       - Per lot (100 saham): 35 lot = 3,500 saham, sisa 80.3805 saham senilai 478,264 IDR
INFO       - Sumber: Yahoo Finance, diambil 2026-12-24 18:16 UTC
INFO       Harga di atas adalah harga bursa atau harga internasional terakhir, bukan harga jual atau beli di toko emas atau broker. Spread, biaya broker, dan pajak tidak dihitung, kecuali yang dimasukkan sebagai biaya. Hitungan ini bukan saran membeli atau menjual.
```

It only calculates: it places no order and is not advice to buy or sell. Exit code 0 calculated, 1 a price or rate could not be fetched or used, 2 invalid input (checked before any request).

## One instrument, from Python: the functions

```python
from utilities.market_price.market_price_skill import get_price_action, get_history

now = get_price_action("gold/idr")       # or "spx", "idx:BBCA", "bbca" with market="idx", "AAPL"
now["price"], now["session_change_percent"], now["rsi"], now["range_position_percent"]
now["summary"]                           # the same line the script logs
now["document"]                          # the same .txt text the script writes

past = get_history("idx:BBCA", range="1y", interval="1d")   # or start="2026-01-01", end="2026-10-27"
past["summary"], past["candles"][-1], past["csv"]

from utilities.market_price.market_price_skill import get_asset_move

move = get_asset_move(10, "gold/idr", "idx:BBCA", fee_percent=1)   # or "cash:IDR", "cash:USD"
move["to"]["quantity"], move["lots"], move["summary"]
move["document"]                         # the same text the move command logs
```

All three raise `MarketPriceError` with a readable reason. The folder `framework/agentic/` must be on `sys.path`.

## One instrument, inside a conversation: the tools

```
get_market_price(instrument="gold/idr")
get_price_history(instrument="spx", range="6mo", interval="1d")
calculate_asset_move(quantity=10, from_asset="gold/idr", to_asset="idx:BBCA", fee_percent=1)
```

`get_market_price` replies with the price action document, `get_price_history` with a summary line and the last 20 candles as CSV, and `calculate_asset_move` with the move document. A failure comes back as one sentence with the reason. Give the user the price, the change, the trend reading and the RSI, and name the time of the data (`Harga terakhir diperbarui`).

## Reading the result

- Changes compare the last close with the close on or before the date that many days earlier (7, 30, 91 and 365 days; year to date uses the last close of the previous year). A figure is `n/a` when the history is too short.
- The last candle includes the session that is still running, so figures move until the market closes. After the close, Yahoo sometimes sends today's candle without a close; the script then uses the latest price.
- Prices can be delayed from the exchange. For `gold/idr` the time shown is the older of the gold price and the rate.
- RSI 14 (Wilder): overbought at 70 or more, oversold at 30 or less. The 52-week position is 0 at the lowest and 100 at the highest price of the last 365 days.
- `close` is as Yahoo sends it, not adjusted for dividends. Long-term returns of a stock that pays dividends are therefore lower than its total return.
- In `gold/idr` candles only the close is exact. Open, high and low use the rate of the close, so they are estimates.
- Readings describe where the price is. They are not advice to buy or sell.
- In `move`, prices are exchange or international prices, not the buy and sell prices of a gold shop or broker. Pass a known spread and fees with `--fee`. Every result ends with that note and says it is not advice.

## When it fails

- **"HTTP 404 ... No data found, symbol may be delisted"** - the symbol does not exist at Yahoo. For an Indonesian stock write `idx:CODE`.
- **"HTTP 422 ... data not available"** - the interval is not allowed for that range (see the limits above). Use a longer interval or a shorter range.
- **"HTTP 429" or "Gagal menghubungi"** - Yahoo is limiting requests or the network is blocked. The script retries three times on both hosts first. Say so; do not replace the numbers with estimates.
- **"Bukan instrumen yang dikenali"** - the name is not an alias, `idx:CODE` or a Yahoo symbol.
- **"tidak ada tanggal yang cocok antara harga dan kurs"** - gold and the rate share no date in the period asked.
- **"hanya N candle"** - a new listing; use `history` instead of `now`.
- **"adalah indeks dan tidak bisa dimiliki langsung"** - `move` got an index. Use the symbol of a fund or ETF that follows it.
- **"bukan kode mata uang tiga huruf"** - Yahoo prices the symbol in a smaller unit, such as `GBp` (pence) for London, so `move` cannot convert it.
- **"Jumlah aset asal harus angka lebih dari 0"** or **"Biaya harus persen dari 0 sampai di bawah 100"** - fix the quantity or `--fee`.

The Yahoo endpoint is public but unofficial: it can change or limit requests without notice.
