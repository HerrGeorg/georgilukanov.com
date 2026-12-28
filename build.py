"""Build the public site without editing the weekly source file."""
import argparse
import html
import re
import shutil
from pathlib import Path

SCRIPT = 'render_culture_calendar.py'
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


def inline(value):
    """Use the same escaping and link syntax as the calendar, plus inline code."""
    from render_culture_calendar import render_inline

    return ''.join(f'<code>{html.escape(part)}</code>' if i % 2 else render_inline(part)
                   for i, part in enumerate(value.split('`')))


def block_markup(block):
    lines = block.splitlines()
    if block.startswith('```'):
        return f'<pre><code>{html.escape(chr(10).join(lines[1:-1]))}</code></pre>'
    if block.startswith('### '):
        return f'<h4>{inline(block[4:])}</h4>'
    if block.startswith('|'):
        def row(line, tag):
            cells = line.strip('|').split('|')
            return '<tr>' + ''.join(f'<{tag}>{inline(cell.strip())}</{tag}>' for cell in cells) + '</tr>'
        header = row(lines[0], 'th')
        rows = ''.join(row(line, 'td') for line in lines[2:])
        return f'<table><thead>{header}</thead><tbody>{rows}</tbody></table>'
    if block.startswith(('- ', '1. ')):
        tag = 'ul' if block.startswith('- ') else 'ol'
        items = ''.join(f'<li>{inline(line.split(" ", 1)[1])}</li>' for line in lines)
        return f'<{tag}>{items}</{tag}>'
    return f'<p>{inline(block)}</p>'


def prompt_markup(prompt):
    # Keep the sample report's headings and blank lines inside its code block.
    sections = []
    for match in re.finditer(r'^```[^\n]*\n.*?^```$|^[^\n].*?(?=\n\n|\Z)', prompt, re.M | re.S):
        block = match[0]
        if block.startswith('# '):
            continue  # The page has its own title.
        if block.startswith('## '):
            sections.append((block[3:], []))
        else:
            sections[-1][1].append(block_markup(block))
    result = []
    for i, (title, blocks) in enumerate(sections, 1):
        opened = ' open' if i == 1 else ''
        result.append(f'<details{opened}><summary><span aria-hidden="true">{i:02d}</span>'
                      f'{html.escape(title)}</summary><div class="body">{"".join(blocks)}</div></details>')
    return '\n'.join(result)


def build(output):
    page = with_link((ROOT / 'index.html').read_text(encoding='utf-8'))
    prompt = (ROOT / 'prompt.txt').read_text(encoding='utf-8').strip()
    template = (ROOT / 'how.html').read_text(encoding='utf-8')
    if not prompt or any(template.count(tag) != 1 for tag in ('{{prompt}}', '{{original}}')):
        raise ValueError('Missing public prompt or template placeholder')
    how = template.replace('{{prompt}}', prompt_markup(prompt)).replace('{{original}}', html.escape(prompt + '\n'))
    (output / 'how').mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / SCRIPT, output / 'how' / SCRIPT)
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
