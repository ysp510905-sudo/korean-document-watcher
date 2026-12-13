"""Translate text in a DOCX while keeping its existing structures and media."""

import re
from zipfile import BadZipFile, ZipFile

from lxml import etree

from documents import DocumentError
from translation import process_sections


_DOCUMENT = "word/document.xml"
_WORD_PART = re.compile(r"word/(?:document|header\d+|footer\d+|footnotes|endnotes)\.xml")
_SPACE = "{http://www.w3.org/XML/1998/namespace}space"


def _paragraph_groups(root, w):
    """Group adjacent text with the same formatting, within one paragraph."""
    separators = {w + name for name in ("br", "cr", "tab", "drawing", "pict", "object", "fldSimple")}
    wrappers = {w + name for name in ("hyperlink", "sdtContent", "ins", "moveTo")}
    for paragraph in root.iter(w + "p"):
        nodes = []
        previous_style = None
        field_depth = 0
        # Traverse inline wrappers only. Nested text-box paragraphs are handled
        # independently by root.iter(), and field instructions stay in place.
        tokens = paragraph.iterdescendants()
        for node in tokens:
            parent = node.getparent()
            ancestor = parent
            boundary = None
            while ancestor is not paragraph and ancestor.tag not in {w + "p", w + "fldSimple", w + "del", w + "moveFrom"}:
                if boundary is None and ancestor.tag in wrappers:
                    boundary = ancestor
                ancestor = ancestor.getparent()
            if ancestor is not paragraph:
                continue
            if node.tag == w + "fldChar":
                action = node.get(w + "fldCharType")
                if action == "begin":
                    field_depth += 1
                elif action == "end":
                    field_depth = max(0, field_depth - 1)
            if node.tag in separators or node.tag == w + "fldChar":
                if nodes:
                    yield nodes
                    nodes = []
                previous_style = None
            if node.tag != w + "t" or parent.tag != w + "r" or field_depth:
                continue
            properties = parent.find(w + "rPr")
            style = (boundary, etree.tostring(properties, with_tail=False) if properties is not None else None)
            if nodes and style != previous_style:
                yield nodes
                nodes = []
            nodes.append(node)
            previous_style = style
        if nodes:
            yield nodes


def _summary_paragraph(w, text, *, heading=False, new_page=False):
    paragraph = etree.Element(w + "p")
    properties = etree.SubElement(paragraph, w + "pPr")
    spacing = etree.SubElement(properties, w + "spacing")
    spacing.set(w + "after", "190" if heading else "120")
    run = etree.SubElement(paragraph, w + "r")
    run_properties = etree.SubElement(run, w + "rPr")
    fonts = etree.SubElement(run_properties, w + "rFonts")
    for family in ("ascii", "hAnsi", "eastAsia"):
        fonts.set(w + family, "Malgun Gothic")
    if heading:
        etree.SubElement(run_properties, w + "b")
    etree.SubElement(run_properties, w + "sz").set(w + "val", "36" if heading else "22")
    node = etree.SubElement(run, w + "t")
    node.set(_SPACE, "preserve")
    node.text = text
    if new_page:
        etree.SubElement(run, w + "br").set(w + "type", "page")
    return paragraph


def translate_docx(source, target, model, report):
    try:
        with ZipFile(source) as original:
            parser = etree.XMLParser(resolve_entities=False, no_network=True)
            names = sorted(
                (name for name in original.namelist() if _WORD_PART.fullmatch(name)),
                key=lambda name: (name != _DOCUMENT, name),
            )
            parts = {name: etree.fromstring(original.read(name), parser) for name in names}
            document = parts[_DOCUMENT]
            w = "{" + etree.QName(document).namespace + "}"
            body = document.find(w + "body")
            if body is None:
                raise DocumentError("DOCX에서 문서 본문을 찾지 못했습니다.")
            groups, texts = [], []
            for root in parts.values():
                for nodes in _paragraph_groups(root, w):
                    text = "".join(node.text or "" for node in nodes)
                    if text.strip():
                        groups.append(nodes)
                        texts.append(text)
            if not texts:
                raise DocumentError("DOCX에서 추출 가능한 본문을 찾지 못했습니다.")
            translations, summary = process_sections(texts, model, report)
            for nodes, source_text, translated in zip(groups, texts, translations, strict=True):
                if translated.strip() == source_text.strip():
                    continue
                before = source_text[:len(source_text) - len(source_text.lstrip())]
                after = source_text[len(source_text.rstrip()):]
                nodes[0].set(_SPACE, "preserve")
                nodes[0].text = before + " ".join(translated.splitlines()) + after
                for node in nodes[1:]:
                    node.text = ""
            lines = [line.strip() for line in summary.splitlines() if line.strip()]
            body.insert(0, _summary_paragraph(w, "한국어 요약", heading=True))
            for index, line in enumerate(lines, 1):
                body.insert(index, _summary_paragraph(w, line, new_page=index == len(lines)))
            with ZipFile(target, "w") as result:
                for member in original.infolist():
                    root = parts.get(member.filename)
                    data = original.read(member)
                    if root is not None:
                        data = etree.tostring(root, encoding="UTF-8", xml_declaration=True)
                    result.writestr(member, data)
    except (BadZipFile, KeyError, etree.XMLSyntaxError) as error:
        raise DocumentError("DOCX 본문을 열 수 없습니다. Word에서 암호 없이 .docx로 다시 저장해 주세요.") from error
