#!/usr/bin/env python3
"""Render a dated Sofia culture Markdown report as a standalone HTML calendar.

Usage: python3 render_culture_calendar.py INPUT_MARKDOWN OUTPUT_HTML

Only the Python standard library is needed. The renderer supports the report's
headings, paragraphs, bullet lists, strong emphasis, and linked text (including
angle-bracketed and balanced-parenthesis link destinations). It validates all
links, venues, and list items before atomically replacing the output file.
"""

import argparse
import html
import json
import os
import re
import sys
import tempfile
import unicodedata
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit


CSS = """
:root {
  color-scheme: light;
  --page: #f3f1ec;
  --paper: #fffefa;
  --ink: #263331;
  --muted: #596964;
  --accent: #145e54;
  --accent-dark: #0c4038;
  --rule: #e2e4dc;
  --date: #274c45;
  --focus: #a1692b;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif;
  font-size: 16px;
  scroll-behavior: smooth;
}
*, *::before, *::after { box-sizing: border-box; }
body { margin: 0; background: var(--page); color: var(--ink); line-height: 1.65; }
a { color: var(--accent); text-decoration-thickness: .075em; text-underline-offset: .2em; }
a:hover { color: var(--accent-dark); }
a:focus-visible, input:focus-visible, button:focus-visible, summary:focus-visible { outline: 2px solid var(--focus); outline-offset: 3px; }
.masthead { padding: clamp(2.2rem, 5vw, 4.7rem) max(1.2rem, calc((100% - 1220px)/2)); background: #e4e9e1; border-bottom: 1px solid #d5dfd3; }
.masthead-inner { max-width: 980px; }
.masthead h1 { margin: 0 0 .65rem; font-family: Georgia, "Times New Roman", serif; font-weight: 400; font-size: clamp(2.2rem, 5.2vw, 4.5rem); letter-spacing: -.045em; line-height: 1.07; color: #1d4037; }
.masthead p { margin: .5rem 0 0; max-width: 80ch; font-size: .99rem; color: var(--muted); }
.masthead p:first-of-type { font-size: clamp(1.04rem, 2vw, 1.25rem); color: var(--accent-dark); }
.layout { display: grid; grid-template-columns: minmax(0, 1fr) 280px; gap: clamp(1.2rem, 3vw, 2.8rem); max-width: 1280px; margin: auto; padding: 2rem clamp(1.15rem, 3vw, 2.65rem) 4rem; align-items: start; }
main { min-width: 0; }
.calendar-controls { margin: 0 0 1.65rem; padding: 1.12rem 1.25rem 1rem; background: #eaf0e8; border: 1px solid #d8e1d4; border-radius: .75rem; }
.view-buttons { display: flex; flex-wrap: wrap; gap: .35rem; margin-bottom: .95rem; }
.calendar-controls button { font: inherit; font-size: .88rem; font-weight: 650; color: var(--accent-dark); background: #fffefa; border: 1px solid #c8d6ca; padding: .5rem .85rem; border-radius: .35rem; cursor: pointer; }
.calendar-controls button:hover { background: #dce7da; }
.view-buttons button[aria-pressed="true"] { color: #fff; background: var(--accent); border-color: var(--accent); }
.date-filters { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)) auto; align-items: end; gap: .75rem; }
.date-filters label { display: grid; gap: .28rem; min-width: 0; font-size: .84rem; font-weight: 650; color: var(--accent-dark); }
.date-filters input { width: 100%; min-width: 0; padding: .48rem .6rem; font: inherit; font-size: .93rem; color: var(--ink); background: #fff; border: 1px solid #c8d6ca; border-radius: .35rem; }
.calendar-status { color: var(--muted); font-size: .85rem; line-height: 1.45; margin: .8rem 0 0; }
.calendar-empty { background: var(--paper); border: 1px solid #dde2d8; border-radius: .75rem; padding: 1.05rem 1.25rem; margin: 0 0 1.2rem; }
.section-heading { color: #315349; font-family: Georgia, "Times New Roman", serif; font-weight: 400; font-size: clamp(1.8rem, 3vw, 2.5rem); line-height: 1.2; margin: 0 0 1.2rem; letter-spacing: -.025em; }
.venue { margin: 0 0 1.12rem; padding: 1.25rem 1.55rem .1rem; border: 1px solid #dde2d8; background: var(--paper); border-radius: .75rem; scroll-margin-top: 1rem; }
.venue h3 { margin: 0 0 .45rem; color: #203d35; font-size: 1.28rem; font-weight: 675; line-height: 1.35; letter-spacing: -.025em; overflow-wrap: anywhere; }
.venue:target { border-color: #9fb7a6; box-shadow: 0 0 0 3px #dce5d8; }
.event-list { padding: 0; margin: 0; list-style: none; }
.event { padding: .8rem 0 .85rem; border-top: 1px solid var(--rule); font-size: .97rem; line-height: 1.62; overflow-wrap: anywhere; scroll-margin-top: 1.25rem; }
.event:target { background: #eaf0e8; border-color: #9fb7a6; outline: 3px solid #eaf0e8; border-radius: .2rem; }
.event-title { font-weight: 690; }
.event-title a { color: var(--accent); text-decoration-thickness: 1px; }
.event-dates { color: var(--date); font-weight: 700; font-variant-numeric: tabular-nums; }
.event p, .note-list p { margin: .4rem 0; }
.calendar-day { margin: 0 0 1.12rem; padding: 1.25rem 1.55rem .1rem; background: var(--paper); border: 1px solid #dde2d8; border-radius: .75rem; scroll-margin-top: 1rem; }
.calendar-day h3 { margin: 0 0 .45rem; color: #203d35; font-size: 1.28rem; font-weight: 675; line-height: 1.35; letter-spacing: -.025em; }
.occurrence-list { padding: 0; margin: 0; list-style: none; }
.occurrence-entry { padding: .8rem 0 .85rem; border-top: 1px solid var(--rule); font-size: .97rem; line-height: 1.62; overflow-wrap: anywhere; }
.occurrence-meta { display: flex; align-items: baseline; flex-wrap: wrap; gap: .25rem .7rem; font-size: .86rem; margin-bottom: .22rem; }
.occurrence-meta time { color: var(--date); font-size: .98rem; font-weight: 700; font-variant-numeric: tabular-nums; }
.occurrence-note { color: var(--muted); }
.occurrence-meta a { font-weight: 650; }
[hidden] { display: none !important; }
.document-section { margin: 3rem 0 0; padding: 1.5rem 1.55rem; background: var(--paper); border: 1px solid #dde2d8; border-radius: .75rem; scroll-margin-top: 1rem; }
.document-section .section-heading { margin-bottom: 1.2rem; }
.document-section h3 { color: #203d35; font-size: 1.2rem; margin: 1.55rem 0 .45rem; line-height: 1.4; }
.document-section p { margin: .75rem 0; }
.group-label { color: var(--accent-dark); margin-top: 1.2rem !important; }
.note-list { margin: .55rem 0 .85rem; padding-left: 1.25rem; }
.note-list li { padding: .22rem 0 .3rem .1rem; overflow-wrap: anywhere; }
.note-list li::marker { color: #819890; }
.sidebar { position: sticky; top: 1rem; align-self: start; max-height: calc(100dvh - 2rem); overflow: auto; padding: 1rem; background: #eaf0e8; border: 1px solid #d8e1d4; border-radius: .75rem; scrollbar-width: thin; }
.sidebar h2, .mobile-nav summary { margin: 0 0 .85rem; font-weight: 700; font-size: 1.03rem; color: var(--accent-dark); }
.section-links { display: grid; gap: .22rem; padding-bottom: .85rem; margin-bottom: .9rem; border-bottom: 1px solid #cdd9ce; }
.section-links a { display: block; padding: .25rem .4rem; text-decoration: none; color: var(--accent-dark); font-size: .9rem; font-weight: 650; line-height: 1.4; border-radius: .3rem; }
.venue-search { width: 100%; padding: .55rem .7rem; font: inherit; font-size: .88rem; color: var(--ink); background: #fff; border: 1px solid #c8d6ca; border-radius: .35rem; }
.venue-search::placeholder { color: #71817a; }
.venue-links { list-style: none; margin: .65rem 0 0; padding: 0; }
.venue-links a { display: flex; justify-content: space-between; align-items: baseline; gap: .5rem; border-radius: .32rem; padding: .36rem .4rem; font-size: .86rem; line-height: 1.35; color: #31554a; text-decoration: none; }
.section-links a:hover, .venue-links a:hover { background: #dce7da; color: var(--accent-dark); }
.venue-links a span:first-child { overflow-wrap: anywhere; }
.venue-count { color: #6a8175; font-variant-numeric: tabular-nums; font-size: .76rem; flex-shrink: 0; }
.search-status { margin: .65rem .4rem .1rem; color: var(--muted); font-size: .79rem; line-height: 1.4; }
.search-status:empty { margin: 0; }
.search-results { list-style: none; margin: .1rem 0 .55rem .65rem; padding-left: .4rem; border-left: 1px solid #c8d6ca; }
.search-results a { display: block; font-size: .82rem; padding: .33rem .4rem; color: #315349; overflow-wrap: anywhere; }
.venue-links [hidden] { display: none; }
.mobile-nav { display: none; }
.back-top { display: inline-block; margin: 1.65rem 0 0; padding: .35rem .7rem; border: 1px solid #d5ddd1; border-radius: .38rem; font-weight: 650; font-size: .86rem; text-decoration: none; }
.sr-only { position: absolute; width: 1px; height: 1px; margin: -1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; }
@media (max-width: 900px) {
  .layout { grid-template-columns: 1fr; padding-top: 1.1rem; }
  .sidebar { display: none; }
  .mobile-nav { display: block; margin: 0 0 1.45rem; padding: .8rem 1rem; border: 1px solid #d8e1d4; background: #eaf0e8; border-radius: .6rem; }
  .mobile-nav summary { margin: 0; cursor: pointer; }
  .mobile-nav[open] summary { margin: 0 0 .85rem; }
  .mobile-nav .venue-links { max-height: 45vh; overflow: auto; }
  .venue-links a { padding: .5rem .35rem; }
}
@media (max-width: 520px) {
  .venue, .calendar-day { padding: 1rem 1rem .1rem; border-radius: .55rem; }
  .calendar-controls { padding: 1rem; }
  .date-filters { grid-template-columns: 1fr 1fr; gap: .55rem; }
  .date-filters button { justify-self: start; grid-column: 1 / -1; }
  .document-section { padding: 1rem; border-radius: .55rem; }
  .masthead { padding-top: 2.3rem; padding-bottom: 2.1rem; }
  .venue h3 { font-size: 1.17rem; }
  .event, .occurrence-entry { font-size: .95rem; }
}
@media (prefers-reduced-motion: reduce) { :root { scroll-behavior: auto; } }
@media print {
  :root { font-size: 11pt; }
  body { background: #fff; color: #000; }
  .masthead { padding: 0 0 1rem; background: #fff; }
  .masthead h1 { font-size: 24pt; }
  .layout { display: block; padding: .9rem 0 0; }
  .sidebar, .mobile-nav, .calendar-controls, .back-top, .skip-link { display: none; }
  .venue, .calendar-day, .document-section { background: #fff; border: 0; border-radius: 0; padding: 0; margin: 1rem 0; }
  .venue h3, .calendar-day h3, .document-section h3, .section-heading { break-after: avoid; }
  .event, .occurrence-entry, .note-list li { break-inside: avoid; }
  a { color: #234e44; }
}
"""

NAV_SCRIPT = r"""
// Bulgarian's standard transliteration and widely used alternative spellings.
const transliteration = {
  а: 'a', б: 'b', в: 'v', г: 'g', д: 'd', е: 'e', ж: 'zh', з: 'z',
  и: 'i', й: 'y', к: 'k', л: 'l', м: 'm', н: 'n', о: 'o', п: 'p',
  р: 'r', с: 's', т: 't', у: 'u', ф: 'f', х: 'h', ц: 'ts', ч: 'ch',
  ш: 'sh', щ: 'sht', ъ: 'a', ь: 'y', ю: 'yu', я: 'ya'
};
const alternateTransliteration = { ...transliteration, й: 'i', ь: 'i', ю: 'iu', я: 'ia' };

function searchForms(value) {
  const text = value.normalize('NFC').toLocaleLowerCase('bg').replace(/ия(?=$|[^\p{L}])/gu, 'ia');
  const forms = [];
  for (const letters of [transliteration, alternateTransliteration]) {
    for (const hardSign of ['a', 'u']) {
      const form = text
        .replace(/[а-я]/g, letter => letter === 'ъ' ? hardSign : letters[letter])
        .normalize('NFKD')
        .replace(/\p{M}+/gu, '')
        .replace(/[^\p{L}\p{N}]+/gu, ' ')
        .trim();
      // Retain the literal spelling and allow a hard Latin c to match Bulgarian к.
      forms.push(form, form.replace(/c(?![ehiy])/g, 'k'));
    }
  }
  return [...new Set(forms)];
}

function searchIndex(value) {
  return searchForms(value).join(' ')
    .replace(/\b(?:lyumier|liumier|lumier|lumiere)\b/g, '$& lumiere lumier lyumier liumier')
    .replace(/\bkino\s*[ck]ult\b/g, '$& kinocult kinokult kino cult kino kult');
}

function queryTerms(value) {
  return searchForms(value).filter(Boolean).map(form => form.split(' '));
}

function matches(index, queries) {
  return queries.some(terms => terms.every(term => index.includes(term)));
}

// Build one index before any filtering, including organiser and source details.
const calendarVenues = new Map(
  Array.from(document.querySelectorAll('#calendar .venue'), venue => {
    const title = venue.querySelector('h3').textContent.trim();
    const index = searchIndex(title);
    const events = Array.from(venue.querySelectorAll('.event'), event => ({
      id: event.id,
      node: event,
      title: (event.querySelector('.event-title') || event).textContent.trim(),
      index: index + ' ' + searchIndex(event.textContent),
      dateBlock: event.querySelector('.event-dates'),
      dateText: event.querySelector('.event-dates').textContent,
      occurrences: JSON.parse(event.dataset.occurrences)
    }));
    return [venue.id, { node: venue, title, events }];
  })
);

const navigations = Array.from(document.querySelectorAll('[data-venue-navigation]'), navigation => {
  const search = navigation.querySelector('input');
  const status = navigation.querySelector('.search-status');
  const venues = Array.from(navigation.querySelectorAll('.venue-links > li'), node => {
    const venue = calendarVenues.get(node.querySelector('a').getAttribute('href').slice(1));
    const results = document.createElement('ul');
    results.className = 'search-results';
    results.hidden = true;
    node.append(results);
    return { node, venue, results, count: node.querySelector('.venue-count') };
  });
  if (navigation.tagName === 'DETAILS') {
    navigation.addEventListener('click', event => {
      if (event.target.closest('a')) navigation.removeAttribute('open');
    });
  }
  return { search, status, venues };
});

const controls = document.querySelector('.calendar-controls');
const startDate = document.getElementById('calendar-date-start');
const endDate = document.getElementById('calendar-date-end');
const status = document.getElementById('calendar-status');
const empty = document.getElementById('calendar-empty');
const venueView = document.getElementById('calendar');
const dateView = document.getElementById('chronological-calendar');
const days = document.getElementById('calendar-days');
const viewButtons = [...controls.querySelectorAll('[data-calendar-view]')];
const windowStart = controls.dataset.windowStart;
const windowEnd = controls.dataset.windowEnd;
const formatDate = new Intl.DateTimeFormat('en-GB', {
  weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'
});
const sofiaDateFormatter = new Intl.DateTimeFormat('en-CA', {
  year: 'numeric', month: '2-digit', day: '2-digit', timeZone: 'Europe/Sofia'
});
let query = '';
let view = 'venue';
let defaultStart = '';

function displayDate(value) {
  return formatDate.format(new Date(value + 'T00:00:00Z'));
}

function todayInSofia() {
  const parts = Object.fromEntries(sofiaDateFormatter.formatToParts(new Date())
    .map(({ type, value }) => [type, value]));
  return parts.year + '-' + parts.month + '-' + parts.day;
}

function renderByDate() {
  const occurrences = [];
  for (const venue of calendarVenues.values()) {
    for (const event of venue.events) {
      for (const occurrence of event.visibleOccurrences) {
        occurrences.push({ venue, event, occurrence });
      }
    }
  }
  occurrences.sort((a, b) => a.occurrence.date.localeCompare(b.occurrence.date)
    || (a.occurrence.time || '99:99').localeCompare(b.occurrence.time || '99:99'));

  const fragment = document.createDocumentFragment();
  let day = '';
  let list;
  for (const { venue, event, occurrence } of occurrences) {
    if (day !== occurrence.date) {
      day = occurrence.date;
      const section = document.createElement('section');
      section.className = 'calendar-day';
      section.id = 'day-' + day;
      const heading = document.createElement('h3');
      heading.textContent = displayDate(day);
      list = document.createElement('ul');
      list.className = 'occurrence-list';
      section.append(heading, list);
      fragment.append(section);
    }

    // Keep the original title link, all source links and descriptive details.
    const row = event.node.cloneNode(true);
    row.className = 'occurrence-entry';
    row.removeAttribute('id');
    row.removeAttribute('tabindex');
    row.removeAttribute('data-occurrences');
    row.removeAttribute('hidden');
    row.querySelector('.event-dates').remove();
    for (const link of row.querySelectorAll('[data-source-link]')) {
      link.removeAttribute('data-source-link');
      link.setAttribute('data-occurrence-source-link', '');
    }

    const meta = document.createElement('div');
    meta.className = 'occurrence-meta';
    const start = document.createElement('time');
    start.dateTime = occurrence.date + (occurrence.time ? 'T' + occurrence.time : '');
    start.textContent = occurrence.time || 'Time unpublished';
    const venueLink = document.createElement('a');
    venueLink.href = '#' + venue.node.id;
    venueLink.textContent = venue.title;
    meta.append(start, venueLink);
    const notes = occurrence.notes.replace(/^\(time unpublished\)$/i, '');
    if (notes) {
      const note = document.createElement('span');
      note.className = 'occurrence-note';
      note.textContent = notes;
      meta.append(note);
    }
    row.prepend(meta);
    list.append(row);
  }
  days.replaceChildren(fragment);
}

function selectView(next) {
  view = next;
  venueView.hidden = view !== 'venue';
  dateView.hidden = view !== 'date';
  for (const button of viewButtons) {
    button.setAttribute('aria-pressed', String(button.dataset.calendarView === view));
  }
  applyFilters();
}

function updateNavigation(filterActive, showResults) {
  for (const { status, venues } of navigations) {
    let matchedEvents = 0;
    let matchedVenues = 0;
    for (const { node, venue, results, count } of venues) {
      const events = venue.events.filter(event => event.visibleOccurrences.length);
      node.hidden = filterActive && events.length === 0;
      count.textContent = events.length;
      count.setAttribute('aria-label', events.length + (filterActive ? ' matching listings' : ' listings'));
      results.replaceChildren();
      results.hidden = !showResults || node.hidden;
      if (showResults && events.length) {
        matchedVenues += 1;
        matchedEvents += events.length;
        for (const event of events) {
          const item = document.createElement('li');
          const link = document.createElement('a');
          link.href = '#' + event.id;
          link.textContent = event.title;
          item.append(link);
          results.append(item);
        }
      }
    }
    status.textContent = !showResults ? ''
      : matchedEvents === 0 ? 'No matching venues or events.'
      : matchedEvents + (matchedEvents === 1 ? ' event at ' : ' events at ')
        + matchedVenues + (matchedVenues === 1 ? ' venue.' : ' venues.');
  }
}

function applyFilters() {
  const queries = queryTerms(query);
  const explicitDates = Boolean(startDate.value || endDate.value);
  const showUpcoming = view === 'date' && !explicitDates;
  defaultStart = showUpcoming ? todayInSofia() : '';
  const from = defaultStart || startDate.value || endDate.value;
  const through = showUpcoming ? windowEnd : (endDate.value || startDate.value);
  const dateActive = Boolean(from);
  const filterActive = dateActive || queries.length > 0;
  const reversed = explicitDates && from > through;
  const outside = dateActive && (through < windowStart || from > windowEnd);
  let occurrenceCount = 0;
  let listingCount = 0;
  let venueCount = 0;

  for (const venue of calendarVenues.values()) {
    let venueMatches = false;
    for (const event of venue.events) {
      const textMatches = !queries.length || matches(event.index, queries);
      event.visibleOccurrences = textMatches && !reversed && !outside
        ? event.occurrences.filter(occurrence => !dateActive || (occurrence.date >= from && occurrence.date <= through))
        : [];
      event.node.hidden = event.visibleOccurrences.length === 0;
      if (!event.node.hidden) {
        venueMatches = true;
        occurrenceCount += event.visibleOccurrences.length;
        listingCount += 1;
      }
      event.dateBlock.textContent = dateActive && event.visibleOccurrences.length
        ? event.visibleOccurrences.map(occurrence => occurrence.label).join(' · ')
          + (event.dateText.endsWith('.') ? '.' : '')
        : event.dateText;
    }
    venue.node.hidden = !venueMatches;
    if (venueMatches) venueCount += 1;
  }

  let message = occurrenceCount + (occurrenceCount === 1 ? ' occurrence across ' : ' occurrences across ')
    + listingCount + (listingCount === 1 ? ' listing at ' : ' listings at ')
    + venueCount + (venueCount === 1 ? ' venue.' : ' venues.');
  if (reversed) {
    message = 'Choose an end date on or after the start date.';
  } else if (outside) {
    message = showUpcoming
      ? 'No upcoming events in this report. Its coverage ended on ' + displayDate(windowEnd) + '.'
      : 'The selected dates are outside this report’s coverage.';
  } else if (!occurrenceCount) {
    message = 'No matching scheduled events.';
  }
  if (showUpcoming && !outside) {
    message = 'From today (' + displayDate(defaultStart) + ') onwards. ' + message;
  }
  if (explicitDates && !reversed && !outside && (from < windowStart || through > windowEnd)) {
    message += ' Dates outside the report’s coverage are excluded.';
  }
  status.textContent = message;
  empty.hidden = occurrenceCount > 0;
  empty.textContent = message;
  updateNavigation(filterActive, explicitDates || queries.length > 0);
  if (view === 'date') renderByDate();
}

for (const { search } of navigations) {
  search.addEventListener('input', () => {
    query = search.value;
    for (const other of navigations) other.search.value = query;
    applyFilters();
  });
}
for (const input of [startDate, endDate]) input.addEventListener('input', applyFilters);
for (const button of viewButtons) {
  button.addEventListener('click', () => selectView(button.dataset.calendarView));
}
document.getElementById('calendar-clear-dates').addEventListener('click', () => {
  startDate.value = '';
  endDate.value = '';
  applyFilters();
});
function refreshLocalDate() {
  if (defaultStart && defaultStart !== todayInSofia()) applyFilters();
}
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) refreshLocalDate();
});
setInterval(refreshLocalDate, 60000);
document.addEventListener('click', event => {
  const href = event.target.closest('a')?.getAttribute('href') || '';
  if (href === '#calendar' || href.startsWith('#venue-') || href.startsWith('#event-venue-')) {
    if (view !== 'venue') selectView('venue');
  } else if (href === '#chronological-calendar' && view !== 'date') {
    selectView('date');
  }
});
const startsAtVenue = /^#(?:calendar$|venue-|event-venue-)/.test(window.location.hash);
selectView(startsAtVenue ? 'venue' : 'date');
"""


@dataclass
class Section:
    title: str
    lines: list


@dataclass
class Venue:
    title: str
    anchor: str
    lines: list

    @property
    def count(self):
        return sum(line.startswith('- ') for line in self.lines)


def balanced_end(text, start, opening, closing):
    """Find the corresponding closing delimiter, including nested delimiters."""
    depth = 1
    index = start + 1
    while index < len(text):
        character = text[index]
        if character == '\\':
            index += 2
            continue
        if character == opening:
            depth += 1
        elif character == closing:
            depth -= 1
            if depth == 0:
                return index
        index += 1
    return None


def parse_link(text, start):
    if start >= len(text) or text[start] != '[':
        return None
    label_end = balanced_end(text, start, '[', ']')
    if label_end is None or text[label_end + 1:label_end + 2] != '(':
        return None
    url_start = label_end + 2
    if text[url_start:url_start + 1] == '<':
        url_end = text.find('>', url_start + 1)
        if url_end == -1 or text[url_end + 1:url_end + 2] != ')':
            return None
        url = text[url_start + 1:url_end]
        end = url_end + 2
    else:
        url_end = balanced_end(text, label_end + 1, '(', ')')
        if url_end is None:
            return None
        url = text[url_start:url_end]
        end = url_end + 1
    if not url:
        return None
    # Markdown escapes permit literal brackets and parentheses in a URL.
    url = re.sub(r'\\([\\()\[\]<>])', r'\1', url)
    if urlsplit(url).scheme.lower() not in ('', 'http', 'https', 'mailto', 'tel', 'file'):
        raise ValueError(f'Unsupported link scheme in report: {url}')
    return text[start + 1:label_end], url, end


def markdown_links(text):
    links = []
    index = 0
    while index < len(text):
        if text[index] == '[':
            link = parse_link(text, index)
            if link:
                _, url, index = link
                links.append(url)
                continue
        index += 1
    return links


def render_inline(text, event=False):
    """Render the Markdown inline syntax produced by the culture scan."""
    pieces = []
    index = 0
    while index < len(text):
        if text.startswith('**', index):
            end = text.find('**', index + 2)
            if end != -1:
                content = text[index + 2:end]
                class_name = ''
                if event and index == 0 and content.startswith('['):
                    class_name = ' class="event-title"'
                elif event and re.match(r'\d{4}-\d{2}-\d{2}\b', content):
                    class_name = ' class="event-dates"'
                pieces.append(f'<strong{class_name}>{render_inline(content)}</strong>')
                index = end + 2
                continue
        if text[index] == '[':
            link = parse_link(text, index)
            if link:
                label, url, index = link
                pieces.append(
                    '<a data-source-link href="' + html.escape(url, quote=True) +
                    '" target="_blank" rel="noopener noreferrer">' +
                    render_inline(label) + '</a>'
                )
                continue
        if text[index] == '\\' and index + 1 < len(text) and text[index + 1] in '\\*[]()<>':
            index += 1
        pieces.append(html.escape(text[index], quote=False))
        index += 1
    return ''.join(pieces)


def parse_report(text):
    title = None
    introduction = []
    sections = []
    current = None
    for line in text.splitlines():
        if title is None and line.startswith('# '):
            title = line[2:].strip()
        elif line.startswith('## '):
            current = Section(line[3:].strip(), [])
            sections.append(current)
        elif current is None:
            introduction.append(line)
        else:
            current.lines.append(line)
    if not title:
        raise ValueError('The report is missing its title heading.')
    return title, introduction, sections


def anchor_slug(title):
    text = unicodedata.normalize('NFKC', title).casefold()
    return re.sub(r'[^\w]+', '-', text).strip('-') or 'section'


def extract_calendar(sections):
    full = next((section for section in sections if section.title.casefold() == 'full upcoming calendar'), None)
    remaining = []
    venues = []
    calendar_intro = []
    if full:
        current = None
        for line in full.lines:
            if line.startswith('### '):
                current = Section(line[4:].strip(), [])
                venues.append(current)
            elif current:
                current.lines.append(line)
            else:
                calendar_intro.append(line)
        remaining = [section for section in sections if section is not full]
    else:
        # The older baseline used one level-two heading per physical venue.
        for section in sections:
            bullets = [line for line in section.lines if line.startswith('- ')]
            if bullets and all(line.startswith('- **[') for line in bullets):
                venues.append(section)
            else:
                remaining.append(section)
    if not venues:
        raise ValueError('No venue sections found in the full calendar.')
    counts = Counter()
    entries = []
    for venue in venues:
        slug = 'venue-' + anchor_slug(venue.title)
        counts[slug] += 1
        anchor = slug if counts[slug] == 1 else f'{slug}-{counts[slug]}'
        entries.append(Venue(venue.title, anchor, venue.lines))
    return entries, calendar_intro, remaining


def listing_occurrences(value):
    """Extract the single bold schedule from a full-calendar listing."""
    schedules = re.findall(r'\*\*(\d{4}-\d{2}-\d{2}\b[^\n]*?)\*\*', value)
    if len(schedules) != 1:
        raise ValueError(f'Expected one bold date schedule in listing: {value[:120]}')
    occurrences = []
    for label in schedules[0].removesuffix('.').split(' · '):
        match = re.fullmatch(r'(\d{4}-\d{2}-\d{2})(?: (\d{2}:\d{2}))?((?: \([^()]+\))*)', label)
        if not match:
            raise ValueError(f'Invalid calendar occurrence: {label}')
        day, start_time, notes = match.groups()
        date.fromisoformat(day)
        if start_time:
            time.fromisoformat(start_time)
        occurrences.append({
            'date': day,
            'time': start_time,
            'notes': notes.strip(),
            'label': label,
        })
    return occurrences


def report_coverage(introduction, schedules):
    """Read the report's inclusive window, checking every scheduled date."""
    dates = [occurrence['date'] for schedule in schedules for occurrence in schedule]
    if not dates:
        raise ValueError('The calendar contains no scheduled occurrences.')
    header = ' '.join(introduction)
    match = re.search(
        r'(\d+)-day window\s*·\s*(\d{1,2} [A-Za-z]+ \d{4})\s*[–—]\s*'
        r'(\d{1,2} [A-Za-z]+ \d{4})\s*,\s*inclusive',
        header, re.IGNORECASE,
    )
    if match:
        day_count, first, last = match.groups()
        first_date = datetime.strptime(first, '%d %B %Y').date()
        last_date = datetime.strptime(last, '%d %B %Y').date()
        if (last_date - first_date).days + 1 != int(day_count):
            raise ValueError('The report’s stated date window length is incorrect.')
        start, end = first_date.isoformat(), last_date.isoformat()
    elif re.search(r'\b\d+-day window\b', header, re.IGNORECASE):
        raise ValueError('The report’s inclusive date window could not be parsed.')
    else:
        start, end = min(dates), max(dates)
    if any(not start <= day <= end for day in dates):
        raise ValueError('The calendar contains dates outside its stated coverage.')
    return start, end


def validate_summary(introduction, schedules, venue_count):
    header = ' '.join(introduction)
    summary = re.search(
        r'([\d,]+) scheduled occurrences across ([\d,]+) listings at ([\d,]+) (?:physical )?venues',
        header,
    )
    if summary:
        expected = tuple(int(value.replace(',', '')) for value in summary.groups())
        actual = sum(len(schedule) for schedule in schedules), len(schedules), venue_count
        if expected != actual:
            raise ValueError('The rendered occurrence, listing or venue count does not match the report summary.')
    elif 'scheduled occurrences' in header:
        raise ValueError('The report’s occurrence count summary could not be parsed.')


def render_blocks(lines, event_anchor=None, group_labels=False):
    content = []
    bullets = []
    paragraph = []
    event_number = 0

    def flush_paragraph():
        if not paragraph:
            return
        value = ' '.join(paragraph)
        class_name = ' class="group-label"' if group_labels and re.fullmatch(r'\*\*.+\*\*', value) else ''
        content.append(f'<p{class_name}>{render_inline(value)}</p>')
        paragraph.clear()

    def flush_list():
        nonlocal event_number
        if not bullets:
            return
        list_class = 'event-list' if event_anchor else 'note-list'
        items = []
        for value in bullets:
            attributes = ''
            if event_anchor:
                event_number += 1
                identifier = html.escape(f'event-{event_anchor}-{event_number}', quote=True)
                schedule = html.escape(json.dumps(listing_occurrences(value), ensure_ascii=False), quote=True)
                attributes = f' class="event" id="{identifier}" tabindex="-1" data-occurrences="{schedule}"'
            items.append(f'<li{attributes}>{render_inline(value, event=bool(event_anchor))}</li>')
        content.append(f'<ul class="{list_class}">\n' + '\n'.join(items) + '\n</ul>')
        bullets.clear()

    for line in lines:
        if not line.strip():
            flush_paragraph()
            flush_list()
        elif line.startswith('- '):
            flush_paragraph()
            bullets.append(line[2:])
        elif line.startswith('### '):
            flush_paragraph()
            flush_list()
            content.append(f'<h3>{render_inline(line[4:])}</h3>')
        else:
            flush_list()
            paragraph.append(line.strip())
    flush_paragraph()
    flush_list()
    return '\n'.join(content)


def render_navigation(venues, other_sections, mobile=False):
    links = ['<a href="#calendar">Full upcoming calendar</a>', '<a href="#chronological-calendar">Calendar by date</a>']
    links.extend(f'<a href="#{html.escape(anchor, quote=True)}">{render_inline(section.title)}</a>' for section, anchor in other_sections)
    section_links = '\n'.join(links)
    venue_links = '\n'.join(
        f'<li><a href="#{html.escape(venue.anchor, quote=True)}">'
        f'<span>{html.escape(venue.title)}</span><span class="venue-count" aria-label="{venue.count} listings">{venue.count}</span></a></li>'
        for venue in venues
    )
    identifier = 'venue-search-mobile' if mobile else 'venue-search'
    list_identifier = f'{identifier}-results'
    navigation_content = f'''<div class="section-links">{section_links}</div>
<label class="sr-only" for="{identifier}">Find a venue, event or organiser</label>
<input id="{identifier}" class="venue-search" type="search" placeholder="Venue, event or organiser…" autocomplete="off" aria-controls="{list_identifier}">
<p class="search-status" role="status" aria-live="polite" aria-atomic="true"></p>
<ul class="venue-links" id="{list_identifier}">{venue_links}</ul>'''
    if mobile:
        return f'<details class="mobile-nav" data-venue-navigation><summary>Search or jump to a section</summary><nav aria-label="Calendar navigation">{navigation_content}</nav></details>'
    return f'<aside class="sidebar" data-venue-navigation><nav aria-label="Calendar navigation"><h2>Calendar navigation</h2>{navigation_content}</nav></aside>'


def render_controls(window_start, window_end):
    return f'''<section class="calendar-controls" aria-label="Calendar filters" data-window-start="{window_start}" data-window-end="{window_end}">
<div class="view-buttons" role="group" aria-label="Calendar view">
<button type="button" data-calendar-view="venue" aria-pressed="true" aria-controls="calendar">By venue</button>
<button type="button" data-calendar-view="date" aria-pressed="false" aria-controls="chronological-calendar">By date</button>
</div>
<div class="date-filters">
<label for="calendar-date-start">Date<input type="date" id="calendar-date-start" min="{window_start}" max="{window_end}"></label>
<label for="calendar-date-end">Through (optional)<input type="date" id="calendar-date-end" min="{window_start}" max="{window_end}"></label>
<button type="button" id="calendar-clear-dates">Clear dates</button>
</div>
<p id="calendar-status" class="calendar-status" role="status" aria-live="polite" aria-atomic="true"></p>
</section>'''


def render_calendar(source):
    title, introduction, sections = parse_report(source)
    venues, calendar_intro, remaining = extract_calendar(sections)
    schedules = [
        listing_occurrences(line[2:])
        for venue in venues for line in venue.lines if line.startswith('- ')
    ]
    window_start, window_end = report_coverage(introduction, schedules)
    other_sections = [(section, f'part-{index + 1}-{anchor_slug(section.title)}') for index, section in enumerate(remaining)]
    venue_markup = '\n'.join(
        f'<section class="venue" id="{html.escape(venue.anchor, quote=True)}">'
        f'<h3>{render_inline(venue.title)}</h3>\n{render_blocks(venue.lines, event_anchor=venue.anchor)}</section>'
        for venue in venues
    )
    more_markup = '\n'.join(
        f'<section class="document-section" id="{html.escape(anchor, quote=True)}">'
        f'<h2 class="section-heading">{render_inline(section.title)}</h2>\n'
        f'{render_blocks(section.lines, group_labels=True)}</section>'
        for section, anchor in other_sections
    )
    mobile_nav = render_navigation(venues, other_sections, mobile=True)
    desktop_nav = render_navigation(venues, other_sections)
    result = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>{CSS}</style>
</head>
<body id="top">
<header class="masthead"><div class="masthead-inner">
<h1>{render_inline(title)}</h1>
{render_blocks(introduction)}
</div></header>
<div class="layout">
<main>
{mobile_nav}
{render_controls(window_start, window_end)}
<p id="calendar-empty" class="calendar-empty" hidden></p>
<section id="calendar" aria-labelledby="calendar-heading">
<h2 id="calendar-heading" class="section-heading">Full upcoming calendar</h2>
{render_blocks(calendar_intro)}
{venue_markup}
</section>
<section id="chronological-calendar" aria-labelledby="chronological-heading" hidden>
<h2 id="chronological-heading" class="section-heading">Calendar by date</h2>
<div id="calendar-days"></div>
</section>
{more_markup}
<a class="back-top" href="#top">Back to top ↑</a>
</main>
{desktop_nav}
</div>
<script>{NAV_SCRIPT}</script>
</body>
</html>
'''
    return result, venues


class CalendarHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.source_links = []
        self.anchors = []
        self.local_links = []
        self.venues = 0
        self.events = 0
        self.event_anchors = []
        self.event_schedules = []
        self.window = None
        self.list_items = 0
        self.nav_venue_links = 0

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if 'id' in attributes:
            self.anchors.append(attributes['id'])
        if tag == 'a':
            href = attributes.get('href', '')
            if 'data-source-link' in attributes:
                self.source_links.append(href)
            elif href.startswith('#'):
                self.local_links.append(href[1:])
                self.nav_venue_links += int(href.startswith('#venue-'))
        if tag == 'section' and attributes.get('class') == 'venue':
            self.venues += 1
        if tag == 'section' and attributes.get('class') == 'calendar-controls':
            self.window = attributes.get('data-window-start'), attributes.get('data-window-end')
        if tag == 'li':
            self.list_items += 1
            if attributes.get('class') == 'event':
                self.events += 1
                self.event_anchors.append(attributes.get('id'))
                self.event_schedules.append(json.loads(attributes.get('data-occurrences', 'null')))

def validate_render(source, rendered, venues):
    parser = CalendarHTMLParser()
    parser.feed(rendered)
    parser.close()
    expected_links = markdown_links(source)
    source_link_markers = len(re.findall(r'(?<!\\)\]\(', source))
    if len(expected_links) != source_link_markers:
        raise ValueError('At least one Markdown link destination could not be parsed.')
    if Counter(parser.source_links) != Counter(expected_links):
        raise ValueError('Rendered hyperlinks do not match the Markdown report.')
    if parser.venues != len(venues) or parser.events != sum(venue.count for venue in venues):
        raise ValueError('Rendered venues or listings do not match the Markdown calendar.')
    if parser.nav_venue_links != 2 * len(venues):
        raise ValueError('A venue is missing from one of the navigation menus.')
    expected_event_anchors = [
        f'event-{venue.anchor}-{number}'
        for venue in venues for number in range(1, venue.count + 1)
    ]
    if parser.event_anchors != expected_event_anchors:
        raise ValueError('An event is missing its search navigation anchor.')
    expected_schedules = [
        listing_occurrences(line[2:])
        for venue in venues for line in venue.lines if line.startswith('- ')
    ]
    if parser.event_schedules != expected_schedules:
        raise ValueError('Rendered event occurrence metadata does not match the Markdown report.')
    _, introduction, _ = parse_report(source)
    if parser.window != report_coverage(introduction, expected_schedules):
        raise ValueError('The rendered coverage window does not match the Markdown report.')
    validate_summary(introduction, expected_schedules, parser.venues)
    if len(parser.anchors) != len(set(parser.anchors)) or not set(parser.local_links) <= set(parser.anchors):
        raise ValueError('The internal navigation contains duplicate or missing anchors.')
    source_bullets = sum(line.startswith('- ') for line in source.splitlines())
    navigation_items = 2 * len(venues)
    if parser.list_items != source_bullets + navigation_items:
        raise ValueError('Rendered bullet count does not match the Markdown report.')
    return parser


def atomic_write(path, contents):
    temporary_name = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', newline='\n', dir=path.parent, prefix=f'.{path.name}.', suffix='.tmp', delete=False) as temporary:
            temporary_name = temporary.name
            temporary.write(contents)
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_name, path)
    finally:
        if temporary_name is not None and os.path.exists(temporary_name):
            os.unlink(temporary_name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input_markdown', type=Path)
    parser.add_argument('output_html', type=Path)
    args = parser.parse_args()
    try:
        if args.input_markdown.resolve() == args.output_html.resolve():
            raise ValueError('Input and output must be different files.')
        source = args.input_markdown.read_text(encoding='utf-8')
        rendered, venues = render_calendar(source)
        verified = validate_render(source, rendered, venues)
        atomic_write(args.output_html, rendered)
    except (OSError, ValueError) as error:
        print(f'Calendar rendering failed: {error}', file=sys.stderr)
        return 1
    occurrence_count = sum(len(schedule) for schedule in verified.event_schedules)
    print(f'Rendered {verified.events} listings across {verified.venues} venues ({occurrence_count} occurrences), '
          f'preserved {len(verified.source_links)} source links '
          f'in {args.output_html}.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
