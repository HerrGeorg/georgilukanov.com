"""Validate and publish one finished Sofia calendar using the GitHub CLI."""
import argparse
import base64
import datetime as dt
import html
import json
from pathlib import Path
import re
import subprocess
import time
import urllib.request

from build import with_link

REPO = 'HerrGeorg/georgilukanov.com'
SITE = 'https://georgilukanov.com/'
AUTHOR = {'name': 'HerrGeorg', 'email': '56998652+HerrGeorg@users.noreply.github.com'}


def window_start(page):
    dates = re.findall(r'data-window-start="([0-9-]+)"', page)
    if len(dates) != 1:
        raise ValueError('Expected one calendar start date')
    return dt.date.fromisoformat(dates[0])


def validate(page, expected):
    """Catch stale, truncated or accidentally private input before any upload."""
    if re.search(r'file:/{2}|/Users/|/home/|localhost|127\.0\.0\.1|BEGIN [A-Z ]*PRIVATE KEY|github_pat_|gh[pousr]_[A-Za-z0-9]{30}', page, re.I):
        raise ValueError('Possible local reference or credential in calendar')
    start = window_start(page)
    if start != expected:
        raise ValueError(f'Expected scan date {expected}, got {start}')
    end = start + dt.timedelta(days=59)
    if f'data-window-end="{end}"' not in page or '<h1>Sofia culture calendar' not in page:
        raise ValueError('Expected the Sofia calendar with a full 60-day window')
    totals = re.search(r'(\d+) scheduled occurrences across (\d+) listings at (\d+) physical venues', page)
    venues = page.count('<section class="venue"')
    listings = page.count('<li class="event"')
    groups = re.findall(r'data-occurrences="([^"]+)"', page)
    if not venues or not listings or len(groups) != listings:
        raise ValueError('Empty or incomplete listings')
    occurrences = 0
    for group in groups:
        dates = json.loads(html.unescape(group))
        if not dates or not all(start <= dt.date.fromisoformat(item['date']) <= end for item in dates):
            raise ValueError('Empty or out-of-range schedule')
        occurrences += len(dates)
    if not totals or tuple(map(int, totals.groups())) != (occurrences, listings, venues):
        raise ValueError('Calendar totals do not match its contents')
    return with_link(page)


def github(path, *args, payload=None):
    command = ['gh', 'api', '--hostname', 'github.com', f'repos/{REPO}/{path}', *args]
    data = None
    if payload is not None:
        command.extend(['--method', 'PUT', '--input', '-'])
        data = json.dumps(payload).encode()
    return subprocess.run(command, input=data, stdout=subprocess.PIPE, check=True,
                          timeout=60).stdout.strip()


def update(page, checked):
    # Read and replace only index.html. GitHub rejects a concurrent change
    # to this file because the update must name its exact previous version.
    sha = github('git/trees/main', '--jq', '.tree[] | select(.path=="index.html") | .sha').decode()
    if not re.fullmatch(r'[a-f0-9]{40}', sha):
        raise ValueError('Cannot find the current index.html')
    previous = base64.b64decode(github('git/blobs/' + sha, '--jq', '.content')).decode('utf-8')
    if previous == page:
        print('Calendar already on GitHub. No commit needed.', flush=True)
        return
    if window_start(previous) > checked:
        raise ValueError('A newer calendar is already on GitHub')
    result = github('contents/index.html', '--jq', '.commit.html_url', payload={
        'branch': 'main', 'sha': sha, 'message': f'Publish Sofia calendar checked {checked}',
        'committer': AUTHOR, 'author': AUTHOR,
        'content': base64.b64encode(page.encode('utf-8')).decode('ascii'),
    })
    print('Submitted', result.decode(), flush=True)


def fetch(url):
    with urllib.request.urlopen(url + '?verify=' + str(time.time_ns()), timeout=15) as response:
        if not response.geturl().startswith(SITE):
            raise ValueError('Unexpected website redirect')
        return response.read().decode('utf-8')


def verify(expected):
    deadline = time.monotonic() + 240
    reason = 'Calendar does not match the submitted file'
    while True:
        try:
            if fetch(SITE) == expected:
                how = fetch(SITE + 'how/')
                if 'id="copy"' in how and 'id="prompt"' in how:
                    print('Verified live calendar and prompt at', SITE)
                    return
                reason = 'Prompt page missing or incomplete'
        except OSError as exc:
            reason = str(exc)
        if time.monotonic() >= deadline:
            raise ValueError('GitHub has the file, but live verification failed. ' + reason)
        time.sleep(10)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('calendar', type=Path, help='Finished HTML from the calendar renderer')
    parser.add_argument('--date', required=True, type=dt.date.fromisoformat, help='Scan date in Sofia, YYYY-MM-DD')
    parser.add_argument('--check', action='store_true', help='Validate offline without publishing')
    args = parser.parse_args()
    try:
        page = args.calendar.read_text(encoding='utf-8')
        expected = validate(page, args.date)
        print('Validated calendar for', args.date, flush=True)
        if not args.check:
            update(page, args.date)
            verify(expected)
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as error:
        parser.exit(1, f'Publication stopped. {error}\n')


if __name__ == '__main__':
    main()
