# Bitcoin development IRC logs

Plain-text IRC logs of Bitcoin development channels, going back to 2010, and a static
website for them with a page per day, a calendar and full-text search. It is hosted on
GitHub Pages; there is no server.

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
- `.github/workflows/update.yml` – adds new days once a day and publishes a release.

## Channels

`channels.json` is the list of channels. Each entry has

- `name` – the channel, without the `#`; also the name of its directory under `logs/`.
- `source` – where `update.py` gets new days from: `"erisian"`, `"gnusha"`, or `null`
  for a channel that is no longer logged anywhere.
- `bots` – nicks whose messages "hide bots" hides.
- `issues` – the URL that `#12345` links to, or `null` for no links.

A day has a file only if somebody said something on it.

## Search

Search covers one channel at a time. Each channel has a SQLite file holding only an
FTS5 full-text index over its lines, without a copy of the text, split into 10 MB
chunks. The index is a bit smaller than the logs it covers. The browser downloads only
the parts a query touches, a few 4 KB pages, plus 1.3 MB once for the SQLite library.
A query returns row ids that encode the day, the line number and whether the line is
from a bot or spam; the page then reads the matching lines from the day files, all
requested at once.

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

- <https://gnusha.org/> – US Pacific time, minute precision. Converted to UTC with the
  `America/Los_Angeles` rules; these lines have no seconds. Every channel that is not
  mentioned below comes from here alone.
- <https://www.erisian.com.au/bitcoin-core-dev/> – UTC timestamps with seconds. It
  carries `bitcoin-core-dev`, `lightning-dev`, `bitcoin-kernel`, `taproot-bip-review`
  and, from 2015-10-01 until the channel ended in 2019, `bitcoin-dev`.
- <https://buildingbitcoin.org/bitcoin-dev/> – `bitcoin-dev` from 2010-09-22 to
  2014-12-31, with seconds. The times are kept as published and appear to be UTC; that
  archive does not say. No archive was found for `bitcoin-dev` between 2015-01-01 and
  2015-09-30.

For the channels that both erisian.com.au and gnusha.org carry, the history up to
2026-12-17 was combined message by message, because each archive has gaps the other
one covers. Lines that only gnusha.org has are the ones without seconds. A third
archive, <https://bitcoin-irc.chaincode.com/bitcoin-core-dev/>, was checked against the
combined `bitcoin-core-dev` log and contains no message that is not already in it.

Days added after that come from a single archive per channel, the one named as
`source` in `channels.json`.

## Bots and spam

The logs are kept as the archives have them, including spam. The page hides spam and
bot messages unless "hide spam" or "hide bots" is unticked; search does the same.

Spam is classified by `build.py` at deploy time; nothing is removed from the log files.
Only lines of throwaway nicks are considered, meaning nicks that spoke in a channel on
a single day and never again. Such a line counts as spam if

- its channel was flooded that day: at least 100 lines from at least 10 throwaway
  nicks, making up at least 80% of the day (for example the flood of 2025-12-24); or
- at least 3 different throwaway nicks posted the same text on the same day, in any of
  the channels (for example the Freenode spam waves of August 2018).

This does not catch a single spammer posting different
texts, and could wrongly mark a text that three first-time visitors really did
post on the same day.

## Publishing

Push this directory to GitHub (branch `main`), then in the repository settings
under **Pages** set **Source** to **GitHub Actions**. Every push rebuilds the
search indexes and deploys the site.

## Daily update and releases

`.github/workflows/update.yml` runs once a day, shortly after midnight UTC. It runs
`update.py`, commits the new days, starts the deploy and, if any channel got a new day,
publishes a GitHub release tagged with the date of the newest completed day
(`YYYY-MM-DD`). The release notes list the days that were added.

Releases exist so that the archive can be preserved on [Zenodo](https://zenodo.org/):
with the repository enabled under Zenodo's GitHub settings, every release is archived
there and gets a DOI.

`update.py` fetches, for every channel in `channels.json`, each completed UTC day after
the newest one in `logs/` from that channel's source and converts it to the format
above. It needs only Python 3 and can also be run by hand (`./update.py`, then commit
`logs/`). It waits 10 seconds between requests to gnusha.org, as that site's
`robots.txt` asks, so a run takes several minutes. A gap in a channel's source is not filled from the other archive.

To add a channel, put its existing logs under `logs/<channel>/` in the format above
and add an entry to `channels.json`.

## Preview locally

```sh
mkdir -p _site && cp -r index.html channels.json vendor logs _site/ && ./build.py _site
npx http-server _site
```

`build.py` needs Python 3 with an `sqlite3` module that has FTS5 (the usual case). The
server must support HTTP range requests for search to work; `python3 -m http.server`
does not. Opening `index.html` from disk does not work either, because browsers
block `fetch` on `file://` pages.
