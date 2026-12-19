#!/usr/bin/env python3
"""Adds the days that are missing from logs/ for every channel in channels.json
and refreshes the lists of days the viewer reads. Safe to re-run at any time.

Each channel names the archive its new days come from ("source"):

  erisian   https://www.erisian.com.au/<channel>/  UTC, seconds, HTML
  gnusha    https://gnusha.org/<channel>/          US Pacific time, minutes, irssi text
  (none)    the channel is no longer logged anywhere

logs/checked.json records, per channel, the last day that has been looked at, so
that quiet days are not fetched again on every run.

Everything is converted to the plain-text format described in the README, in
UTC; joins, quits, nick and mode changes are dropped. Needs only the Python
standard library.
"""
import datetime
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
LOGS = ROOT / "logs"
UTC = datetime.timezone.utc


# Seconds to leave between two requests to the same host. gnusha.org asks for this in
# its robots.txt ("Crawl-delay: 10"); erisian.com.au sets no limit.
CRAWL_DELAY = {"gnusha.org": 10}
DEFAULT_DELAY = 1
last_request = {}  # host -> time of the last request to it


def fetch(url):
    """Returns the body as bytes, or None if the page does not exist."""
    request = urllib.request.Request(url, headers={"User-Agent": "irc-logs-update"})
    host = urllib.parse.urlsplit(url).hostname
    for attempt in range(3):
        wait = last_request.get(host, 0) + CRAWL_DELAY.get(host, DEFAULT_DELAY) - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        last_request[host] = time.monotonic()
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if attempt == 2:
                raise
        except OSError:
            if attempt == 2:
                raise


# ---- erisian.com.au ----

ERISIAN = "https://www.erisian.com.au"
LOG_LINE = re.compile(r'^.*<span class="cp">[0-9-]{10}T([0-9:]{8}) *</span>(.*)$')
TAG = re.compile(r"<[^>]*>")
TOPIC = re.compile(r'^([0-9:]{8}) \*\*\* ([^ ]+) changes topic to "?(.*[^"])"?$')
KICK = re.compile(r"^([0-9:]{8}) \*\*\* ([^ ]+ was kicked by .*)$")
OTHER_EVENT = re.compile(r"^[0-9:]{8} \*\*\* ")


def erisian_to_text(page):
    """Converts one day's HTML page to the log format; returns '' if it has no lines to keep."""
    lines = []
    for raw in page.split("\n"):
        m = LOG_LINE.match(raw)
        if not m:
            continue
        # strip the highlighting markup, then decode entities
        line = m.group(1) + " " + html.unescape(TAG.sub("", m.group(2)))
        line = TOPIC.sub(r"\1 -!- \2 changed the topic to: \3", line)
        line = KICK.sub(r"\1 -!- \2", line)
        if not OTHER_EVENT.match(line):  # joins, quits, nick and mode changes
            lines.append(line)
    text = "".join(line + "\n" for line in lines)
    # The pages are double-encoded (UTF-8 read as Latin-1); undo that if it yields valid UTF-8.
    try:
        return text.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text


def erisian_days(channel, last, today):
    """Yields (day, text) for the completed UTC days after `last`."""
    listing = fetch(f"{ERISIAN}/{channel}/")
    if listing is None:
        raise OSError("no such channel at erisian.com.au")
    for day in sorted(set(re.findall(r"log-(\d{4}-\d\d-\d\d)\.html", listing.decode("utf-8", "replace")))):
        if last < day < today:
            page = fetch(f"{ERISIAN}/{channel}/log-{day}.html")
            if page is not None:
                yield day, erisian_to_text(page.decode("utf-8", "replace"))


# ---- gnusha.org ----

GNUSHA = "https://gnusha.org"
PACIFIC = ZoneInfo("America/Los_Angeles")
# A file can run past midnight: "--- Day changed Thu Aug 17 2017", "--- Log opened Thu Dec 17 00:00:28 2026"
G_DAY = re.compile(r"^--- (?:Day changed|Log opened) \w{3} (\w{3}) +(\d{1,2}) (?:[\d:]+ )?(\d{4})$")
G_LINE = re.compile(r"^(\d\d):(\d\d) (.*)$")
G_MESSAGE = re.compile(r"^<[ @+%&~!]?([^>\s]+)> ?(.*)$")
G_ACTION = re.compile(r"^ \* (\S+) ?(.*)$")
G_TOPIC = re.compile(r"^-!- (\S+) changed the topic of \S+ to: (.*)$")
G_KICK = re.compile(r"^-!- (\S+) was kicked from \S+ by (\S+) \[(.*)\]$")
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def decode(raw):
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def gnusha_to_utc(files):
    """files: (day, bytes) of gnusha's per-day files, in order. Returns {UTC day: [lines]}.

    The times in those files are US Pacific wall-clock time with minute precision.
    """
    out = {}
    newest = None  # lines are in the order they were said; never let a clock change move one backwards
    for day, data in files:
        date = datetime.date.fromisoformat(day)
        for raw in data.split(b"\n"):
            line = decode(raw.rstrip(b"\r"))
            m = G_DAY.match(line)
            if m:
                if m.group(1) in MONTHS:
                    date = datetime.date(int(m.group(3)), MONTHS.index(m.group(1)) + 1, int(m.group(2)))
                continue
            m = G_LINE.match(line)
            if not m:
                continue
            rest = m.group(3)
            if x := G_MESSAGE.match(rest):
                body = f"<{x.group(1)}> {x.group(2)}"
            elif x := G_ACTION.match(rest):
                body = f"* {x.group(1)} {x.group(2)}"
            elif x := G_TOPIC.match(rest):
                body = f"-!- {x.group(1)} changed the topic to: {x.group(2)}"
            elif x := G_KICK.match(rest):
                body = f"-!- {x.group(1)} was kicked by {x.group(2)}" + (f" ({x.group(3)})" if x.group(3) else "")
            else:
                continue  # joins, quits, nick and mode changes
            local = datetime.datetime.combine(date, datetime.time(int(m.group(1)), int(m.group(2))), PACIFIC)
            utc = local.astimezone(UTC)
            if newest and utc < newest:
                utc = newest
            newest = utc
            out.setdefault(utc.date().isoformat(), []).append(f"{utc:%H:%M} {body}")
    return out


def gnusha_days(channel, last, today):
    """Yields (day, text) for the completed UTC days after `last`."""
    if not last:
        raise OSError("gnusha channels need at least one existing day to continue from")
    # UTC day D runs from the afternoon of Pacific day D-1 to the afternoon of Pacific day D.
    day = datetime.date.fromisoformat(last)
    end = datetime.date.fromisoformat(today)
    files = []
    while day <= end:
        data = fetch(f"{GNUSHA}/{channel}/{day.isoformat()}.log")
        if data is not None:
            files.append((day.isoformat(), data))
        day += datetime.timedelta(days=1)
    for utc_day, lines in sorted(gnusha_to_utc(files).items()):
        if last < utc_day < today:
            yield utc_day, "".join(line + "\n" for line in lines)


SOURCES = {"erisian": erisian_days, "gnusha": gnusha_days}


def main():
    channels = json.loads((ROOT / "channels.json").read_text())
    now = datetime.datetime.now(UTC).date()
    today = now.isoformat()  # today's log is still being written
    checked_file = LOGS / "checked.json"
    checked = json.loads(checked_file.read_text()) if checked_file.exists() else {}
    for channel in channels:
        name = channel["name"]
        directory = LOGS / name
        directory.mkdir(parents=True, exist_ok=True)
        have = sorted(p.stem for p in directory.glob("*/*.log"))
        # only look at days after the newest one we have, or have already looked at
        last = max(have[-1] if have else "", checked.get(name, ""))
        source = SOURCES.get(channel.get("source"))
        if source:
            try:
                for day, text in source(name, last, today):
                    if text:
                        path = directory / day[:4] / f"{day}.log"
                        path.parent.mkdir(exist_ok=True)
                        path.write_text(text, encoding="utf-8")
                        have.append(day)
                        print(f"{name} {day}")
                checked[name] = (now - datetime.timedelta(days=1)).isoformat()
            except OSError as e:
                print(f"{name}: {e}", file=sys.stderr)
        (directory / "index.txt").write_text("".join(d + "\n" for d in sorted(have)))
    checked_file.write_text(json.dumps(checked, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
