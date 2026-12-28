# Sofia culture calendar

The [calendar](https://georgilukanov.com/) is published by GitHub Pages. The [public prompt](https://georgilukanov.com/how/) includes the research method, public source directory and dated venue checklist. Readers can download the [standalone Python script](https://georgilukanov.com/how/render_culture_calendar.py) to turn their own dated Markdown reports into interactive calendars.

## Weekly update

Replace only `index.html` on `main` with the complete UTF-8 calendar. GitHub Actions adds the link to the generated homepage, renders `prompt.txt` into `how.html` and publishes the resulting pages, plain text and Python script. The original HTML can still be opened offline.

An assistant with command-line access can publish output from the Sofia calendar renderer using Python 3.9+ and an authenticated [GitHub CLI](https://cli.github.com/). The account needs permission to update repository contents. Keep credentials out of prompts and files.

```sh
python3 publish.py 'path/to/finished-calendar.html' --date YYYY-MM-DD
```

Substitute the original scan date in Sofia, even when the work finishes after midnight. Add `--check` to validate offline. Only run the publishing command after checking the rendered events, links, search and filters. The publisher checks the scan date, window, totals and common signs of private data. It expects this calendar's existing HTML structure.

The command updates only the remote `index.html`, skips identical files, refuses to replace a newer scan, then checks the live calendar and prompt. No local changes are staged. If verification times out, check [the deployment](https://github.com/HerrGeorg/georgilukanov.com/actions/workflows/pages.yml) before retrying the same command. A successful upload can precede a public update. Run `git pull --ff-only` in a clean checkout before editing the site locally.

## Editing the site

Edit `prompt.txt` for the public wording, `how.html` for the prompt page layout or `build.py` for link placement. The checklist is a dated starting point. Weekly uploads leave the prompt and script unchanged. Update these public files deliberately when the method changes. Keep venue check records, historical snapshots and private automation settings out of the repository. Preview the generated site locally with Python.

```sh
python3 build.py _site
python3 -m http.server --bind 127.0.0.1 --directory _site 8000
```

Open [the preview](http://127.0.0.1:8000/). Only the generated files in `_site` go to Pages. Everything committed to this repository is public.
