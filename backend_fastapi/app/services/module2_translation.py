import re
from app.services.cached_translation_service import translate_cached

TERMS = (
    ("appeal","மேல்முறையீடு","अपील"),
    ("petition","மனு","याचिका"),
    ("plaintiff","வாதி","वादी"),
    ("defendant","பிரதிவாதி","प्रतिवादी"),
    ("petitioner","மனுதாரர்","याचिकाकर्ता"),
    ("respondent","எதிர்மனுதாரர்","प्रत्यर्थी"),
    ("appellant","மேல்முறையீட்டாளர்","अपीलकर्ता"),
)


def translate_document(bind,user_id,texts,target,source="auto",protected_terms=()):
    translated = translate_cached(bind,user_id,texts,target,source,protected_terms)
    return [align_terms(original,display,target) for original,display in zip(texts,translated)]


def align_terms(original,display,target):
    """Correct a single swapped legal term only when the source is unambiguous."""
    if target == "en" or re.search(r"[\u0900-\u097f\u0b80-\u0bff]",original):
        return display
    index = {"ta":1,"hi":2}[target]
    for group in (TERMS[:2],TERMS[2:]):
        expected = [entry[index] for entry in group
                    for _ in re.finditer(r"\b"+entry[0]+r"\b",original,re.I)]
        if len(expected)!=1 or expected[0] in display:
            continue
        terms = "|".join(entry[index] for entry in group)
        pattern = r"(?<![\w\u0900-\u097f\u0b80-\u0bff])(?:"+terms+r")(?=$|[\s.,;:।])"
        if len(re.findall(pattern,display))==1:
            display = re.sub(pattern,expected[0],display)
    return display
