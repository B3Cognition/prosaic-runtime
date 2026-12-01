"""value_in_tool_output: stated figures must come from this turn's tool results.

In the answer, currency-marked amounts and multiples written with x
(``4.7x``) are checked. With the default setting ``numbers="marked"`` bare
numbers are not: a documented false negative of that mode. With
``numbers="all"`` bare numbers and percentages are checked too (see "Bare
numbers" at the end); the marked checks are unchanged and still run.

A marker is an ISO code from ``DEFAULT_CODES`` (upper case, or lower or title
case except codes that are ordinary words: TRY, MAD, PEN, COP, RON, CAD, RUB),
a code added through the ``currencies`` setting (as written), a symbol
(€ £ $, read as EUR, GBP, USD) or a prefixed dollar (US$, A$, C$, HK$, ...).
Codes and prefixed dollars come before or after the number; symbols also do
(``€12``, ``12 €``, ``12 EUR``). Suffix euro/euros denotes EUR; cent/cents
denotes hundredths of an unspecified currency. These words are case-insensitive
whole words, never prefixes of ordinary words. Between marker and number up to 32 characters of
spacing, Markdown emphasis, code ticks or ``~``/``≈`` may stand, crossing a line
break only straight into the digits. A sign (ASCII plus or minus, Unicode
minus, dashes, hyphens) may stand before the number, or before the marker when
it touches the marker and follows no word character, so a Markdown bullet
(``- $5m``) or a range (``$10-$20``) is never a minus. Accounting parentheses
after the marker (``$(12)``) are negative.

A figure's digits may group thousands with ``,`` ``.`` ``'`` ``’`` or spaces
and use ``.`` or ``,`` for decimals; ``1,500`` is read both ways and ``$.75``
is a decimal. Scales (see ``_SCALES``) are a letter touching the digits
(``€5m``), an upper-case letter after one space (``€5 M``), or a word after
spacing, emphasis or a hyphen (``€1.4 million``, ``$5-million``, ``INR 5
crore``). A marked figure this grammar cannot read (``EUR 1.2.3``,
``EUR 12abc``, ``$5_000``) or a range (``$3-5m``, ``3-5m €``) is refused, never
skipped or read as a prefix. A sign touching an x-multiple (``-4.7x``) is part
of it; a bullet (``- 4.7x``) is not.

Overlapping markers never hide a different number. Conflicting units on one
number or unsupported compounds (``120 cents USD``) are refused; the same text
gives no source evidence. Separate complete prefixed amounts remain separate.

Sources, from this turn's tool results only: numeric fields; text fields that
are wholly a figure; and marked figures or x-multiples inside longer text, read
by the same scan and boundary checks as the answer, so a figure the answer
could not state gives no evidence (``EUR 12abc`` never supports ``EUR 12``). Keys
whose last word is id, ids, reference, date, year, path, paths, url or urls,
and ``sha256``, are never read. A stated figure matches a source that rounds to
it (half up or half even) at the figure's written precision and scale; the sign
must agree unless the ``sign`` setting is ``magnitude``. When the data names a
currency (a ``currency``/``currencyCode`` key on the object or an ancestor, or
a text figure's marker), a different stated currency is unmatched. No repair.

Bare numbers (``numbers="all"``). A bare number is digits with ``.``/``,``
separators (``1,250`` groups thousands; both readings of an ambiguous separator
are tried, as above), an optional touching sign and an optional ``%``,
`` %``, `` percent`` or `` per cent``; ``.5`` is one figure, and a following
``thousand``/``million``/``billion``/``trillion`` scales it (the unscaled number
also supports it). It is supported by this turn's tool
results when they hold the same number (a JSON number, or a text field that is
wholly that number; a text field wholly a percentage, ``"81%"``, is not a
number) or, for a whole number, the length of a list named by the
word directly after the number (at most one space, tab, no-break space or
hyphen between). The word names a list when, in lower case and allowing a
plural ending ``s``/``es``/``ies`` on either side, it equals the list's key
or the key's last word (``2 orders`` from ``orders`` or ``open_orders``); a
tool result that is itself a list supports its length before any word, and a
list directly inside a list gives no length. A number
written with decimals also matches a source that rounds to it; a whole number
must be exact. ``p%`` is supported by a number in [-1, 1] that, as a fraction,
rounds to p at the written precision (0.81 supports 81%, 0.8134 supports 81.3%),
by a number that is already p (81), or by a text field that is wholly the same
percentage (``"81%"``); a percentage text keeps its unit (``"0.81%"`` never
supports 81%). Signs follow the ``sign`` setting. Not figures:
code (fenced blocks, closed by a line of the opener's character at least as
long, and inline spans), citations (``[cite:x]``, ``[3]``,
``[^1]``), URLs, link targets and e-mail addresses; dates (ISO, numeric with
``/``, ``.`` or ``-``, and with month names), clock times, ``am``/``pm``
times and ratios such as ``3:2``; dotted versions (``3.2.1``, ``v3.2``);
standalone four-digit years from 1900 to 2099; Markdown ordered-list markers;
digits touching letters or joined to them by ``-`` or ``_`` (``A1``,
``ABC-000123``, ``5th``, ``10kg``), or after ``#``, ``@`` or a path ``/``;
numbers that also appear in the user's message; and a number directly after
a word or phrase in the ``exempt_after`` setting (``Python 3``), separated
from it only by spaces, tabs, no-break spaces and ``*``/``_`` emphasis marks
(``Python: 3`` and ``Python (3)`` are still checked). Marked
figures and x-multiples are checked once, by the marked path. Digits this
grammar cannot read (``1,23,456``) are refused. A marker candidate the marked
path drops (``1.20 EUR`` then ``9`` on the next line) leaves that number bare.
"""

import bisect
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, InvalidOperation
import math
import re

from ..rules import Guard, Verdict

SYMBOLS = {'€': 'EUR', '£': 'GBP', '$': 'USD'}
PREFIXED = {
    'US$': 'USD', 'A$': 'AUD', 'AU$': 'AUD', 'C$': 'CAD', 'CA$': 'CAD', 'HK$': 'HKD', 'NZ$': 'NZD',
    'S$': 'SGD', 'R$': 'BRL', 'MX$': 'MXN',
}  # fmt: skip
# A common subset of ISO 4217 alphabetic codes, not the full list.
DEFAULT_CODES = (
    'AED', 'AUD', 'BRL', 'CAD', 'CHF', 'CLP', 'CNY', 'COP', 'CZK', 'DKK', 'EGP', 'EUR', 'GBP', 'HKD',
    'HUF', 'IDR', 'ILS', 'INR', 'ISK', 'JPY', 'KES', 'KRW', 'MAD', 'MXN', 'MYR', 'NGN', 'NOK', 'NZD',
    'PEN', 'PKR', 'PLN', 'QAR', 'RON', 'RUB', 'SAR', 'SEK', 'SGD', 'THB', 'TRY', 'TWD', 'UAH', 'USD',
    'VND', 'ZAR',
)  # fmt: skip
WORD_CODES = frozenset({'TRY', 'MAD', 'PEN', 'COP', 'RON', 'CAD', 'RUB'})  # Upper case only.
_SCALES = {'k': 3, 'thousand': 3, 'hundred': 2, 'lakh': 5, 'crore': 7, 'm': 6, 'mm': 6, 'mn': 6, 'mln': 6}
_SCALES.update({'mio': 6, 'million': 6, 'millionen': 6, 'b': 9, 'bn': 9, 'bln': 9, 'mrd': 9, 'billion': 9})
_SCALES.update({'milliard': 9, 'milliarde': 9, 'milliarden': 9, 't': 12, 'tn': 12, 'trillion': 12})
_SIGN = '[-+−–—‑‐]'
_SEP = "[.,'’    ]"
_SPACE = '[ \t    ]'
_GAP = r'[ \t    *_~≈`]'  # Spacing, emphasis, code ticks, "about"; never a newline.
_BODY = r'(?P<open>\()?(?P<num>\d(?:' + _SEP + r'?\d){0,40}|\.\d{1,40})'
_WORD_SCALES = (
    'thousand|hundred|lakhs?|crores?|millionen|millions?|milliarden?|milliard|billions?|trillions?'
    r'|mio\.?|mrd\.?|mln|bln|mn|mm|bn|tn'
)
_SCALE = (
    r'(?:(?:[*_`]{0,3}' + _SPACE + '{0,3}|-)(?P<word>(?i:' + _WORD_SCALES + r'))(?![A-Za-z])'
    r'|(?P<letter>[kKmMbBT])(?![A-Za-z])|' + _SPACE + r'(?P<upper>[KMBT])(?![A-Za-z]))?'
    r'(?P<close>(?(open)\)?))'
)
_FIGURE = r'(?:(?P<sign>' + _SIGN + r')' + _GAP + r'{0,3})?' + _BODY + _SCALE
# After a figure: a word character, or a range (EUR 3-5m, $3 to 5m), means the figure cannot be read.
_UNREADABLE_AFTER = re.compile(r'[\w]|' + _SPACE + r'?[-–—]' + _SPACE + r'?[\d.]|' + _SPACE + r'+to' + _SPACE + r'+\d')
# Before a figure's digits: the end of a range (3-5m €, 3 - 5 €, 3 to 5 €) means it cannot be read.
_RANGE_BEFORE = re.compile(
    r'\d' + _SPACE + r'{0,2}[-−–—‑‐]' + _GAP + r'{0,3}\(?$|\d' + _SPACE + r'+to' + _SPACE + r'+\(?$'
)
_RANGE_REACH = 16
_WHOLE = re.compile(r'\s*' + _FIGURE + r'\s*')
# A sign touching a multiple (-4.7x, -**4.7x**) is part of it; a bullet (- 4.7x) is not.
_MULTIPLE = re.compile(
    r'(?:(?<![\w.])(?P<sign>' + _SIGN + r')[*_`]{0,3})?(?<![\w.])(?P<num>\d+(?:\.\d+)?)[x×](?![A-Za-z0-9]|[.,]\d)'
)
_WORDS = re.compile(r'[A-Z]{2,}s?(?![a-z])|[A-Z]?[a-z]+|[A-Z]|\d+')  # Acronyms may take a plural s.
_EXCLUDED_WORDS = frozenset({'id', 'ids', 'reference', 'date', 'year', 'path', 'paths', 'url', 'urls'})
_CURRENCY_KEY = re.compile(r'(?i)currency(?:_?code)?')
_ISO = re.compile(r'[A-Z]{3}')
_MAX_REPORTED = 64
_MAX_WRITTEN = 64
_SUFFIX_WORDS = {'euro': 'EUR', 'euros': 'EUR', 'cent': None, 'cents': None}
_SCHEMA = {
    'type': 'object',
    'additionalProperties': False,
    'properties': {
        'currencies': {
            'type': 'array',
            'minItems': 1,
            'maxItems': 64,
            'items': {'type': 'string', 'minLength': 1, 'maxLength': 8},
        },
        'sign': {'type': 'string', 'enum': ['strict', 'magnitude']},
        'numbers': {'type': 'string', 'enum': ['marked', 'all']},
        'exempt_after': {
            'type': 'array',
            'minItems': 1,
            'maxItems': 200,
            'items': {'type': 'string', 'minLength': 1, 'maxLength': 64, 'pattern': r'^\S(?:[^\n]*\S)?$'},
        },
    },
    # exempt_after only means something when bare numbers are checked.
    'dependentSchemas': {'exempt_after': {'required': ['numbers'], 'properties': {'numbers': {'const': 'all'}}}},
}


def _excluded(key):
    """Never read id/reference/date/year/path/url fields, in snake, camel or kebab case."""
    words = _WORDS.findall(key)
    return key.lower() == 'sha256' or (bool(words) and words[-1].lower() in _EXCLUDED_WORDS)


def _markers(extra):
    """Marker spelling -> currency code."""
    markers = {}
    for code in DEFAULT_CODES:
        spellings = {code} if code in WORD_CODES else {code, code.lower(), code.title()}
        markers.update(dict.fromkeys(spellings, code))
    markers.update({marker: marker.upper() for marker in extra or ()})
    return markers | SYMBOLS | PREFIXED


def _alternatives(markers, *, suffix=False):
    """Longest first, with word boundaries on the marker's exposed side."""
    ordered = sorted(markers, key=lambda m: (-len(m), m))
    return '|'.join(
        ('(?<![A-Za-z0-9])' if m[0].isalpha() and not suffix else '')
        + ('(?i:' + re.escape(m) + ')' if suffix and m.lower() in _SUFFIX_WORDS else re.escape(m))
        + ('(?![A-Za-z])' if suffix and m[-1].isalpha() else '')
        for m in ordered
    )


def _patterns(extra):
    """Prefix/suffix scanners, marker identities, and unsupported trailing units.

    A sign before the marker must touch it (``-$5``, ``-**$5**``) and not follow
    a word character, so a Markdown bullet (``- $5m``) or a range (``$10-$20``)
    is never read as a minus. The gap between marker and number may cross a
    line break only straight into the digits, so ``EUR`` ending one line and a
    bullet ``- 5`` starting the next are never one negative figure.
    """
    markers = _markers(extra)
    prefix = r'(?:(?<!\w)(?P<pre>' + _SIGN + r')[*_`]{0,3})?(?P<cur>' + _alternatives(markers) + ')'
    gap = r'(?:[\s*_~≈`]{0,32}(?=\(?[\d.])|' + _GAP + '{0,32})'
    prefixed = re.compile(prefix + gap + _FIGURE)
    markers.update(_SUFFIX_WORDS)
    suffixes = _alternatives(markers, suffix=True)
    suffixed = re.compile(r'(?<![\w.,])' + _FIGURE + _GAP + '{0,32}(?P<cur>' + suffixes + r')')
    following = re.compile(r'[\s*_~≈`]{1,32}(?:' + suffixes + r')(?!' + gap + _FIGURE + ')')
    return prefixed, suffixed, markers, following


def _readings(body):
    """Every (magnitude, decimals) the digits can mean; empty when they cannot be read."""
    parts = re.split('(' + _SEP + ')', body)
    digits, seps = parts[0::2], parts[1::2]
    if not seps:
        return [(Decimal(body), 0)]
    readings = []
    grouped = 1 <= len(digits[0]) <= 3
    if len(set(seps)) == 1 and grouped and all(len(group) == 3 for group in digits[1:]):
        readings.append((Decimal(''.join(digits)), 0))  # Every separator groups thousands.
    *head, last = seps
    if last in '.,' and last not in head and len(set(head)) <= 1:
        if not head or (grouped and all(len(group) == 3 for group in digits[1:-1])):
            readings.append((Decimal(''.join(digits[:-1]) + '.' + digits[-1]), len(digits[-1])))
    return readings


def _figure(match):
    """(readings, scale, negative) of a figure match, or None when it is unreadable."""
    if bool(match['open']) != bool(match['close']):
        return None
    readings = _readings(match['num'])
    if not readings:
        return None
    unit = (match['word'] or match['letter'] or match['upper'] or '').lower().rstrip('.')
    if unit.endswith('s') and unit[:-1] in _SCALES:
        unit = unit[:-1]  # millions, lakhs, crores
    pre = match['pre'] if 'pre' in match.re.groupindex else None
    sign = match['sign']
    if sign == '-' and 'cur' in match.re.groupindex and 'pre' not in match.re.groupindex:
        end = match.end('sign')
        line_start = match.string.rfind('\n', 0, match.start('sign')) + 1
        if match.string[end:end + 1].isspace() and not match.string[line_start:match.start('sign')].strip():
            sign = None  # A Markdown list bullet, not a negative suffixed amount.
    negative = bool(match['open']) or (sign or '+') != '+' or (pre or '+') != '+'
    return readings, Decimal(10) ** _SCALES.get(unit, 0), negative


def _readable(text, match):
    """False when a word character or range follows the figure, or a range ends at its digits."""
    if _UNREADABLE_AFTER.match(text, match.end()) is not None:
        return False
    start = match.start('num')
    return _RANGE_BEFORE.search(text, max(0, start - _RANGE_REACH), start) is None


def _marked_items(text, patterns):
    """The marked figures in text, each a dict with start, end and figure (None when unreadable).

    The answer and the sources share this scan, so a figure either side cannot
    read is None on both: refused in the answer, no evidence in a source, and
    never salvaged as a numeric prefix (``EUR 12abc`` is not ``EUR 12``).
    The leftmost complete amount owns its marker. A shared marker cannot turn
    ``1.20 EUR\n30 days`` into only ``EUR 30``. Conflicting units on the same
    number, and unsupported trailing qualifications, give no source evidence.
    """
    prefixed, suffixed, markers, following = patterns
    prefixes = list(prefixed.finditer(text))
    prefix_at_marker = {match.start('cur'): match for match in prefixes}
    candidates = prefixes + list(suffixed.finditer(text))
    selected = []
    for match in sorted(candidates, key=lambda item: item.start()):
        number = match.span('num')
        marker = match['cur']
        currency = _SUFFIX_WORDS[marker.lower()] if marker.lower() in _SUFFIX_WORDS else markers[marker]
        minor = marker.lower() in ('cent', 'cents')
        if selected and match.start() < selected[-1]['end']:
            previous = selected[-1]
            if number == previous['number']:
                next_prefix = prefix_at_marker.get(match.start('cur'))
                if match.re is suffixed and next_prefix is not None and next_prefix.span('num') != number:
                    continue  # EUR 1.20 USD 0.40: USD belongs to the next prefixed amount.
                if (currency, minor) != previous['unit']:
                    previous['figure'] = None
                    previous['end'] = max(previous['end'], match.end())
            continue
        figure = _figure(match) if _readable(text, match) else None
        if following.match(text, match.end()) is not None:
            figure = None  # e.g. 120 cents USD: never silently discard the explicit currency.
        if figure is not None and minor:
            readings, scale, negative = figure
            figure = readings, scale * Decimal('0.01'), negative
        selected.append(dict(start=match.start(), end=match.end(), number=number,
                             currency=currency, unit=(currency, minor), figure=figure))
    return selected


def _marked(text, patterns):
    """(start, written, currency, figure or None) for every marked figure in text (see ``_marked_items``)."""
    for item in _marked_items(text, patterns):
        yield item['start'], text[item['start']:item['end']].strip()[:_MAX_WRITTEN], item['currency'], item['figure']


def _multiples(text):
    """(start, written, figure) for every x-multiple, its touching sign included."""
    for match in _MULTIPLE.finditer(text):
        number = match['num']
        decimals = len(number.split('.', 1)[1]) if '.' in number else 0
        negative = (match['sign'] or '+') != '+'
        yield match.start(), match.group(0), ([(Decimal(number), decimals)], Decimal(1), negative)


def _sources(results, patterns):
    """(signed value, currency or None, kind) for every readable source figure."""
    found = []

    def add(figure, currency, kind):
        if figure is None:
            return  # Unreadable source text gives no evidence.
        readings, scale, negative = figure
        for magnitude, _ in readings:
            found.append(((-magnitude if negative else magnitude) * scale, currency, kind))

    def text(value, currency):
        whole = _WHOLE.fullmatch(value)
        if whole:
            add(_figure(whole), currency, 'number')
            return
        for _, _, marker, figure in _marked(value, patterns):
            add(figure, marker or currency, 'currency')
        for _, _, figure in _multiples(value):
            add(figure, None, 'x')

    stack = [(result, None) for result in reversed(results)]
    while stack:
        node, currency = stack.pop()
        if isinstance(node, dict):
            for key, value in node.items():
                if _CURRENCY_KEY.fullmatch(key) and isinstance(value, str) and _ISO.fullmatch(value.strip()):
                    currency = value.strip()
            stack.extend(
                (value, currency)
                for key, value in reversed(node.items())
                if not _excluded(key) and not _CURRENCY_KEY.fullmatch(key)
            )
        elif isinstance(node, list):
            stack.extend((item, currency) for item in reversed(node))
        elif isinstance(node, bool) or node is None:
            continue
        elif isinstance(node, int) or (isinstance(node, float) and math.isfinite(node)):
            found.append((Decimal(str(node)), currency, 'number'))
        elif isinstance(node, str):
            text(node, currency)
    return found


def _matches(value, decimals, scale, source):
    try:
        step = Decimal(1).scaleb(-decimals)
        scaled = source / scale
        return value in (scaled.quantize(step, ROUND_HALF_UP), scaled.quantize(step, ROUND_HALF_EVEN))
    except InvalidOperation:
        return False


def _stated(draft, patterns):
    """(position, written, currency, figure or None) for every marked figure and multiple."""
    stated = [(start, written, currency, figure, 'currency')
              for start, written, currency, figure in _marked(draft, patterns)]
    stated.extend((start, written, None, figure, 'x') for start, written, figure in _multiples(draft))
    return sorted(stated, key=lambda item: item[0])


# Bare numbers (numbers="all") ------------------------------------------------
# A bare figure: an optional touching sign, digits with optional "." or "," separators, and an optional percent.
# A leading-dot decimal (.5) is one figure, 0.5, not the digits after a dot.
_BARE = re.compile(
    r'(?P<sign>[-+−])?(?P<num>(?<![\d.,])\.\d+|\d+(?:[.,]\d+)*)'
    r'(?P<pct>[  ]?%|[  ](?i:percent|per[  ]cent)(?!\w))?'
)
_BARE_WHOLE = re.compile(r'\s*(?P<sign>[-+−])?(?P<num>\.\d+|\d+(?:[.,]\d+)*)(?P<pct>[  ]?%)?\s*')
# A scale word after a bare number (5 million, 1.2 billion) multiplies it, as on the marked path.
_BARE_SCALE = re.compile(r'(?:[ \t ]{1,3}|-)(?i:(?P<word>thousand|million|billion|trillion)s?)(?![A-Za-z])')
# The word directly after a whole number (one space, tab, no-break space or hyphen between): a list's length supports
# the number only when this word names the list.
_NEXT_WORD = re.compile(r'[ \t\xa0-]?(?P<word>[^\W\d_]+)')
_YEARS = (1900, 2099)  # Standalone four-digit years in this range are dates, not figures.
_MONTHS = (
    r'(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?'
    r'|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?(?![A-Za-z])'
)
_CLOCK = r'\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?'
_MERIDIEM = r'(?:[  ]?(?:[AaPp]\.[Mm]\.|[AaPp][Mm](?![A-Za-z])))'
# Spans whose digits are never bare figures: code, citations, links, dates, times, versions and list markers.
_EXEMPT_SPANS = tuple(re.compile(pattern) for pattern in (
    # Fenced code, to its close or the end. The closer is the opener's character, at least as long (CommonMark), and
    # a backtick opener's info string holds no backtick (```x``` is inline code, not a fence).
    r'(?ms)^[ \t]{0,3}(?:(?P<tick>`{3,})[^`\n]*|(?P<tilde>~{3,})[^\n]*)$.*?'
    r'(?:^[ \t]{0,3}(?(tick)(?P=tick)`*|(?P=tilde)~*)[ \t]*$|\Z)',
    r'(?<!`)(`+)(?!`).+?(?<!`)\1(?!`)',  # Inline code on one line.
    r'\[cite:[A-Za-z0-9_-]{1,128}\]|\[\^[^\]\s]{1,64}\]|\[\d{1,4}(?:[ \t]*[,–-][ \t]*\d{1,4}){0,16}\]',
    r'(?i)\b(?:[a-z][a-z0-9+.-]{0,31}://|www\.)[^\s<>]+',  # URLs.
    # Markdown link targets, one level of parentheses. "(" is excluded from the run, so a draft of many "](" never
    # rescans to its end (that was quadratic: 64 KB took 19 s).
    r'\]\((?:[^()\s]|\([^()\s]*\))*(?:[ \t]+"[^"\n]*")?\)',
    r'(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+',  # E-mail addresses.
    r'(?<![\w.])\d{4}-\d{1,2}-\d{1,2}(?:[T ]' + _CLOCK + r')?(?!\w)',  # ISO dates and timestamps.
    r'(?<![\w.,])\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4}(?![\w])',  # 01/03/2026, 1.3.2026, 01-03-2026.
    r'(?<![\w.])\d{1,2}(?:st|nd|rd|th)?[ \t]+(?:of[ \t]+)?' + _MONTHS + r'(?:,?[ \t]+\d{4}(?!\d))?',
    r'(?<![A-Za-z])' + _MONTHS + r'[ \t]+\d{1,2}(?:st|nd|rd|th)?(?!\d)(?:,?[ \t]+\d{4}(?!\d))?',
    r'(?<![\w.:])' + _CLOCK + _MERIDIEM + r'?(?![\w:])',  # 10:30, 17:30:15, 9:00 pm.
    r'(?<![\w.])\d{1,2}' + _MERIDIEM,  # 9am, 5 pm, 6 p.m.
    r'(?<![\w.:])\d+:\d+(?![\w:])',  # Ratios and scores (3:2) name a relation, not a quantity.
    r'(?<![\w.])[vV]?\d+(?:\.\d+){2,}(?!\w)',  # Dotted versions; v-prefixed ones are identifiers.
    r'(?m)^[ \t]*(?:>[ \t]*)*(?:#{1,6}[ \t]+)?\d{1,9}[.)](?=[ \t]|$)',  # Markdown ordered-list markers.
))


def _mask(text, patterns):
    """Bytearray over text: 1 where a digit is inside an exempt span or a marked figure the marked path checked.

    Only the marked figures ``_marked_items`` keeps are masked: a candidate it drops (``EUR`` ending one line and
    ``9`` starting the next, after ``1.20 EUR`` claimed the marker) was never checked, so its digits stay bare.
    """
    mask = bytearray(len(text))
    spans = [match.span() for pattern in _EXEMPT_SPANS for match in pattern.finditer(text)]
    spans.extend((item['start'], item['end']) for item in _marked_items(text, patterns))
    spans.extend(match.span() for match in _MULTIPLE.finditer(text))
    for start, end in spans:
        mask[start:end] = b'\x01' * (end - start)
    return mask


def _word(char):
    return bool(char) and (char.isalnum() or char == '_')


def _identifier(text, start, end, percent):
    """True when the digits are part of an identifier, path, ordinal or unit rather than a figure."""
    # A text edge reads as a space, so an empty string is never "in" the character sets below.
    before = text[start - 1] if start else ' '
    before2 = text[start - 2] if start > 1 else ' '
    after = text[end] if end < len(text) else ' '
    after2 = text[end + 1] if end + 1 < len(text) else ' '
    if before.isalnum() or (before == '_' and _word(before2)):  # A1, v3, x_5 (not _emphasis_).
        return True
    if before in '-‐‑' and before2.isalpha():  # ABC-000123, item-7
        return True
    if before in '#@' or (before in '/\\' and not before2.isdigit()) or (before in '.:' and _word(before2)):
        return True
    if percent:
        return False
    return after.isalnum() or (after == '_' and _word(after2))  # 5th, 3D, 10kg, 5_000


def _bare_tokens(text):
    """(start, end, negative, readings or None, percent, digits start, digits end, written) per bare figure."""
    for match in _BARE.finditer(text):
        sign, start = match['sign'], match.start()
        previous = text[start - 1] if start else ' '
        if sign and (_word(previous) or previous in ')]'):
            sign, start = None, match.start('num')  # 3-5 is a range, ABC-12 an identifier: not a sign.
        num = match['num']
        if num.count('.') >= 2 and ',' not in num:
            continue  # A dotted version or date the span patterns did not claim.
        readings = _readings(num) or None
        yield start, match.end(), (sign or '+') != '+', readings, bool(match['pct']), match.start('num'), \
            match.end('num'), text[start:match.end()][:_MAX_WRITTEN]


def _after_exempt_word(text, start, words):
    """True when the number follows one of ``exempt_after`` (case-insensitive, whole words).

    Only spaces, tabs, no-break spaces and ``*``/``_`` emphasis may separate them, at least one: ``Python 3`` and
    ``**Python** 3`` are exempt, ``Python: 3``, ``Python (3)`` and a number on the next line are not.
    """
    head = text[max(0, start - 160):start]
    stripped = head.rstrip(' \t *_')
    if not words or len(stripped) == len(head):
        return False
    lowered = stripped.lower()
    for word in words:
        word = word.lower()
        if lowered.endswith(word) and not _word(lowered[len(lowered) - len(word) - 1:len(lowered) - len(word)]):
            return True
    return False


def _forms(word):
    """A lower-case word and its singular readings: orders -> order, boxes -> box, categories -> category."""
    forms = {word}
    if word.endswith('ies') and len(word) > 3:
        forms.add(word[:-3] + 'y')
    if word.endswith('es') and len(word) > 2:
        forms.add(word[:-2])
    if word.endswith('s') and len(word) > 1:
        forms.add(word[:-1])
    return forms


def _list_names(key):
    """Forms a following word may take to name the list under key: the whole key or its last word (open_orders)."""
    words = _WORDS.findall(key)
    names = _forms(key.lower())
    if words:
        names |= _forms(words[-1].lower())
    return frozenset(names)


def _bare_sources(results):
    """(numbers, percentages, list lengths) from this turn's tool results.

    Numbers are JSON numbers and strings that are wholly a plain number. Percentages are strings that are wholly a
    percentage (``"81%"``): they keep their unit, so they support only the same percentage, never a count or a
    fraction read as one. Lengths map a Decimal length to the names of the lists that have it; ``None`` names a tool
    result that is itself a list. A list nested directly in another list has no name and gives no length.
    """
    numbers, percentages, lengths = [], [], {}
    stack = [(result, None, True) for result in results]
    while stack:
        node, key, top = stack.pop()
        if isinstance(node, dict):
            stack.extend(
                (value, name, False) for name, value in node.items()
                if not _excluded(name) and not _CURRENCY_KEY.fullmatch(name)
            )
        elif isinstance(node, list):
            if top or key is not None:
                lengths.setdefault(Decimal(len(node)), set()).add(None if top else key)
            stack.extend((item, None, False) for item in node)
        elif isinstance(node, bool) or node is None:
            continue
        elif isinstance(node, int) or (isinstance(node, float) and math.isfinite(node)):
            numbers.append(Decimal(str(node)))
        elif isinstance(node, str):
            whole = _BARE_WHOLE.fullmatch(node)
            if whole:
                negative = (whole['sign'] or '+') != '+'
                pool = percentages if whole['pct'] else numbers
                pool.extend(-value if negative else value for value, _ in _readings(whole['num']) or ())
    return numbers, percentages, lengths


def _message_values(message):
    """Magnitudes of every bare figure the user wrote: restating them is not a claim about data."""
    if not isinstance(message, str):
        return frozenset()
    return frozenset(
        value for *_, readings, _, _, _, _ in _bare_tokens(message) if readings for value, _ in readings
    )


def _near(ordered, target, decimals, scale, *, fraction=False):
    """Sources (sorted) that may round to target at its written precision: a bisected window, checked exactly."""
    half = Decimal(1).scaleb(-decimals) / 2
    low, high = (target - half) * scale, (target + half) * scale
    window = ordered[bisect.bisect_left(ordered, min(low, high)):bisect.bisect_right(ordered, max(low, high))]
    return any(_matches(target, decimals, scale, source) for source in window if not fraction or abs(source) <= 1)


def _length_supported(target, lengths, following):
    """True when a list of this length is named by the word after the number (any word for a top-level list)."""
    if following is None:
        return False
    forms = _forms(following)
    return any(key is None or not forms.isdisjoint(_list_names(key)) for key in lengths.get(target, ()))


def _bare_supported(readings, negative, percent, ordered, exact, percentages, lengths, following):
    for value, decimals in readings:
        target = -value if negative else value
        if percent:
            # A number: a fraction in [-1, 1] read as a percentage, or the same number already a percentage (JSON has
            # no percent type). A percentage string: only the same percentage, never its value read as a fraction.
            if _near(ordered, target, decimals, Decimal('0.01'), fraction=True):
                return True
            if _near(ordered, target, decimals, Decimal(1)) or _near(percentages, target, decimals, Decimal(1)):
                return True
        elif decimals == 0:
            if target in exact or _length_supported(target, lengths, following):
                return True
        elif _near(ordered, target, decimals, Decimal(1)):
            return True
    return False


def _bare_refused(context, patterns, magnitude):
    """(position, written) for every bare number or percentage the tool results do not support."""
    draft = context.draft
    settings = context.settings
    words = tuple(settings.get('exempt_after') or ())
    mask = _mask(draft, patterns)
    user_values = _message_values(context.user_message)
    numbers, percentages, lengths = _bare_sources(context.tool_results)
    if magnitude:
        numbers, percentages = [abs(number) for number in numbers], [abs(number) for number in percentages]
    ordered, exact, percentages = sorted(numbers), frozenset(numbers), sorted(percentages)
    refused = []
    for start, end, negative, readings, percent, num_start, num_end, written in _bare_tokens(draft):
        if mask[num_start] or _identifier(draft, num_start, num_end, percent):
            continue
        if readings is None:
            refused.append((start, written))  # Digits this grammar cannot read: refused, never salvaged.
            continue
        if magnitude:
            negative = False
        num = draft[num_start:num_end]
        if not negative and not percent and num.isdigit() and len(num) == 4 and _YEARS[0] <= int(num) <= _YEARS[1]:
            continue
        if _after_exempt_word(draft, start, words):
            continue
        if any(value in user_values for value, _ in readings):
            continue
        scale = None if percent else _BARE_SCALE.match(draft, end)
        if scale is not None:
            # 5 million: the scaled number, rounded at its written precision as marked figures are; the unscaled
            # number (a tool reporting in millions) still supports it below.
            factor = Decimal(10) ** _SCALES[scale['word'].lower()]
            if any(_near(ordered, -value if negative else value, decimals, factor) for value, decimals in readings):
                continue
        following = None if percent else _NEXT_WORD.match(draft, end)
        following = following and following['word'].lower()
        if not _bare_supported(readings, negative, percent, ordered, exact, percentages, lengths, following):
            refused.append((start, written))
    return refused


def _check(stage, context):
    patterns = _patterns(context.settings.get('currencies'))
    magnitude = context.settings.get('sign') == 'magnitude'
    sources = _sources(context.tool_results, patterns)
    refused = []
    for start, written, currency, figure, kind in _stated(context.draft, patterns):
        if figure is None:
            refused.append((start, written))  # A marked figure in a format this guard cannot read.
            continue
        readings, scale, negative = figure
        kinds = ('number', kind)
        pool = [s for s, c, kind in sources if kind in kinds and (currency is None or c in (None, currency))]
        if magnitude:
            pool, negative = [abs(s) for s in pool], False
        supported = any(
            _matches(-value if negative else value, decimals, scale, source)
            for value, decimals in readings
            for source in pool
        )
        if not supported:
            refused.append((start, written))
    if context.settings.get('numbers') == 'all':
        refused.extend(_bare_refused(context, patterns, magnitude))
        refused.sort(key=lambda item: item[0])  # Stable: marked mode keeps its exact order.
    refused = [written for _, written in refused]
    if not refused:
        return Verdict(True)
    return Verdict(
        False,
        reason="stated figures not found in this turn's tool results",
        refused_values=tuple(refused[:_MAX_REPORTED]),
    )


def value_in_tool_output(*, input_access='shared', tool_result_contract=None):
    if tool_result_contract not in (None, 'v1'):
        raise ValueError('invalid tool result contract')
    # Refused values are regex-constrained figures ("EUR 650", "3x", "EUR 1.2.3"): a marker,
    # sign, spacing or emphasis, digits, separators and a scale only, which cannot carry
    # instructions, so this guard opts in to echoing them in answer-stage retry feedback.
    return Guard(
        'value_in_tool_output',
        'value-in-tool-output-v2' if tool_result_contract is None else 'value-in-tool-output-v3-tool-result-v1',
        ('before_answer', 'final'),
        _check,
        echo_values=True,
        settings_schema=_SCHEMA,
        input_access=input_access,
    )
