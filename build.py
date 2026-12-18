#!/usr/bin/env python3
"""Builds the generated parts of the website from the text logs.

usage: ./build.py [output-dir]      (default: _site)

Writes into the output directory, for every channel in channels.json:
  recent/<channel>.log          the newest days in one file, for the start page
  spam/<channel>.txt            the lines classified as spam: "YYYY-MM-DD 3 7-12 40"
  db/<channel>/db.sqlite3.NNN   the full-text search index, split into chunks
  db/<channel>/config.json      tells the page how to read the chunks

A search index is a SQLite database holding only an FTS5 index (no copy of the
text). The page reads the parts of it a query needs with HTTP range requests and
gets the matching lines themselves from the log files. For that, the rowid of
every indexed line says where the line is:

  rowid = ((days since 1970-01-01) * 100000 + line number in the day file) * 4 + bot + 2 * spam

where bot is 1 for lines written by one of the channel's "bots" in channels.json
and spam is 1 for lines classified as spam (see find_spam). The page can leave
either kind out of a search. index.html decodes this; keep the two in sync. Needs only the Python standard library (sqlite3 with FTS5).
"""
import collections
import datetime
import json
import re
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOGS = ROOT / "logs"
RECENT_DAYS = 7  # the start page shows this many days that have something to show
RECENT_MAX = 60  # ... but recent/<channel>.log never holds more days than this
FLOOD_LINES, FLOOD_NICKS, FLOOD_SHARE = 100, 10, 0.8  # see find_spam
COPY_NICKS, COPY_MIN_LETTERS = 3, 25
CHUNK = 10 * 1024 * 1024
PAGE_SIZE = 4096

# "HH:MM[:SS] <nick> text" | "HH:MM[:SS] * nick text" | "HH:MM[:SS] -!- text"
MESSAGE = re.compile(r"\d\d:\d\d(?::\d\d)? <[ @+%&~!]?([^>\s]+)> ?(.*)")
ACTION = re.compile(r"\d\d:\d\d(?::\d\d)? +\* (\S+) ?(.*)")
EVENT = re.compile(r"\d\d:\d\d(?::\d\d)? -!- (.*)")
# IRC formatting codes (colours, bold, ...) would otherwise break up words.
FORMATTING = re.compile(r"\x03\d{0,2}(?:,\d{1,2})?|[\x00-\x08\x0b-\x1f\x7f]")
EPOCH = datetime.date(1970, 1, 1)


def day_files(channel):
    return sorted((LOGS / channel).glob("*/*.log"), key=lambda p: p.name)


def parsed(channel):
    """Yields (day, line number, nick, text) for every log line of the channel; nick is '' for events."""
    for path in day_files(channel):
        with open(path, encoding="utf-8", errors="replace") as f:
            for n, line in enumerate(f, 1):
                line = FORMATTING.sub("", line.rstrip("\r\n"))
                if not line:
                    continue
                m = MESSAGE.fullmatch(line) or ACTION.fullmatch(line)
                if m:
                    nick, text = m.groups()
                else:
                    m = EVENT.fullmatch(line)
                    nick, text = "", m.group(1) if m else line
                yield path.stem, n, nick, text


def find_spam(channels):
    """Returns {channel: {day: set of line numbers}} of the lines that are spam.

    Only lines of throwaway nicks are considered: nicks that spoke in the channel on
    a single day and never again. Such a line is spam if
      - its channel was flooded that day: at least FLOOD_LINES lines from at least
        FLOOD_NICKS throwaway nicks, making up at least FLOOD_SHARE of the day; or
      - at least COPY_NICKS different throwaway nicks posted the same text on that
        day, in any of the channels. Nick variants such as "anna", "anna_" and
        "anna2" count as one nick, so somebody who reconnects and repeats a
        question is not affected.
    """
    days_of = collections.defaultdict(set)  # (channel, nick) -> days on which the nick spoke
    for channel in channels:
        for day, _, nick, _ in parsed(channel):
            if nick:
                days_of[channel, nick].add(day)
    throwaway = []  # (channel, day, line number, text key)
    posters = collections.defaultdict(set)  # (text key, day) -> nicks
    stats = collections.defaultdict(lambda: [0, 0, set()])  # (channel, day) -> lines, throwaway lines, nicks
    for channel in channels:
        for day, n, nick, text in parsed(channel):
            stat = stats[channel, day]
            stat[0] += 1
            if nick and len(days_of[channel, nick]) == 1:
                key = re.sub(r"[^a-z]+", "", text.lower())
                key = key if len(key) >= COPY_MIN_LETTERS else None
                throwaway.append((channel, day, n, key))
                stat[1] += 1
                stat[2].add(nick)
                if key:
                    posters[key, day].add(re.sub(r"[\d_`|\[\]^-]+$", "", nick).lower())
    spam = {channel: collections.defaultdict(set) for channel in channels}
    for channel, day, n, key in throwaway:
        lines, from_throwaway, nicks = stats[channel, day]
        flooded = from_throwaway >= FLOOD_LINES and len(nicks) >= FLOOD_NICKS and from_throwaway >= FLOOD_SHARE * lines
        if flooded or (key and len(posters[key, day]) >= COPY_NICKS):
            spam[channel][day].add(n)
    return spam


def ranges(numbers):
    """[3, 7, 8, 9, 40] -> "3 7-9 40" """
    out, numbers = [], sorted(numbers)
    start = prev = numbers[0]
    for n in numbers[1:] + [None]:
        if n != prev + 1:
            out.append(str(start) if start == prev else f"{start}-{prev}")
            start = n
        prev = n
    return " ".join(out)


def rows(channel, bots, spam):
    """Yields (rowid, nick, text) for every log line of the channel."""
    day = base = hidden = None
    for d, n, nick, text in parsed(channel):
        if d != day:
            day, base, hidden = d, (datetime.date.fromisoformat(d) - EPOCH).days * 100000, spam.get(d, ())
        yield (base + n) * 4 + (nick in bots) + 2 * (n in hidden), nick, text


def build_db(path, channel, bots, spam):
    db = sqlite3.connect(path, isolation_level=None)
    db.execute(f"PRAGMA page_size = {PAGE_SIZE}")
    db.execute("PRAGMA journal_mode = OFF")
    db.execute("PRAGMA synchronous = OFF")
    db.execute("CREATE VIRTUAL TABLE search USING fts5(nick, text, content='', tokenize='unicode61')")
    db.execute("BEGIN")
    count = db.executemany("INSERT INTO search(rowid, nick, text) VALUES (?, ?, ?)", rows(channel, bots, spam)).rowcount
    db.execute("COMMIT")
    db.execute("INSERT INTO search(search) VALUES ('optimize')")
    db.execute("VACUUM")
    db.close()
    return count


def build_channel(out, channel, bots, spam):
    (out / "spam").mkdir(exist_ok=True)
    (out / "spam" / f"{channel}.txt").write_text(
        "".join(f"{day} {ranges(spam[day])}\n" for day in sorted(spam)))

    # The start page shows the newest days; give it those in a single file. It hides bots and spam
    # by default, so go back far enough for RECENT_DAYS days that have other lines.
    files = day_files(channel)[-RECENT_MAX:]
    shown = 0
    for first in range(len(files) - 1, -1, -1):
        hidden = spam.get(files[first].stem, ())
        with open(files[first], encoding="utf-8", errors="replace") as f:
            for n, line in enumerate(f, 1):
                m = MESSAGE.fullmatch(line.rstrip("\r\n")) or ACTION.fullmatch(line.rstrip("\r\n"))
                if n not in hidden and not (m and m.group(1) in bots):
                    shown += 1
                    break
        if shown == RECENT_DAYS:
            break
    (out / "recent").mkdir(exist_ok=True)
    with open(out / "recent" / f"{channel}.log", "w", encoding="utf-8") as f:
        for path in files[first:] if files else []:
            text = path.read_text(encoding="utf-8", errors="replace")
            f.write(f"--- {path.stem}\n{text}" + ("" if text.endswith("\n") else "\n"))

    db_dir = out / "db" / channel
    db_dir.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "db.sqlite3"
        count = build_db(db, channel, bots, spam)
        size = db.stat().st_size
        chunks = 0
        with open(db, "rb") as f:
            while data := f.read(CHUNK):
                (db_dir / f"db.sqlite3.{chunks:03d}").write_bytes(data)
                chunks += 1
    (db_dir / "config.json").write_text(json.dumps({
        "serverMode": "chunked",
        "requestChunkSize": PAGE_SIZE,
        "databaseLengthBytes": size,
        "serverChunkSize": CHUNK,
        "urlPrefix": "db.sqlite3.",
        "suffixLength": 3,
        "cacheBust": datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d%H%M%S"),
    }, indent=2) + "\n")
    return count, size


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "_site")
    out.mkdir(parents=True, exist_ok=True)
    for generated in ("db", "recent", "spam"):
        shutil.rmtree(out / generated, ignore_errors=True)
    lines = total = 0
    channels = json.loads((ROOT / "channels.json").read_text())
    spam = find_spam([channel["name"] for channel in channels])
    for channel in channels:
        name = channel["name"]
        count, size = build_channel(out, name, set(channel.get("bots", [])), spam[name])
        marked = sum(len(v) for v in spam[name].values())
        print(f"{name}: {count} lines ({marked} spam), index {size / 1e6:.1f} MB")
        lines += count
        total += size
    print(f"total: {lines} lines, {total / 1e6:.0f} MB of search indexes in {out / 'db'}")


if __name__ == "__main__":
    main()
