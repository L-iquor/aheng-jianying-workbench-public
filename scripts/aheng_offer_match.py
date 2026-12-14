import math
import re
_NUMBER = 'REDACTED_1'
_PRICE = re.compile('REDACTED_2' + _NUMBER + 'REDACTED_3')
_SIZE = re.compile('REDACTED_4')

def number(s):
    if s == 'REDACTED_5':
        return 2
    if re.fullmatch('REDACTED_6', s):
        return float(s)
    if not re.fullmatch('REDACTED_7', s):
        return 0
    if 'REDACTED_8' in s:
        a, b = s.split('REDACTED_8', 1)
        return number(a or 'REDACTED_9') * 100 + number(b.lstrip('REDACTED_10'))
    if 'REDACTED_11' in s:
        a, b = s.split('REDACTED_11', 1)
        return number(a or 'REDACTED_9') * 10 + number(b)
    return int(''.join((str('REDACTED_12'.index(c)) for c in s.replace('REDACTED_13', 'REDACTED_14'))) or '0')

def flatten(facts):
    if isinstance(facts, dict):
        if 'REDACTED_15' in facts and 'REDACTED_16' in facts:
            return str(facts['REDACTED_15']) + str(facts['REDACTED_16'])
        return 'REDACTED_17'.join((str(k) + flatten(v) for k, v in facts.items() if v))
    if isinstance(facts, (tuple, list)):
        return 'REDACTED_17'.join((flatten(x) for x in facts))
    return str(facts or '')

def offers(text):
    text = re.sub('REDACTED_18', 'REDACTED_19', text)
    text = re.sub('REDACTED_20', 'REDACTED_21', text)
    text = re.sub('REDACTED_22', lambda m: m[1] + 'REDACTED_23' + m[2] if number(m[2]) - number(m[1]) == 1 else m[0], text)
    rough = re.compile('REDACTED_24' + _NUMBER + 'REDACTED_25')
    ranges = [m for m in rough.finditer(text) if 'REDACTED_26' in m[0] or 'REDACTED_27' in m[0] or re.search('REDACTED_28', text[max(0, m.start() - 7):m.start()])]
    cuts = sorted(ranges + [m for m in _PRICE.finditer(text) if not any((r.start() < m.end() and r.end() > m.start() for r in ranges))], key=lambda m: m.start())
    sizes = list(_SIZE.finditer(text))
    result = []
    for j, m in enumerate(cuts):
        before = text[max(0, m.start() - 9):m.start()]
        if re.search('REDACTED_29', before):
            continue
        after = text[m.end():m.end() + 13]
        if re.match('REDACTED_30', after) or re.search('REDACTED_31', before):
            continue
        if m[0].endswith('REDACTED_26') and re.match('REDACTED_32', after):
            continue
        if re.search('REDACTED_33', before) and m[0].endswith('REDACTED_26'):
            continue
        if m[0] in ('REDACTED_34', 'REDACTED_35') and (not re.search('REDACTED_36', before)):
            continue
        if re.match('REDACTED_37', text[m.end():]):
            continue
        if text[m.end():].startswith(('REDACTED_38', 'REDACTED_39', 'REDACTED_40', 'REDACTED_41', 'REDACTED_42', 'REDACTED_43')):
            continue
        if m[0].endswith('REDACTED_26') and re.match('REDACTED_44', text[m.end():]):
            continue
        approximate = m.re is rough
        value = number(m['num']) + number(m.groupdict().get('tail') or '') / 10
        extra = re.match('REDACTED_45', after)
        if extra and m.groupdict().get('tail'):
            value = round(value + number(extra[1]) / 100, 2)
        unit = 100 if value >= 100 and value % 100 == 0 else 10 if value % 10 == 0 else 1
        upper = value + unit if approximate else value
        if not 0 < value < 100000:
            continue
        left = cuts[j - 1].end() if j else 0
        right = cuts[j + 1].start() if j + 1 < len(cuts) else len(text)

        def distance(s):
            return max(m.start() - s.end(), s.start() - m.end(), 0)
        size = min((s for s in sizes if left <= s.start() < right and distance(s) <= 80 and (min(cuts, key=lambda x: max(x.start() - s.end(), s.start() - x.end(), 0)) == m)), key=distance, default=None)
        count = tuple(sorted((int(number(size[1])), int(number(size[2] or size[1]))))) if size else ()
        if count and (not 1 <= count[0] <= count[1] <= 200):
            count = ()
        personal = bool(re.search('REDACTED_28', before) or re.match('REDACTED_46', text[m.end():]))
        total = None if personal or approximate else value
        pp = (value, upper) if personal else (value / count[1], upper / count[0]) if count else ()
        result.append(dict(total=total, total_range=() if personal else (value, upper), approximate=approximate, people=count, each=pp, price_quote=m[0] + (extra[0] if extra and m.groupdict().get('tail') else ''), size_quote=size[0] if size else '', offset=m.start()))
    return result

def _near(a, b):
    return math.exp(-abs(math.log(a / b)) * 2)

def _span(a, b):
    if not a or not b:
        return 0.0
    return (_near(a[0], b[0]) + _near(a[1], b[1])) / 2

def _tags(text):
    text = re.sub('REDACTED_47', '', text)
    tags = set(re.findall('REDACTED_48', text))
    if 'REDACTED_49' in tags:
        tags.add('REDACTED_50')
    if re.search('REDACTED_51', text):
        tags.add('REDACTED_52')
    if tags & {'REDACTED_53', 'REDACTED_54', 'REDACTED_55', 'REDACTED_56', 'REDACTED_57', 'REDACTED_58', 'REDACTED_59', 'REDACTED_60', 'REDACTED_49', 'REDACTED_61', 'REDACTED_62', 'REDACTED_63'}:
        tags.add('REDACTED_52')
    if tags & {'REDACTED_64', 'REDACTED_65', 'REDACTED_66', 'REDACTED_67'}:
        tags.add('REDACTED_68')
    tags.discard('REDACTED_69')
    if re.search('REDACTED_70', text):
        tags.add('REDACTED_71')
    return tags

def ranked(requirement, facts, candidates):
    text = flatten(facts)
    query = offers(text) or offers(requirement)
    tags = _tags(text)

    def phrases(v):
        return {line[i:i + 3] for line in re.findall('REDACTED_72', v) for i in range(len(line) - 2)}
    supplied = phrases(requirement)
    if not query and (not tags):
        return []

    def overlap(a, b):
        return 3 * _span(a['total_range'], b['total_range']) + 3 * _span(a['each'], b['each']) + 3 * _span(a['people'], b['people'])
    ranked_rows = []
    for row in candidates:
        raw = row['full_text']
        found = offers(raw)
        best, offer = max(((overlap(a, b), b) for a in query for b in found), key=lambda x: x[0], default=(0, None))
        rt = _tags(raw)
        product = len(tags & rt)
        score = best + 1.4 * min(product, 4)
        if 'REDACTED_73' in rt and 'REDACTED_73' not in tags and ('REDACTED_73' in raw[:65]):
            score -= 2
        if supplied:
            score += min(4.0, 2.0 * len(supplied & phrases(raw)))
        ranked_rows.append((score, row, offer))
    return sorted(ranked_rows, key=lambda v: -v[0])

def shortlist(requirement, facts, candidates):
    if len(candidates) <= 5:
        return candidates
    ranked_rows = ranked(requirement, facts, candidates)
    if not ranked_rows or ranked_rows[0][0] < 1.3:
        return candidates
    seen = set()
    keep = []
    for _, row, _ in ranked_rows:
        signature = re.sub('REDACTED_74', '', row['full_text'])
        if signature in seen:
            continue
        grams = {signature[i:i + 4] for i in range(len(signature) - 3)}
        if grams and any((len(grams & {prior[i:i + 4] for i in range(len(prior) - 3)}) > 0.6 * min(len(grams), len(prior) - 3) for prior in seen if len(prior) > 8)):
            continue
        seen.add(signature)
        keep.append(row)
        if len(keep) == 5:
            break
    return keep
