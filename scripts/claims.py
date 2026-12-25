#!/usr/bin/env python3
"""Flag copy that states a fact someone should be able to back up.

  python3 scripts/claims.py                 # the selected preset; report only
  python3 scripts/claims.py --preset agency # another preset
  python3 scripts/claims.py --strict        # exit 1 while any claim is unapproved
  python3 scripts/claims.py --json

Looks at the text a preset actually renders (sections used by its pages) for prices,
percentages, counts ("200 clients", "twenty years"), ratings, testimonials, opening hours
("24/7"), time promises ("same-day service"), free offers, phone numbers, and absolute
words ("best", "guaranteed", "award-winning"). It cannot tell true from false; it points
at what a person must confirm.

Approve a claim by adding the field's exact rendered text to the preset's "approved_claims"
list once the business has confirmed it. A phrase inside the text is not enough: approving
"We" once approved every price, count and guarantee in any sentence containing it. Exact text
also means editing the copy revokes its approval, because the new wording no longer matches.
Client copies start with no approvals (scripts/factory.py apply_preset drops the list).
"""
import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
NUMBER_WORDS = (r'(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|sixty|'
                r'seventy|eighty|ninety|a hundred|hundreds of|thousands of|dozens of|a dozen)')
RULES = [
    ('PRICE', r'[$€£]\s?\d[\d,.]*\s?(?:k\b)?', 'a price or amount'),
    ('PERCENT', r'\b\d+(?:\.\d+)?\s?(?:%|percent\b)', 'a percentage'),
    ('COUNT', r'(?i)\b(?:\d[\d,]*\+?|' + NUMBER_WORDS + r')\s+(?:[a-z-]+\s+){0,2}?(?:clients|customers|projects|years|decades|sites|'
              r'websites|businesses|reviews|patients|members|families|students|donors|volunteers|locations|generations)\b'
              r'|\b(?:decades|generations) of\b',
     'a count of clients, years, or results'),
    ('HOURS', r'(?i)\b24\s?/\s?7\b|\b24[- ]hours?\b|\bround[- ]the[- ]clock\b|\balways open\b|\bopen (?:every day|7 days|seven days)\b',
     'opening hours or availability'),
    ('SPEED', r'(?i)\b(?:same|next)-day\b|\b(?:same|next) day (?:service|delivery|repairs?|appointments?|turnaround|'
              r'response|call[- ]?outs?|shipping|installation)\b|\b(?:within|in under|in less than)\s+(?:\d+|an?|' + NUMBER_WORDS + r')\s+'
              r'(?:minutes?|hours?|(?:business |working )?days?|weeks?)\b', 'a time promise'),
    ('FREE', r'(?i)\bfree\s+(?:[a-z-]+\s+)?(?:estimates?|quotes?|consultations?|delivery|shipping|inspections?|trials?|returns?|'
             r'call[- ]?outs?|assessments?|audits?|visits?|samples?)\b|\bno[- ](?:obligation|call[- ]?out fees?|hidden fees?)\b|'
             r'\bat no (?:extra )?(?:cost|charge)\b', 'a free offer or fee promise'),
    ('STANDING', r'(?i)\bfamily[- ](?:owned|run|operated)\b|\blocally[- ]owned\b|'
                 r'\bemergency (?:service|call[- ]?outs?|repairs?|appointments?)\b|\bsatisfaction\b',
     'a statement about who runs the business or what it promises'),
    # ponytail: North American and plain international shapes; a business's own number still needs confirming.
    ('PHONE', r'(?<![\w/.-])(?:\+\d{1,3}[\s.-]?)?(?:\(\d{3}\)\s?|\d{3}[\s.-])\d{3}[\s.-]\d{4}(?!\d)', 'a phone number'),
    ('RATING', r'(?i)\b\d(?:\.\d)?[\s-]?(?:stars?|/\s?5|out of 5)\b', 'a rating'),
    ('SINCE', r'(?i)\b(?:since|established(?: in)?|est\.?|founded in)\s+(?:1[89]|20)\d\d\b', 'a founding date'),
    ('ABSOLUTE', r'(?i)(?<!\w)(?:best|#1|number one|leading|top[- ]rated|award[- ]winning|world[- ]class|unmatched|'
                 r'unbeatable|guarantee[sd]?|proven|certified|accredited|licensed|insured|bonded|warrant(?:y|ies|ied)|fastest|cheapest|lowest price)\b',
     'an absolute or credential claim'),
]
# Every testimonial is a claim that a real person said it.
QUOTE_MODULES = {'testimonials'}

SKIP_KEYS = ('url', 'image', 'variant', 'group', 'art', 'file', 'heading_file', 'email', 'phone',
             'formAction', 'weights', 'fallback', 'tracking', 'accent')

def site_strings(root):
    """(source path, None, text) for the site text a preset renders but does not contain.

    Brand and form data live outside the preset, so scanning only the preset reported zero claims
    for a site whose contact form still offered monetary ranges."""
    # ponytail: a line scanner, not a YAML parser. PyYAML is not on a bare machine and these checks
    # promise to need no packages. Every value is read as text, so a block scalar is still scanned;
    # the path of a finding is its line number. Swap in yaml.safe_load if the files gain flow syntax.
    import factory
    for name in ('data/site.yaml', 'data/contact.yaml', 'data/strings.json'):
        source = Path(root) / name
        if not source.is_file():
            continue
        if name.endswith('.json'):  # fixed template wording: one "key": "value" per entry
            for key, value in json.loads(source.read_text()).items():
                yield f'{name}:{key}', None, value
            continue
        for number, line in enumerate(source.read_text().splitlines(), 1):
            key, value = re.match(r'\s*(?:-\s+)?(?:([A-Za-z_][\w-]*):(?:\s+|$))?(.*)$', line).groups()
            if key in SKIP_KEYS or not value.strip() or line.lstrip().startswith('#'):
                continue
            try:
                value = factory.yaml_scalar(value)
            except ValueError:
                pass
            yield f'{name}:{number}', None, value

def content_strings(preset, root):
    """(source path, None, text) for the Markdown a preset's pages render, detail pages included.

    Uses the build's own retention rule (factory.retained_details) so this scans what actually
    renders: a detail page the preset never links is pruned before Hugo sees it."""
    root = Path(root)
    content = root / 'content'
    if not content.is_dir():
        return
    sys.path.insert(0, str(ROOT / 'scripts'))
    import factory
    keys = set(preset.get('pages', {}))
    kept = {page.resolve() for page in factory.retained_details(content, preset)[0]}
    for source in sorted(content.rglob('*.md')):
        if source.name == '_index.md':
            # A home or section page is drawn from the preset alone (head.html and compose.html),
            # so this file's title, description and body never reach a visitor. Scanning it let a
            # stale copy of wording already fixed in the preset keep blocking a release.
            continue
        section = source.relative_to(content).parts[0]
        if source.parent != content and section in ('services', 'work'):
            if source.resolve() not in kept:
                continue
        elif source.parent != content and section not in keys:
            continue
        yield source.relative_to(root).as_posix(), None, source.read_text()

def paragraphs(text):
    """(line number, text) for each front matter value and body paragraph, so one can be approved alone."""
    front = re.match(r'---\n.*?\n---\n', text, re.S)
    head = front.end() if front else 0
    for number, line in enumerate(text[:head].splitlines(), 1):
        key, value = re.match(r'\s*(?:-\s+)?(?:([A-Za-z_][\w-]*):(?:\s+|$))?(.*)$', line).groups()
        if key not in SKIP_KEYS and value.strip() not in ('', '---'):
            yield number, value.strip().strip('"\'')
    for block in re.finditer(r'\S.*?(?=\n\s*\n|\s*\Z)', text[head:], re.S):
        yield text.count('\n', 0, head + block.start()) + 1, block.group(0)

def rendered_strings(preset):
    """(json path, module, text) for every string the preset's pages render."""
    used = {}
    for page, definition in preset.get('pages', {}).items():
        for section in definition.get('sections', []):
            used.setdefault(section.get('content'), section.get('module'))
    def walk(value, path, module):
        if isinstance(value, str):
            yield path, module, value
        elif isinstance(value, dict):
            for key, item in value.items():
                if key not in SKIP_KEYS:
                    yield from walk(item, f'{path}.{key}', module)
        elif isinstance(value, list):
            for i, item in enumerate(value):
                yield from walk(item, f'{path}[{i}]', module)
    for key, module in used.items():
        yield from walk(preset.get('sections', {}).get(key), f'sections.{key}', module)
    yield from walk(preset.get('strings') or {}, 'strings', None)
    for page, definition in preset.get('pages', {}).items():
        for field in ('title', 'seo_title', 'description'):
            if isinstance(definition.get(field), str):
                yield f'pages.{page}.{field}', None, definition[field]

def unsourced_numbers(preset, source):
    """(json path, number) for each number a preset would publish that its source text never states.

    A draft may only use facts from its brief, and an invented price, year, count or phone number
    is the costliest invention to miss. Digits are compared without their punctuation, so "$1,200"
    in the copy matches "1200" in the brief."""
    # ponytail: numbers only. An invented name or place needs a second model pass or a person;
    # "two owners" in the brief and "2 owners" in the copy is reported, which costs one glance.
    token_re = re.compile(r'\d(?:[\d,.:/()-]*\d)?')
    # Preserve full numeric tokens (stripping punctuation) and split range/time/date separators
    # (like 9-5, 8:00, 12/24) without exploding comma-grouped numbers like 1,200 into 1 and 200.
    def extract(text):
        found = set()
        for m in token_re.findall(text):
            found.add(re.sub(r'\D', '', m))
            for part in re.split(r'[:/\-()]', m):
                d = re.sub(r'\D', '', part)
                if d:
                    found.add(d)
        return found
    known = extract(source)
    # Also allow phone numbers written with spaces (e.g. "479 555 0100" matching "479-555-0100").
    for m in re.findall(r'\d[\d\s()-]{6,}\d', source):
        known.add(re.sub(r'\D', '', m))
    unsourced = []
    for path, _, text in rendered_strings(preset):
        for m in token_re.findall(text):
            full = re.sub(r'\D', '', m)
            if full in known:
                continue
            parts = [re.sub(r'\D', '', p) for p in re.split(r'[:/\-()]', m)]
            parts = [p for p in parts if p]
            if parts and all(p in known for p in parts):
                continue
            unsourced.append((path, m))
    return unsourced

def denied(sentence, start):
    """A question asks rather than claims, and 'not a guarantee' denies one: neither needs proof.
    A denial ends at a comma: "No hidden fees, $99 a month" still states a price."""
    if sentence.rstrip().endswith('?'):
        return True
    return bool(re.search(r"(?i)\b(?:not|no|never|without|don't|doesn't|cannot|can't|isn't)\b(?:[\s-]+[\w'’]+){0,3}[\s-]*$",
                          sentence[:start]))

def find(preset, root=None):
    """Findings for a preset. With `root`, also the site data and Markdown its pages render."""
    approved = {a.strip() for a in preset.get('approved_claims') or [] if isinstance(a, str) and a.strip()}
    findings = []
    sources = list(rendered_strings(preset))
    if root:
        sources += list(site_strings(root))
        for path, _, whole in content_strings(preset, root):
            if whole.strip() in approved:  # a whole file approved before paragraphs could be
                approved.update(part for _, part in paragraphs(whole))
            sources += [(f'{path}:{number}', None, part) for number, part in paragraphs(whole)]
    for key in {s.get('content') for d in preset.get('pages', {}).values() for s in d.get('sections', []) if s.get('module') == 'stats'}:
        # A stat's number and label are separate fields; read together, "500+" and "Happy clients" is a claim.
        for i, item in enumerate((preset.get('sections', {}).get(key) or {}).get('items') or []):
            sources.append((f'sections.{key}.items[{i}]', None, f'{item.get("text", "")} {item.get("title", "")}'))
    for path, module, text in sources:
        hits = [(code, m.group(0), why) for sentence in re.split(r'(?<=[.!?])\s+', text)
                for code, pattern, why in RULES for m in re.finditer(pattern, sentence)
                if not denied(sentence, m.start())]
        if module in QUOTE_MODULES and re.search(r'\.text$', path):
            hits.append(('TESTIMONIAL', text[:60], 'a quote attributed to a real person'))
        for code, match, why in hits:
            findings.append(dict(code=f'CLAIM_{code}', path=path, match=match.strip(), text=text, reason=why,
                                 approved=text.strip() in approved))
    return findings

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--preset', help='Preset slug (default: the one selected in data/factory.json)')
    parser.add_argument('--strict', action='store_true', help='Exit 1 while any claim is unapproved')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    slug = args.preset or json.loads((ROOT / 'data/factory.json').read_text())['preset']
    path = ROOT / 'data/presets' / f'{slug}.json'
    if not path.is_file():
        parser.error(f'No preset {slug}.')
    findings = find(json.loads(path.read_text()), root=ROOT)
    open_items = [f for f in findings if not f['approved']]
    if args.json:
        json.dump(dict(ok=not open_items, preset=slug, findings=findings), sys.stdout, indent=2, ensure_ascii=False)
        sys.stdout.write('\n')
    else:
        for f in findings:
            mark = 'approved' if f['approved'] else 'CONFIRM '
            print(f'{mark}  {f["path"]}: {f["reason"]} — "{f["match"]}"')
        print(f'{slug}: {len(open_items)} claim(s) to confirm, {len(findings) - len(open_items)} approved. '
              f'Approve confirmed ones in "approved_claims" in {path.relative_to(ROOT)}.', file=sys.stderr)
    return 1 if args.strict and open_items else 0

if __name__ == '__main__':
    sys.exit(main())
