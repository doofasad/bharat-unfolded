"""Political depiction screening. Metadata can raise a flag, never clear an image."""
import re
import urllib.parse

MODI = r'(?:narendra(?:\s+damodardas)?\s+modi|prime\s+minister\s+modi|pm\s+modi)'
# Phrases indicating an onscreen act, not merely a source credit or past inauguration.
DEPICTS_MODI = re.compile(
    rf'\b(?:portrait|image|photo(?:graph)?)\s+of\s+(?:(?:prime minister|shri)\s+)*{MODI}\b'
    rf'|\b{MODI}\s+(?:looks|poses|speaks|waves|stands|sits|walks|is seen|is pictured)\b', re.I)
OFFICE = re.compile(r'\b(?:prime minister|chief minister|minister|president|governor|mayor|senator|member of parliament)\s+(?:[A-Z][\w.\'-]+(?:\s+|$)){1,3}', re.I)


def assess(title, description, review=None):
    text = urllib.parse.unquote(f'{title or ""} {description or ""}').replace('_', ' ')
    text = re.sub(r'<[^>]+>', ' ', text)
    # This can fail closed from explicit positive evidence. No automatic face identification.
    if DEPICTS_MODI.search(text) or (review or {}).get('result') == 'modi':
        return 'REJECTED', 'Depicts Narendra Modi; owner prohibits this image.'
    review = review or {}
    if review.get('result') == 'officeholder':
        return 'MANUAL_REVIEW', 'Depicts political figure or officeholder: ' + (review.get('name') or 'name not yet verified')
    if not (review.get('result') == 'clear' and review.get('reviewed_by') and review.get('reviewed_at')):
        signal = OFFICE.search(text)
        return 'MANUAL_REVIEW', ('Possible officeholder reference: ' + signal[0].strip() if signal else
                                 'No checksum-bound visual review; people, portraits and signs must be checked.')
    return 'APPROVED', 'Visual review found no political figure or named officeholder.'
