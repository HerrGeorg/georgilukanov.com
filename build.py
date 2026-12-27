"""Build the public site without editing the weekly source file."""
import argparse
import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LINK = '<a href="/how/">How this calendar is made</a>'


def with_link(page):
    if not re.search(r'</body>\s*</html>\s*$', page, re.I):
        raise ValueError("Incomplete calendar HTML")
    if LINK not in page:
        # Use the calendar's existing headline styles. A redesigned calendar
        # without that header gets a standalone link at the top instead.
        masthead = re.search(r'<header class="masthead">.*?(?=</div>\s*</header>)', page, re.S)
        if masthead:
            at = masthead.end()
            addition = f'<p>{LINK}</p>\n'
        else:
            body = re.search(r'<body\b[^>]*>', page, re.I)
            if not body:
                raise ValueError("Missing calendar body")
            at = body.end()
            addition = f'\n<nav style="padding: 1rem">{LINK}</nav>'
        page = page[:at] + addition + page[at:]
    if page.count(LINK) != 1:
        raise ValueError("Expected one link to the prompt")
    return page


def prompt_markup(prompt):
    # Keep the original line breaks in textContent for exact clipboard copies.
    parts = []
    for block in prompt.split('\n\n'):
        if block.startswith('• '):
            items = ''.join(f'<li>{html.escape(line)}</li>\n' for line in block.splitlines())
            parts.append('<ul>' + items.rstrip() + '</ul>')
        else:
            tag = 'h3' if len(block) < 65 and not block.endswith('.') else 'p'
            parts.append(f'<{tag}>{html.escape(block)}</{tag}>')
    return '\n\n'.join(parts)


def build(output):
    page = with_link((ROOT / 'index.html').read_text(encoding='utf-8'))
    prompt = (ROOT / 'prompt.txt').read_text(encoding='utf-8').strip()
    template = (ROOT / 'how.html').read_text(encoding='utf-8')
    if not prompt or template.count('{{prompt}}') != 1:
        raise ValueError('Missing public prompt or template placeholder')
    how = template.replace('{{prompt}}', prompt_markup(prompt))
    (output / 'how').mkdir(parents=True, exist_ok=True)
    (output / 'index.html').write_text(page, encoding='utf-8')
    (output / 'how/index.html').write_text(how, encoding='utf-8')
    (output / 'how/prompt.txt').write_text(prompt + '\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    target = parser.parse_args().output.resolve()
    if target == ROOT:
        parser.error('Choose a separate output directory')
    build(target)
