import re
try:
    from scripts.aheng_offer_match import offers, flatten
except ImportError:
    from aheng_offer_match import offers, flatten

def features(s):
    money = re.findall('REDACTED_1', s)
    return [float(bool(re.search(p, s))) for p in ('REDACTED_2', 'REDACTED_3', 'REDACTED_4', 'REDACTED_5', 'REDACTED_6', 'REDACTED_7', 'REDACTED_8', 'REDACTED_9', 'REDACTED_10', 'REDACTED_11', 'REDACTED_12', 'REDACTED_13', 'REDACTED_14')] + [int(bool(money)), int(len(money) > 1), int(bool(money and re.search('REDACTED_15', s)))]

def windows(text):
    lines = [x.strip() for x in re.findall('REDACTED_16', text) if len(x.strip()) >= 5]
    return [x for x in lines if len(x) <= 100]

def select(text, weights):
    seq = windows(text)
    if len(seq) < 2:
        return ''
    score = lambda s: sum((v * w for v, w in zip(features(s), weights, strict=True)))
    priced = [s for s in seq if features(s)[-1] and (not features(s)[9]) and offers(s)]
    if priced:
        return max(priced, key=lambda s: (features(s)[-2], features(s)[0], score(s)))
    return ''
WEIGHTS = (0.025109353152895034, -0.003021593135413788, -0.9838523900625701, 1.1073647890052503, -0.3191025849604373, 0.0, 0.0, 0.549422056042771, 0.09114562768725051, -0.4892110735339936, -0.4512654668204573, 0.07733742485729947, 0.13892379203933844, 0.6971330942799919, 0.0, 0.25074445775706894)

def _preserve_opening(request):
    return bool(re.search('REDACTED_17', request))

def quote(payload):
    source = payload.get('dialogue_events')
    if not isinstance(source, str):
        source = '\n'.join((r['REDACTED_18'] for r in payload.get('store_facts', []) if isinstance(r, dict) and isinstance(r.get('REDACTED_18'), str)))
    if not source or not re.search('REDACTED_19', source):
        return ''
    if _preserve_opening(str(payload.get('current_requirement', ''))):
        return ''
    refs = payload.get('REDACTED_20', {})
    if not refs or not all((re.search('REDACTED_21', v) for v in refs.values())):
        return ''
    result = select(source, WEIGHTS)
    if result not in source or not re.search('REDACTED_22', result):
        return ''
    if re.search('REDACTED_23', result):
        return ''
    return result

def demonstrated_opening(payload):
    request = payload.get('current_requirement')
    if not isinstance(request, str) or len(payload.get('REDACTED_20', {})) != 1:
        return None
    if _preserve_opening(request) or re.search('REDACTED_24', request):
        return None
    examples = list(re.finditer('REDACTED_25', request))
    if len(examples) != 1:
        return None
    demo = examples[0][1]
    if 'REDACTED_26' in demo:
        demo = demo.split('REDACTED_26', 1)[1]
    if re.search('REDACTED_27', demo):
        return None
    prices = offers(demo)
    actual = offers(flatten(payload.get('store_facts', [])))
    if len(prices) != 1 or len(actual) != 1:
        return None
    unit, meal = (prices[0], actual[0])
    if not (unit['each'] and unit['REDACTED_28'] and (not unit['total_range']) and meal['people'] and meal['total'] and (not meal['REDACTED_28'])):
        return None
    low, high = unit['each']
    first, last = meal['people']
    counts = [n for n in range(first, last + 1) if low * n < meal['total'] < high * n]
    if len(counts) != 1:
        return None
    return (demo, meal['price_quote'], counts[0])
