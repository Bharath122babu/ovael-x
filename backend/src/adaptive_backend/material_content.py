"""Bounded, lossless source spans and conservative extraction quality metadata."""
from __future__ import annotations

import posixpath
import re
import xml.etree.ElementTree as ET


def spans(text: str, size: int = 3000):
    """Cover the entire input exactly once; offsets refer to the original text."""
    start = 0
    while start < len(text):
        end = min(len(text), start + size)
        if end < len(text):
            boundary = max(text.rfind('\n', start + size // 2, end), text.rfind(' ', start + size // 2, end))
            if boundary > start:
                end = boundary + 1
        yield start, end, text[start:end]
        start = end


STOPWORDS = frozenset('a an the this that these those it is are was were be been to of in on for and or with as at by i me my you your we our please explain teach understand using use about how why what does do can could would should tell give more again step next question answer notes book material lesson learn learning topic'.split())


def terms(text: str) -> set[str]:
    tokens = {t for t in re.findall(r'[^\W_]+', text.casefold(), re.UNICODE) if len(t) > 2 and t not in STOPWORDS}
    # A small symmetric English plural normalization keeps “cells” searchable
    # without introducing a language-model or embedding dependency.
    return {t[:-1] if t.isascii() and len(t) > 4 and t.endswith('s') and not t.endswith(('ss','us','is')) else t for t in tokens}


def relevant_span(text: str, query: str, limit: int = 2400) -> tuple[str, int, int]:
    if len(text) <= limit:
        return text, 0, len(text)
    tokens = terms(query)
    matches = [m for m in re.finditer(r'[^\W_]+', text) if terms(m.group()) & tokens]
    best = max(matches, key=lambda m: len(terms(text[max(0, m.start()-limit//3):m.start()+limit*2//3]) & tokens), default=None)
    start = max(0, min((best.start() - limit // 3) if best else 0, len(text) - limit))
    return text[start:start+limit], start, start+limit


def quality(text: str, *, method: str, confidence=None, warnings=()) -> dict:
    reasons = list(warnings)
    if confidence is not None and confidence < .65:
        reasons.append('low_ocr_confidence')
    if confidence is None and method in {'pytesseract', 'configured-vision-ocr', 'mimo-v2.5-vision-ocr'}:
        reasons.append('unknown_ocr_confidence')
    if text.count('\ufffd') > max(2, len(text) * .01):
        reasons.append('invalid_text_encoding')
    usable = bool(text.strip()) and not any(r in reasons for r in ('low_ocr_confidence', 'unknown_ocr_confidence', 'invalid_text_encoding'))
    return {'method': method, 'confidence': confidence, 'quality': 'usable' if usable else ('needs_review' if text.strip() else 'empty'),
            'indexable': usable, 'warnings': list(dict.fromkeys(reasons)), 'extraction_version': 2}


def headings(text: str) -> list[str]:
    return [line.strip().lstrip('#').strip()[:200] for line in text.splitlines()
            if re.match(r'^\s*(#{1,6}\s+|(?:chapter|unit|section)\s+\w+)', line, re.I)][:100]


def epub_order(archive) -> list:
    """Use container/package spine, rejecting resources outside the archive."""
    ns = {'c': 'urn:oasis:names:tc:opendocument:xmlns:container', 'p': 'http://www.idpf.org/2007/opf'}
    try:
        container = ET.fromstring(archive.read('META-INF/container.xml'))
        package_name = container.find('c:rootfiles/c:rootfile', ns).attrib['full-path']
        package = ET.fromstring(archive.read(package_name))
        manifest = {e.attrib['id']: e.attrib for e in package.findall('p:manifest/p:item', ns)}
        result = []
        for ref in package.findall('p:spine/p:itemref', ns):
            item = manifest[ref.attrib['idref']]
            if item.get('media-type') not in {'application/xhtml+xml', 'text/html'}:
                continue
            path = posixpath.normpath(posixpath.join(posixpath.dirname(package_name), item['href'].split('#')[0]))
            if path.startswith(('/', '../')) or ':' in path:
                raise ValueError('Unsafe EPUB spine resource')
            result.append(archive.getinfo(path))
        if not result:
            raise ValueError('EPUB has no readable spine')
        return result
    except (ET.ParseError, KeyError, AttributeError) as exc:
        raise ValueError('EPUB reading order is invalid or missing') from exc


def office_blocks(document):
    """Preserve body paragraph/table order, including nested table contents."""
    from docx.oxml.ns import qn
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    def walk(element, parent):
        for child in element:
            if child.tag == qn('w:p'):
                yield Paragraph(child, parent).text
            elif child.tag == qn('w:tbl'):
                table = Table(child, parent)
                for row in table.rows:
                    yield ' | '.join('\n'.join(walk(cell._tc, cell)) for cell in row.cells)
    return '\n'.join(walk(document.element.body, document))
