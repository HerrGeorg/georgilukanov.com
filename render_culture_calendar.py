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
  --ink: #193e34;
  --text: #46594f;
  --rust: #994425;
  --rule: #c9cfc5;
  --paper: #fcfaf3;
  --serif: Georgia, "Times New Roman", serif;
  font: 100%/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif;
  color: var(--ink);
  background: var(--paper);
  scroll-padding: 1rem;
}
* { box-sizing: border-box; }
body { margin: auto; max-width: 77rem; padding: clamp(1.25rem, 3.3vw, 3rem) clamp(1rem, 4.9vw, 3rem) 4rem; overflow-wrap: anywhere; }
h1, h2, h3, p, ul { margin: 0; }
a { color: var(--ink); text-decoration-thickness: 1px; text-underline-offset: .2em; }
a:hover, button:hover, summary:hover { color: var(--rust); }
:focus-visible { outline: 2px solid var(--rust); outline-offset: 3px; }
[hidden] { display: none !important; }
.masthead-inner { display: flex; flex-wrap: wrap; align-items: baseline; gap: .38rem 1rem; font-size: .875rem; font-weight: 550; }
.masthead-inner > p { margin-left: auto; }
h1, details { order: 1; width: 100%; }
h1 { margin-top: .18em; font: 400 clamp(1.75rem, 9.2vw, 4.6rem)/1.1 var(--serif); letter-spacing: -.045em; }
details { font-weight: 400; color: var(--text); font-size: clamp(.875rem, 1.6vw, 1rem); }
summary { display: flex; gap: .65rem; width: fit-content; align-items: center; cursor: pointer; list-style: none; }
summary::-webkit-details-marker { display: none; }
details p { margin-top: .55rem; max-width: 76ch; }
.layout { display: grid; grid-template-columns: minmax(0, 1fr) 18rem; grid-template-rows: auto 1fr; column-gap: clamp(2rem, 5vw, 5rem); margin-top: clamp(.9rem, 2.4vw, 2rem); }
.view-buttons { display: flex; flex-wrap: wrap; align-items: center; gap: 0 clamp(.85rem, 4vw, 1.8rem); border-bottom: 1px solid var(--rule); }
button, input { color: inherit; background: transparent; font: inherit; min-height: 2.75rem; }
button { border: 0; padding: 0; font-size: .96rem; cursor: pointer; }
button[aria-pressed=true] { box-shadow: inset 0 -3px; font-weight: 700; }
#dates { display: flex; align-items: center; gap: .5rem; margin-left: auto; font-variant-numeric: tabular-nums; }
#dates::after, summary::after { content: ''; width: .43rem; height: .43rem; border: solid; border-width: 0 1.5px 1.5px 0; transform: rotate(45deg); margin: 0 .1rem .23rem 0; }
#dates[aria-expanded=true]::after, [open] > summary::after { transform: rotate(225deg); margin-block: .2rem 0; }
#find { display: none; }
.date-filters { display: grid; grid-template-columns: 1fr 1fr auto; align-items: end; padding: .8rem 0; gap: .3rem 1rem; border-bottom: 1px solid var(--rule); }
.date-filters label { min-width: 0; font-size: .875rem; font-weight: 600; }
input { width: 100%; min-width: 0; padding: .4rem .55rem; border: 1px solid #87978b; border-radius: .25rem; font-size: 1rem; font-weight: 400; }
input::placeholder { color: #57695e; }
.date-filters input { margin-top: .25rem; }
.date-filters button { text-decoration: underline; text-underline-offset: .2em; }
.calendar-status, .search-status:not(:empty) { color: var(--text); margin-top: .6rem; font-size: .875rem; }
.calendar-empty { margin: 1.5rem 0; }
h3, .section-heading, .sidebar h2 { font: 400 clamp(1.55rem, 3vw, 2rem)/1.2 var(--serif); letter-spacing: -.03em; padding: .75em 0 .4em; border-bottom: 1px solid; }
.venue, .calendar-day { margin-bottom: .85rem; }
ul { padding: 0; list-style: none; }
.event, .occurrence-entry { padding: .95rem 0; color: var(--text); }
.event + .event, .occurrence-entry + .occurrence-entry { border-top: 1px solid var(--rule); }
.event { display: grid; grid-template-columns: 10.1rem minmax(0, 1fr); gap: .45rem 1.15rem; }
.event-dates { font-size: .97rem; }
.slot { display: block; }
.slot time { display: grid; grid-template-columns: 6.35rem auto; line-height: 1.7; white-space: nowrap; }
.slot small { display: block; font-size: .875rem; line-height: 1.35; margin: 0 0 .35rem; }
.slot .unknown { grid-column: 1 / -1; line-height: 1.35; font-size: .875rem; }
.event-info { font-size: .925rem; font-weight: 600; color: var(--ink); }
.premise { margin-top: .22rem; }
.event-more { margin-top: .15rem; font-size: .925rem; }
.event-more summary { min-height: 2rem; color: var(--ink); font-weight: 600; }
.event-more dl { display: grid; grid-template-columns: fit-content(32%) 1fr; gap: .24rem .9rem; margin: .25rem 0 .3rem; }
.event-more dt { color: var(--ink); font-weight: 600; }
.event-more dd { margin: 0; }
.event:has(.event-more), .occurrence-entry:has(.event-more) { padding-bottom: .48rem; }
.venue h3 { padding: .3em 0 0; }
.venue-toggle { width: 100%; display: flex; align-items: center; gap: .75rem; text-align: left; padding: .4em 0; font: inherit; letter-spacing: inherit; }
.venue-toggle span { margin-left: auto; font: 500 .9rem/1.35 -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif; letter-spacing: normal; color: var(--text); white-space: nowrap; }
.venue-toggle::after { content: ''; width: .48rem; height: .48rem; border: solid; border-width: 0 1.5px 1.5px 0; flex: none; transform: rotate(45deg); margin: 0 .22rem .2rem 0; }
.venue-toggle[aria-expanded=true]::after { transform: rotate(225deg); margin-block: .2rem 0; }
.status-row { display: flex; align-items: baseline; flex-wrap: wrap; column-gap: .85rem; }
#toggle-venues { margin-left: auto; font-size: .9rem; text-decoration: underline; text-underline-offset: .2em; }
@media (pointer:coarse) { .event-more summary { min-height: 2.75rem; } }
@media (max-width: 36rem) {
  .event { grid-template-columns: 1fr; }
  .slot { display: flex; align-items: baseline; flex-wrap: wrap; gap: 0 .8rem; }
  .slot small { margin: 0; }
}
.event-title { display: block; font: bold clamp(1.25rem, 2vw, 1.42rem)/1.28 var(--serif); letter-spacing: -.015em; margin-bottom: .15rem; }
.event-title a:not(:hover), .sidebar a:not(:hover) { text-decoration: none; }
.event-dates, time { color: var(--rust); font-variant-numeric: tabular-nums; font-weight: 650; }
.occurrence-entry { position: relative; padding-left: clamp(3.75rem, 16vw, 5rem); }
.occurrence-meta { display: flex; flex-wrap: wrap; gap: .2rem 1rem; margin-bottom: .25rem; font-size: .95rem; font-weight: 550; }
.occurrence-meta a { text-decoration-color: var(--rule); }
.occurrence-meta time[datetime*="T"] { position: absolute; top: .99rem; left: 0; font-size: clamp(1.06rem, 1.8vw, 1.2rem); }
.occurrence-entry:has(time:not([datetime*="T"])) { padding-left: 0; }
.occurrence-note { color: var(--rust); }
.event:target, .venue:target h3 { background: #e5ebdf; }
.document-section { margin: 2.5rem 0; }
.document-section h3 { font-family: inherit; font-size: 1.15rem; font-weight: 650; border: none; }
.document-section p { margin: .75rem 0; }
.note-list { padding-left: 1.2rem; list-style: disc; }
.note-list li { padding: .25rem 0; }
.note-list li::marker { color: var(--rust); }
.sidebar { grid-column: 2; grid-row: 1 / 3; align-self: start; position: sticky; top: 1rem; max-height: calc(100dvh - 2rem); overflow: auto; scrollbar-width: thin; padding: 0 .55rem .5rem; }
.sidebar h2 { padding: 0 0 .5rem; font-size: 1.5rem; border: none; }
.section-links { display: grid; padding: .7rem 0; border-bottom: 1px solid var(--rule); font-weight: 600; }
.sidebar a { display: flex; justify-content: space-between; gap: .7rem; font-size: .9rem; padding: .37rem 0; line-height: 1.38; }
.sidebar details { color: var(--ink); }
.sidebar summary { width: 100%; justify-content: space-between; min-height: 2.75rem; margin-top: .35rem; font: 1.5rem var(--serif); letter-spacing: -.03em; }
.venue-sort { display: flex; justify-content: space-between; border-bottom: 1px solid var(--rule); }
.venue-sort button { min-width: 2.75rem; font-size: .9rem; }
.venue-sort button:first-child { text-align: left; }
.venue-links > li + li { border-top: 1px solid #e1e3d9; }
.venue-count { white-space: nowrap; font-variant-numeric: tabular-nums; color: var(--text); }
.search-results { padding-left: .75rem; margin-bottom: .65rem; border-left: 1px solid var(--rule); }
.search-results a { font-size: .875rem; color: var(--text); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
.skip:not(:focus) { position: absolute; clip-path: inset(50%); }
@media (max-width: 56rem) {
  .layout { display: block; }
  #find { display: block; }
  #find.active, #find[aria-expanded=true] { text-decoration: underline; text-underline-offset: .3em; }
  .sidebar { display: none; position: static; padding: 1rem 0; overflow: visible; max-height: none; border-bottom: 1px solid var(--rule); }
  .sidebar.open { display: block; }
  .sidebar h2, .search-status { display: none; }
  .venue-links { max-height: 40vh; overflow: auto; padding: 0 .3rem; }
  .sidebar a { padding-block: .65rem; }
  .masthead-inner { font-size: .8125rem; gap: .35rem .5rem; }
  h1 { margin-top: .26em; }
}
@media (max-width: 32rem) {
  .date-filters { grid-template-columns: 1fr 1fr; gap: 0 .75rem; padding-bottom: 0; }
  .date-filters button { grid-column: 1 / -1; justify-self: end; }
}
@media (max-width: 23rem) {
  .view-buttons { column-gap: .65rem; }
  button { font-size: .875rem; }
  .masthead-inner > p { margin: 0; }
}
@media (max-width: 21rem) {
  .date-filters { grid-template-columns: 1fr; gap: .35rem; }
}
@media print {
  :root { font-size: 11pt; background: white; }
  body { padding: 0; }
  .layout { display: block; }
  .sidebar, .calendar-controls, .back-top, .skip, .masthead-inner > p, .venue-toggle::after { display: none !important; }
  h1 { font-size: 24pt; }
  h3, h2 { break-after: avoid; }
  li { break-inside: avoid; }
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

function compareOccurrences(a, b) {
  return a.date.localeCompare(b.date) || (a.time || '99:99').localeCompare(b.time || '99:99');
}

// Recompute shared facts from the matching performances, never from a previous filter.
function showFacts(copy, entries, shared, venueView) {
  if (!shared) return;
  const facts = {...shared};
  for (const key of ['price', 'duration', 'language', 'subtitles', 'access']) {
    const value = entries[0].facts[key];
    if (value && entries.every(entry => entry.facts[key] === value)) facts[key] = value;
  }
  copy.querySelector('.event-info').textContent = ['type', 'price', 'duration', 'language', 'subtitles', 'access']
    .map(key => facts[key]).filter(Boolean).join(' · ');
  if (venueView) for (const entry of entries) {
    const small = entry.slot.querySelector('small');
    if (!small) continue;
    const different = Object.keys(entry.facts).filter(key => !facts[key]).map(key => entry.facts[key]);
    small.textContent = [...different, ...entry.annotations].join(' · ');
    small.hidden = !small.textContent;
  }
}

// Build one index before any filtering, including organiser and source details.
const calendarVenues = new Map(
  Array.from(document.querySelectorAll('#by-venue .venue'), venue => {
    const header = venue.querySelector('h3');
    const title = header.textContent.trim();
    const index = searchIndex(title);
    const events = Array.from(venue.querySelectorAll('.event'), node => {
      const copy = node.querySelector('.event-copy');
      const schedule = node.querySelector('.event-dates');
      const slots = [...schedule.children];
      const occurrences = JSON.parse(node.dataset.occurrences);
      occurrences.forEach((entry, i) => {
        entry.slot = slots[i];
        if (slots[i].dataset.notes) Object.assign(entry, JSON.parse(slots[i].dataset.notes));
        entry.index = searchIndex(entry.label + ' ' + slots[i].textContent);
      });
      occurrences.sort(compareOccurrences);
      schedule.replaceChildren(...occurrences.map(entry => entry.slot));
      const terms = [...copy.querySelectorAll('.event-title,p,dt,dd')].map(el => el.textContent);
      const shared = copy.querySelector('[data-facts]')?.dataset.facts;
      return { id: node.id, node, copy, occurrences, shared: shared && JSON.parse(shared),
        title: (copy.querySelector('.event-title') || copy).textContent.trim(),
        index: index + ' ' + searchIndex(terms.join(' ')) };
    });
    const panel = venue.querySelector('.programme');
    const toggle = document.createElement('button');
    toggle.type = 'button';
    toggle.className = 'venue-toggle';
    toggle.setAttribute('aria-controls', panel.id);
    toggle.setAttribute('aria-expanded', 'true');
    const count = document.createElement('span');
    toggle.append(title + ' ', count);
    header.replaceChildren(toggle);
    return [venue.id, { node: venue, title, events, panel, toggle, count }];
  })
);

const navigation = document.getElementById('navigation');
const search = navigation.querySelector('input');
const searchStatus = navigation.querySelector('.search-status');
const venueMenu = document.getElementById('venues');
const venueTotal = document.getElementById('venue-total');
const venueList = document.getElementById('venue-search-results');
const byName = document.getElementById('sort-name');
const byCount = document.getElementById('sort-count');
let openBeforeSearch;
let countOrder = 0;
const venueLinks = Array.from(venueList.children, node => {
  const venue = calendarVenues.get(node.querySelector('a').getAttribute('href').slice(1));
  const results = document.createElement('ul');
  results.className = 'search-results';
  results.hidden = true;
  node.append(results);
  return { node, venue, results, count: node.querySelector('.venue-count') };
});

const controls = document.querySelector('.calendar-controls');
const dates = document.getElementById('dates');
const fields = document.getElementById('date-fields');
const find = document.getElementById('find');
const startDate = document.getElementById('calendar-date-start');
const endDate = document.getElementById('calendar-date-end');
const status = document.getElementById('calendar-status');
const empty = document.getElementById('calendar-empty');
const venueView = document.getElementById('by-venue');
const dateView = document.getElementById('chronological-calendar');
const days = document.getElementById('calendar-days');
const viewButtons = [...controls.querySelectorAll('[data-calendar-view]')];
const windowStart = controls.dataset.windowStart;
const windowEnd = controls.dataset.windowEnd;
const dayHeading = new Intl.DateTimeFormat('en-GB', {
  weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC'
});
const shortDate = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric', month: 'short', timeZone: 'UTC'
});
const sofiaDateFormatter = new Intl.DateTimeFormat('en-CA', {
  year: 'numeric', month: '2-digit', day: '2-digit', timeZone: 'Europe/Sofia'
});
let view = 'date';
let defaultStart = '';
const toggleVenues = document.getElementById('toggle-venues');
const groups = [...calendarVenues.values()];
let searchFolds;
let lastSearch = '';

function fold(group, closed) {
  group.panel.hidden = closed;
  group.toggle.setAttribute('aria-expanded', String(!closed));
}
function updateFolds() {
  toggleVenues.hidden = view !== 'venue' || !groups.some(group => !group.node.hidden);
  toggleVenues.textContent = groups.some(group => !group.node.hidden && !group.panel.hidden)
    ? 'Collapse all' : 'Expand all';
}
for (const group of groups) {
  group.toggle.onclick = () => {
    fold(group, !group.panel.hidden);
    updateFolds();
  };
}
toggleVenues.onclick = () => {
  const close = groups.some(group => !group.node.hidden && !group.panel.hidden);
  for (const group of groups) if (!group.node.hidden) fold(group, close);
  updateFolds();
};

function todayInSofia() {
  const parts = Object.fromEntries(sofiaDateFormatter.formatToParts(new Date())
    .map(({ type, value }) => [type, value]));
  return parts.year + '-' + parts.month + '-' + parts.day;
}

// A 60-day window never repeats a month, even across New Year.
function dateLabel(from, through) {
  const last = shortDate.format(new Date(through));
  if (from === through) return last;
  const first = from.slice(0, 7) === through.slice(0, 7)
    ? Number(from.slice(-2)) : shortDate.format(new Date(from));
  return first + '–' + last;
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
  occurrences.sort((a, b) => compareOccurrences(a.occurrence, b.occurrence));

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
      heading.textContent = dayHeading.format(new Date(day));
      list = document.createElement('ul');
      list.className = 'occurrence-list';
      section.append(heading, list);
      fragment.append(section);
    }

    // Keep the original title link, all source links and descriptive details.
    const row = document.createElement('li');
    row.className = 'occurrence-entry';
    const copy = event.copy.cloneNode(true);
    showFacts(copy, [occurrence], event.shared, false);
    const details = copy.querySelector('details');
    if (details) details.open = false;
    row.append(copy);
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
    const notes = occurrence.annotations?.join(' · ') ?? occurrence.slot.querySelector('small')?.textContent;
    if (notes) {
      const note = document.createElement('span');
      note.className = 'occurrence-note';
      note.textContent = notes;
      meta.append(note);
    }
    const title = row.querySelector('.event-title');
    if (title) title.after(meta);
    else copy.prepend(meta);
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

// Sort a copy so ties keep the report's alphabetical order and date rows never move.
function orderVenues() {
  const ordered = countOrder ? [...venueLinks].sort((a, b) =>
    countOrder * (a.venue.matches.length - b.venue.matches.length)) : venueLinks;
  venueList.append(...ordered.map(entry => entry.node));
  venueView.append(...ordered.map(entry => entry.venue.node));
  venueList.scrollTop = 0;
}

function chooseOrder(direction) {
  countOrder = direction;
  byName.setAttribute('aria-pressed', String(!direction));
  byCount.setAttribute('aria-pressed', String(!!direction));
  byCount.querySelector('span').textContent = direction < 0 ? '↓' : direction > 0 ? '↑' : '↕';
  byCount.setAttribute('aria-label', direction < 0
    ? 'Events, most first. Show fewest first' : direction > 0
    ? 'Events, fewest first. Show most first' : 'Events, show most first');
  orderVenues();
}
byName.onclick = () => chooseOrder(0);
byCount.onclick = () => chooseOrder(countOrder < 0 ? 1 : -1);

function orderEvents(venue) {
  if (venue.matches.length < 2) return;
  // Filtering preserves schedule order. Ties keep the original report order.
  venue.matches.sort((a, b) => compareOccurrences(a.visibleOccurrences[0], b.visibleOccurrences[0]));

  // A venue can span several lists. Mark only the rows that need to move,
  // then put the original elements back in those slots with their links intact.
  const rows = venue.node.querySelectorAll('.event:not([hidden])');
  const moves = [];
  venue.matches.forEach(({ node }, i) => {
    if (rows[i] === node) return;
    const slot = document.createComment('');
    rows[i].replaceWith(slot);
    moves.push([slot, node]);
  });
  for (const [slot, node] of moves) slot.replaceWith(node);
}

function updateNavigation(showResults) {
  for (const { node, venue, results, count } of venueLinks) {
    const events = venue.matches;
    node.hidden = !events.length;
    count.textContent = events.length;
    count.setAttribute('aria-label', events.length + ' listings');
    results.replaceChildren();
    results.hidden = !showResults || node.hidden;
    if (results.hidden) continue;
    for (const event of events) {
      const item = document.createElement('li');
      const link = document.createElement('a');
      link.href = '#' + event.id;
      link.textContent = event.title;
      item.append(link);
      results.append(item);
    }
  }
  if (countOrder) orderVenues();
}

function applyFilters(change) {
  const queries = queryTerms(search.value);
  if (queries.length && !searchFolds) {
    searchFolds = groups.map(group => group.panel.hidden);
  } else if (!queries.length && searchFolds) {
    groups.forEach((group, i) => fold(group, searchFolds[i]));
    searchFolds = undefined;
  }
  const revealResults = queries.length && lastSearch !== search.value;
  lastSearch = search.value;
  const explicitDates = Boolean(startDate.value || endDate.value);
  defaultStart = explicitDates ? '' : todayInSofia();
  const from = defaultStart || startDate.value || endDate.value;
  const through = explicitDates ? (endDate.value || startDate.value) : windowEnd;
  const reversed = explicitDates && from > through;
  const outside = through < windowStart || from > windowEnd;
  dates.textContent = !explicitDates || reversed ? 'Dates' : dateLabel(from, through);
  dates.setAttribute('aria-label', dates.textContent === 'Dates' ? 'Dates' : 'Dates, ' + dates.textContent);
  find.classList.toggle('active', queries.length > 0);
  if (queries.length) {
    if (openBeforeSearch === undefined) openBeforeSearch = venueMenu.open;
    if (change?.target === search) venueMenu.open = true;
  } else if (openBeforeSearch !== undefined) {
    venueMenu.open = openBeforeSearch;
    openBeforeSearch = undefined;
  }
  let occurrenceCount = 0;
  let listingCount = 0;
  let venueCount = 0;

  for (const venue of calendarVenues.values()) {
    venue.matches = [];
    for (const event of venue.events) {
      const textMatches = !queries.length || matches(event.index, queries);
      event.visibleOccurrences = event.occurrences.filter(occurrence => {
        const visible = !reversed && !outside && occurrence.date >= from && occurrence.date <= through
          && (textMatches || matches(event.index + ' ' + occurrence.index, queries));
        if (occurrence.slot.hidden === visible) occurrence.slot.hidden = !visible;
        return visible;
      });
      event.node.hidden = event.visibleOccurrences.length === 0;
      if (!event.node.hidden) {
        showFacts(event.copy, event.visibleOccurrences, event.shared, true);
        venue.matches.push(event);
        occurrenceCount += event.visibleOccurrences.length;
        listingCount += 1;
      }
    }
    orderEvents(venue);
    const newlyVisible = venue.node.hidden && venue.matches.length;
    venue.node.hidden = !venue.matches.length;
    if (revealResults || (queries.length && newlyVisible)) fold(venue, false);
    venue.count.textContent = venue.matches.length + (venue.matches.length === 1 ? ' event' : ' events');
    if (venue.matches.length) venueCount += 1;
  }

  venueTotal.textContent = venueCount;
  const total = (n, word) => n.toLocaleString('en-GB') + ' ' + word + (n === 1 ? '' : 's');
  let message = [total(occurrenceCount, 'occurrence'), total(listingCount, 'listing'),
    total(venueCount, 'venue')].join(' · ');
  if (reversed) {
    message = 'Choose an end date on or after the start date.';
  } else if (outside) {
    message = explicitDates
      ? 'The selected dates are outside this report’s coverage.'
      : 'No upcoming events in this report. Its coverage ended on ' + windowEnd + '.';
  } else if (!occurrenceCount) {
    message = 'No matching scheduled events.';
  }
  if (explicitDates && !reversed && !outside && (from < windowStart || through > windowEnd)) {
    message += ' Dates outside the report’s coverage are excluded.';
  }
  status.textContent = queries.length ? message + ' · “' + search.value.trim() + '”' : message;
  empty.hidden = occurrenceCount > 0;
  status.hidden = !occurrenceCount;
  empty.textContent = message;
  const showResults = explicitDates || queries.length > 0;
  searchStatus.textContent = queries.length ? message : '';
  updateNavigation(showResults);
  updateFolds();
  if (view === 'date') renderByDate();
}

function showSearch(open) {
  navigation.classList.toggle('open', open);
  find.setAttribute('aria-expanded', open);
  if (open) search.focus();
}
find.onclick = () => showSearch(!navigation.classList.contains('open'));
navigation.addEventListener('click', event => {
  if (event.target.closest('a')) showSearch(false);
});
navigation.addEventListener('keydown', event => {
  if (event.key === 'Escape' && navigation.classList.contains('open')) {
    event.preventDefault();
    showSearch(false);
    find.focus();
  }
});
dates.onclick = event => {
  fields.hidden = !fields.hidden;
  dates.setAttribute('aria-expanded', !fields.hidden);
  if (!fields.hidden && !event.detail) startDate.focus();
};
fields.addEventListener('keydown', event => {
  if (event.key === 'Escape') {
    dates.click();
    dates.focus();
  }
});
search.addEventListener('input', applyFilters);
for (const input of [startDate, endDate]) input.addEventListener('input', applyFilters);
for (const button of viewButtons) {
  button.addEventListener('click', () => {
    selectView(button.dataset.calendarView);
    // A previous venue jump must not override the date view on refresh.
    if (view === 'date' && isVenueLink(location.hash)) {
      history.replaceState(history.state, '', location.href.split('#')[0]);
    }
  });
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
function isVenueLink(hash) {
  return /^#(?:by-venue$|venue-|event-venue-)/.test(hash);
}
function followCalendarLink(hash) {
  if (isVenueLink(hash)) {
    if (view !== 'venue') selectView('venue');
    let id;
    try { id = decodeURIComponent(hash.slice(1)); } catch { return; }
    const target = document.getElementById(id);
    const venue = calendarVenues.get(target?.closest('.venue')?.id);
    if (venue && !venue.node.hidden) {
      fold(venue, false);
      updateFolds();
    }
  } else if (!hash || hash === '#calendar' || hash === '#chronological-calendar') {
    if (view !== 'date') selectView('date');
  }
}
document.addEventListener('click', event => {
  const link = event.target.closest('a[href^="#"]');
  if (link) followCalendarLink(link.hash);
});
window.addEventListener('hashchange', () => followCalendarLink(location.hash));
if (isVenueLink(location.hash)) followCalendarLink(location.hash);
else selectView('date');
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
                is_title = event and index == 0 and content.startswith('[')
                if is_title:
                    class_name = ' class="event-title"'
                elif event and re.match(r'\d{4}-\d{2}-\d{2}\b', content):
                    class_name = ' class="event-dates"'
                pieces.append(f'<strong{class_name}>{render_inline(content)}</strong>')
                index = end + 2
                # The event title now occupies its own line.
                if is_title and text.startswith(' — ', index):
                    index += 2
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


FACTS = ('Type', 'Price', 'Duration', 'Language', 'Subtitles', 'Access')


def schedule_markup(occurrences, shared=None, varying=False):
    """Keep each occurrence and its exceptions together, even without JavaScript."""
    rows = []
    for item in occurrences:
        day = date.fromisoformat(item['date'])
        label = f"{day.strftime('%a')} {day.day} {day.strftime('%b')}"
        when = item['date']
        if item['time']:
            when += 'T' + item['time']
            clock = '<b>' + item['time'] + '</b>'
        else:
            clock = '<b class="unknown">Time unpublished</b>'
        annotations, facts = [], {}
        for text in re.findall(r'\(([^()]+)\)', item['notes']):
            if text.casefold() == 'time unpublished':
                continue
            key, sep, body = text.partition('=')
            if shared is not None and sep:
                body = body.strip()
                if not body:
                    raise ValueError(f'Empty showtime field: {text}')
                key = key.strip().lower()
                if key == 'note':
                    text = body
                elif key.capitalize() in FACTS[1:] and key not in facts and key not in shared:
                    facts[key] = body + (' subtitles' if key == 'subtitles' else '')
                    continue
                else:
                    raise ValueError(f'Unknown or repeated showtime field: {text}')
            annotations.append(text[0].upper() + text[1:])
        attr = ''
        if varying:
            data = json.dumps(dict(facts=facts, annotations=annotations), ensure_ascii=False, separators=(',', ':'))
            attr = f' data-notes="{html.escape(data, quote=True)}"'
        notes = [*facts.values(), *annotations]
        note = '<small>' + html.escape(' · '.join(notes)) + '</small>' if notes else ''
        rows.append(f'<span class="slot"{attr}><time datetime="{when}">{label} {clock}</time>{note}</span>')
    return '<div class="event-dates">' + ''.join(rows) + '</div>'


def labelled_fields(value):
    fields = {}
    if value:
        for part in value.split(' | '):
            name, sep, body = part.partition('=')
            if not sep or not name.strip() or not body.strip() or name.strip() in fields:
                raise ValueError(f'Invalid or repeated event field: {part[:90]}')
            fields[name.strip()] = body.strip()
    return fields


def render_listing(value, occurrences):
    before, after = re.split(r'\*\*\d{4}-\d{2}-\d{2}\b[^\n]*?\*\*', value, maxsplit=1)
    title = re.match(r'\*\*\[.*?\]\(.*?\)\*\*', before)
    heading = render_inline(title[0], event=True) if title else ''
    context = before[title.end():] if title else before
    context = context.strip().removeprefix('— ').strip()
    after = after.strip()
    if context.startswith('Type='):
        fields = labelled_fields(context)
        facts = {name.lower(): fields.pop(name) + (' subtitles' if name == 'Subtitles' else '')
                 for name in FACTS if name in fields}
        varying = any(re.search(r'\(\s*(?:price|duration|language|subtitles|access)\s*=', item['notes'], re.I)
                      for item in occurrences)
        schedule = schedule_markup(occurrences, facts, varying)
        attr = ''
        if varying:
            encoded = json.dumps(facts, ensure_ascii=False, separators=(',', ':'))
            attr = f' data-facts="{html.escape(encoded, quote=True)}"'
        info = f'<p class="event-info"{attr}>' + html.escape(' · '.join(facts.values())) + '</p>'
        if 'About' in fields:
            info += '<p class="premise">' + render_inline(fields.pop('About')) + '</p>'
        if fields:
            raise ValueError('Unknown public event fields: ' + ', '.join(fields))
        details = labelled_fields(after)
    else:
        # Older reports mix descriptions and credits. Preserve the wording and links.
        schedule = schedule_markup(occurrences)
        info = '<p>' + render_inline(context) + '</p>' if context else ''
        details = {'Notes': after} if after else {}
    if details:
        notes = ''.join(f'<dt>{html.escape(key)}</dt><dd>{render_inline(text)}</dd>'
                        for key, text in details.items())
        info += f'<details class="event-more"><summary>Details</summary><dl>{notes}</dl></details>'
    return schedule + f'<div class="event-copy">{heading}{info}</div>'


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
                occurrences = listing_occurrences(value)
                body = render_listing(value, occurrences)
                schedule = html.escape(json.dumps(occurrences, ensure_ascii=False, separators=(',', ':')), quote=True)
                attributes = f' class="event" id="{identifier}" tabindex="-1" data-occurrences="{schedule}"'
            else:
                body = render_inline(value)
            items.append(f'<li{attributes}>{body}</li>')
        content.append(f'<ul class="{list_class}">\n' + '\n'.join(items) + '\n</ul>')
        bullets.clear()

    for line in lines:
        if event_anchor and not line.strip() and bullets:
            continue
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


def render_navigation(venues, other_sections):
    links = ['<a href="#chronological-calendar">Calendar by date</a>', '<a href="#by-venue">Calendar by venue</a>']
    links.extend(f'<a href="#{html.escape(anchor, quote=True)}">{render_inline(section.title)}</a>' for section, anchor in other_sections)
    section_links = '\n'.join(links)
    venue_links = '\n'.join(
        f'<li><a href="#{html.escape(venue.anchor, quote=True)}">'
        f'<span>{html.escape(venue.title)}</span><span class="venue-count" aria-label="{venue.count} listings">{venue.count}</span></a></li>'
        for venue in venues
    )
    return f'''<nav class="sidebar" id="navigation" aria-label="Calendar navigation">
<h2>Search</h2>
<label class="sr-only" for="venue-search">Find a venue, event, artist or organiser</label>
<input id="venue-search" class="venue-search" type="search" placeholder="Venue, event or artist…" autocomplete="off" aria-controls="venue-search-results">
<p class="search-status"></p>
<div class="section-links">{section_links}</div>
<details id="venues">
<summary><span>Venues (<span id="venue-total">{len(venues)}</span>)</span></summary>
<div class="venue-sort" role="group" aria-label="Sort venues">
<button type="button" id="sort-name" aria-pressed="true" aria-label="A–Z, alphabetical order">A–Z</button>
<button type="button" id="sort-count" aria-pressed="false" aria-label="Events, show most first">Events <span aria-hidden="true">↕</span></button>
</div>
<ul class="venue-links" id="venue-search-results">{venue_links}</ul>
</details>
</nav>'''


def render_controls(window_start, window_end):
    return f'''<section class="calendar-controls" aria-label="Calendar filters" data-window-start="{window_start}" data-window-end="{window_end}">
<div class="view-buttons">
<button type="button" data-calendar-view="date" aria-pressed="true" aria-controls="chronological-calendar">By date</button>
<button type="button" data-calendar-view="venue" aria-pressed="false" aria-controls="by-venue">By venue</button>
<button type="button" id="dates" aria-expanded="false" aria-controls="date-fields">Dates</button>
<button type="button" id="find" aria-expanded="false" aria-controls="navigation">Search</button>
</div>
<div class="date-filters" id="date-fields" hidden>
<label for="calendar-date-start">Date<input type="date" id="calendar-date-start" min="{window_start}" max="{window_end}"></label>
<label for="calendar-date-end">Through (optional)<input type="date" id="calendar-date-end" min="{window_start}" max="{window_end}"></label>
<button type="button" id="calendar-clear-dates">Clear dates</button>
</div>
<div class="status-row"><p id="calendar-status" class="calendar-status" role="status" aria-live="polite" aria-atomic="true"></p>
<button id="toggle-venues" type="button" aria-controls="by-venue" hidden>Collapse all</button></div>
</section>'''


def render_header(title, introduction, start, end):
    """Keep the original report introduction available under the coverage dates."""
    def short(day):
        return date.fromisoformat(day).strftime('%d %b %Y').lstrip('0')

    heading, separator, checked = title.partition(' · checked ')
    if separator:
        checked = re.sub(r'^(\d+ [a-zA-Z]{3})[a-z]+ (\d{4})$', r'\1 \2', checked)
    return f'''<header class="masthead"><div class="masthead-inner">
<span>{'Checked ' + html.escape(checked) if separator else ''}</span>
<h1>{render_inline(heading)}</h1>
<details><summary>{short(start)} – {short(end)} · Sofia time</summary>
{render_blocks(introduction)}
</details>
</div></header>'''


def render_calendar(source):
    title, introduction, sections = parse_report(source)
    venues, calendar_intro, remaining = extract_calendar(sections)
    venues.sort(key=lambda venue: venue.title.casefold())
    schedules = [
        listing_occurrences(line[2:])
        for venue in venues for line in venue.lines if line.startswith('- ')
    ]
    window_start, window_end = report_coverage(introduction, schedules)
    other_sections = [(section, f'part-{index + 1}-{anchor_slug(section.title)}') for index, section in enumerate(remaining)]
    venue_markup = '\n'.join(
        f'<section class="venue" id="{html.escape(venue.anchor, quote=True)}">'
        f'<h3>{render_inline(venue.title)}</h3><div class="programme" id="list-{venue.anchor}">\n'
        f'{render_blocks(venue.lines, event_anchor=venue.anchor)}</div></section>'
        for venue in venues
    )
    more_markup = '\n'.join(
        f'<section class="document-section" id="{html.escape(anchor, quote=True)}">'
        f'<h2 class="section-heading">{render_inline(section.title)}</h2>\n'
        f'{render_blocks(section.lines, group_labels=True)}</section>'
        for section, anchor in other_sections
    )
    result = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>{CSS}</style>
<noscript><style>
#by-venue {{ display: block !important; }}
.calendar-controls, .sidebar, #chronological-calendar {{ display: none; }}
.layout {{ display: block; }}
</style></noscript>
</head>
<body id="top">
<a class="skip" href="#events">Skip to events</a>
{render_header(title, introduction, window_start, window_end)}
<div class="layout" id="calendar">
{render_controls(window_start, window_end)}
{render_navigation(venues, other_sections)}
<main id="events" tabindex="-1">
<p id="calendar-empty" class="calendar-empty" role="status" hidden></p>
<section id="chronological-calendar" aria-labelledby="chronological-heading">
<h2 id="chronological-heading" class="sr-only">Calendar by date</h2>
<div id="calendar-days"></div>
</section>
<section id="by-venue" aria-labelledby="calendar-heading" hidden>
<h2 id="calendar-heading" class="sr-only">Calendar by venue</h2>
{render_blocks(calendar_intro)}
{venue_markup}
</section>
{more_markup}
<a class="back-top" href="#top">Back to top</a>
</main>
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
        self.nav_venue_links = []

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
                if href.startswith('#venue-'):
                    self.nav_venue_links.append(href[1:])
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
    if parser.nav_venue_links != [venue.anchor for venue in venues]:
        raise ValueError('The navigation menu does not match the venue list.')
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
    navigation_items = len(venues)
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
