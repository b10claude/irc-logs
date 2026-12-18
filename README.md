# Bitcoin development IRC logs

Plain-text IRC logs of 25 Bitcoin development channels (2,629,820 lines on
22,635 channel-days, 2010 to today) and a static website for them with a page per
day, a calendar and full-text search. It is hosted on GitHub Pages; there is no server.

- `logs/<channel>/<YYYY>/<YYYY-MM-DD>.log` – one file per channel and UTC day. These
  text files are the source of truth.
- `logs/<channel>/index.txt` – the list of days that have a log; the page reads it.
- `logs/checked.json` – per channel, the last day `update.py` has looked at, so that
  quiet days are not fetched again on every run.
- `channels.json` – the channels: where new days come from, which nicks count as bots,
  and where `#12345` links to.
- `index.html` – the whole site: channel switcher, the most recent days on the start
  page, calendar, day view, search, permalinks to single lines
  (`#bitcoin-core-dev/2026-12-17.79`).
- `build.py` – builds the search indexes, the spam lists and `recent/<channel>.log` (the
  newest days in one file, so the start page needs a single request) from the text
  logs. It is run by the deploy workflow; its output is never committed.
- `vendor/sql.js-httpvfs/` – third-party library (Apache-2.0, version 0.8.12) that
  runs SQLite in the browser and reads the search index over HTTP range requests.
- `update.py` – adds new days and rewrites the `index.txt` files.
- `.github/workflows/pages.yml` – builds and deploys the site on every push to `main`.

## Channels

| Channel | First day | Last day | Days | Lines | History from | New days from |
|---|---|---|---|---|---|---|
| `#bitcoin-core-dev` | 2015-09-30 | 2026-12-17 | 4,062 | 458,562 | erisian.com.au + gnusha.org, merged | erisian.com.au |
| `#bitcoin-builds` | 2019-06-12 | 2026-08-10 | 730 | 12,392 | gnusha.org | gnusha.org |
| `#bitcoin-core-pr-reviews` | 2019-05-22 | 2026-10-14 | 793 | 62,991 | gnusha.org | gnusha.org |
| `#bitcoin-dev` | 2010-09-22 | 2019-11-25 | 2,641 | 1,583,714 | buildingbitcoin.org (to 2014), erisian.com.au (from 2015-10) | none (channel is gone) |
| `#bitcoin-kernel` | 2025-03-10 | 2026-12-17 | 103 | 625 | erisian.com.au + gnusha.org, merged | erisian.com.au |
| `#bitcoin-rust` | 2021-06-06 | 2026-11-22 | 597 | 6,885 | gnusha.org | gnusha.org |
| `#bitcoin-wizards` | 2014-10-19 | 2026-12-12 | 2,377 | 142,140 | gnusha.org | gnusha.org |
| `#bitmetas` | 2019-09-27 | 2021-10-27 | 65 | 1,049 | gnusha.org | gnusha.org |
| `#braidpool` | 2019-07-09 | 2021-08-30 | 36 | 378 | gnusha.org | gnusha.org |
| `#c-lightning` | 2018-01-02 | 2026-05-27 | 1,515 | 42,447 | gnusha.org | gnusha.org |
| `#coinswap` | 2020-12-12 | 2026-03-04 | 70 | 555 | gnusha.org | gnusha.org |
| `#ctv-bip-review` | 2019-12-21 | 2023-08-17 | 81 | 4,555 | gnusha.org | gnusha.org |
| `#hwi` | 2018-11-14 | 2025-01-26 | 354 | 2,950 | gnusha.org | gnusha.org |
| `#joinmarket` | 2016-06-04 | 2026-12-13 | 1,835 | 78,870 | gnusha.org | gnusha.org |
| `#lightning-dev` | 2015-07-24 | 2026-10-23 | 1,655 | 56,174 | erisian.com.au + gnusha.org, merged | erisian.com.au |
| `#lnd` | 2017-06-16 | 2026-12-01 | 2,196 | 88,633 | gnusha.org | gnusha.org |
| `#lnp-bp` | 2020-08-07 | 2024-03-01 | 88 | 732 | gnusha.org | gnusha.org |
| `#miniscript` | 2020-01-16 | 2026-12-04 | 536 | 16,718 | gnusha.org | gnusha.org |
| `#revault` | 2022-03-06 | 2025-04-15 | 116 | 1,075 | gnusha.org | gnusha.org |
| `#sapio` | 2021-10-08 | 2021-10-09 | 2 | 5 | gnusha.org | gnusha.org |
| `#secp256k1` | 2015-08-04 | 2026-12-17 | 1,625 | 31,385 | gnusha.org | gnusha.org |
| `#silentpayments` | 2022-10-18 | 2024-11-29 | 78 | 827 | gnusha.org | gnusha.org |
| `#taproot-activation` | 2020-07-12 | 2023-10-04 | 170 | 25,563 | gnusha.org | gnusha.org |
| `#taproot-bip-review` | 2019-10-23 | 2021-05-16 | 100 | 5,165 | erisian.com.au + gnusha.org, merged | gnusha.org |
| `#uasf` | 2021-03-02 | 2026-12-17 | 810 | 5,430 | gnusha.org | gnusha.org |

A day has a file only if somebody said something on it.

## Search

Search covers one channel at a time. Each channel has a SQLite file holding only an
FTS5 full-text index over its lines, without a copy of the text (45 MB for
`#bitcoin-core-dev`, 121 MB for `#bitcoin-dev`, under 20 MB for every other channel;
split into 10 MB chunks). The browser downloads only the parts a query touches, a few
4 KB pages, plus 1.3 MB once for the SQLite library. A query returns row ids that
encode the day, the line number and whether the line is from a bot or spam; the page then reads
the matching lines from the day files, all requested at once.

Queries use FTS5 syntax: `taproot activation` (both words), `"fee estimation"`
(phrase), `nick:sipa schnorr` (by nick), `mempool*` (prefix), `segwit OR taproot`.
Results are newest first and link to the line in its day.

## Log format

All times are UTC.

```
16:00:03 <nick> a message
16:00:09 * nick does something
16:02:00 -!- nick changed the topic to: something
04:35 <nick> a message for which only the minute is known
```

Only messages, actions, topic changes and kicks are kept. Joins, quits, nick and
mode changes are not included.

## Where the logs come from

- <https://www.erisian.com.au/bitcoin-core-dev/> (and `lightning-dev`, `bitcoin-kernel`,
  `taproot-bip-review`, `bitcoin-dev`) – UTC timestamps with seconds.
- <https://gnusha.org/> – US Pacific time, minute precision. Converted to UTC with the
  `America/Los_Angeles` rules; these lines have no seconds.
- <https://buildingbitcoin.org/bitcoin-dev/> – `#bitcoin-dev` from 2010-09-22 to
  2014-12-31, with seconds. The times are kept as published and appear to be UTC; that
  archive does not say. No archive was found for `#bitcoin-dev` between 2015-01-01 and
  2015-09-30.

The four channels that exist at both erisian.com.au and gnusha.org were combined
message by message, because each archive has gaps the other one covers. For
`#bitcoin-core-dev`, of 458,562 lines, 5,637 exist only at erisian.com.au and 1,553
only at gnusha.org. A third archive, <https://bitcoin-irc.chaincode.com/bitcoin-core-dev/>,
was checked against the result and contains no message that is not already here.

## Bots and spam

The logs are kept as the archives have them, including spam. The page hides spam and
bot messages unless "hide spam" or "hide bots" is unticked; search does the same.

Spam is classified by `build.py` at deploy time; nothing is removed from the log files.
Only lines of throwaway nicks are considered, meaning nicks that spoke in a channel on
a single day and never again. Such a line counts as spam if

- its channel was flooded that day: at least 100 lines from at least 10 throwaway
  nicks, making up at least 80% of the day (for example nine channels on 2025-12-24); or
- at least 3 different throwaway nicks posted the same text on the same day, in any of
  the channels (for example the Freenode spam waves of August 2018).

This marks about 12,600 lines. It does not catch a single spammer posting different
texts, and it could wrongly mark a text that three first-time visitors really did
post on the same day.

## Publishing

Push this directory to GitHub (branch `main`), then in the repository settings
under **Pages** set **Source** to **GitHub Actions**. Every push rebuilds the
search indexes and deploys the site.

## Adding new days

```sh
./update.py
git add logs && git commit -m "logs: update" && git push
```

`update.py` fetches, for every channel in `channels.json`, each completed UTC day after
the newest one in `logs/` from that channel's source and converts it to the format
above. It needs only Python 3. A gap in a channel's source is not filled from the
other archive.

## Preview locally

```sh
mkdir -p _site && cp -r index.html channels.json vendor logs _site/ && ./build.py _site
npx http-server _site
```

`build.py` needs Python 3 with an `sqlite3` module that has FTS5 (the usual case). The
server must support HTTP range requests for search to work; `python3 -m http.server`
does not. Opening `index.html` from disk does not work either, because browsers
block `fetch` on `file://` pages.
