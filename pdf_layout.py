"""Replace selectable PDF text in place and prepend a Korean summary."""

from collections import Counter
from dataclasses import dataclass

import pymupdf as pdf
from pypdf.errors import PdfReadError

from documents import DocumentError, open_pdf_for_extraction
from translation import process_sections


_FONT = "korea"


@dataclass
class Region:
    box: pdf.Rect
    lines: list[pdf.Rect]
    text: str
    size: float
    color: tuple
    horizontal: bool


def _regions(page):
    for block in page.get_text("dict", flags=pdf.TEXTFLAGS_DICT & ~pdf.TEXT_PRESERVE_IMAGES, sort=True)["blocks"]:
        for lines in _line_groups(block.get("lines", [])):
            region = _region(lines)
            if region is not None:
                yield region


def _line_groups(lines):
    # MuPDF can return multiple cells on the same row as one block.
    group = []
    previous = None
    for line in lines:
        rect = pdf.Rect(line["bbox"])
        if previous is not None:
            delta = abs((rect.y0 + rect.y1 - previous.y0 - previous.y1) / 2)
            if delta < min(rect.height, previous.height) * 0.4 or previous.x1 < rect.x0 or rect.x1 < previous.x0:
                yield group
                group = []
        group.append(line)
        previous = rect
    if group:
        yield group


def _region(lines):
    boxes, texts, sizes, colors = [], [], Counter(), Counter()
    bounds = pdf.Rect()
    horizontal = True
    for line in lines:
        spans = line["spans"]
        text = "".join(span["text"] for span in spans).strip()
        if not text:
            continue
        rect = pdf.Rect(line["bbox"])
        bounds |= rect
        boxes.append(rect)
        texts.append(text)
        horizontal = horizontal and line["dir"][0] > 0.99
        for span in spans:
            sizes[round(span["size"], 1)] += len(span["text"])
            colors[span["color"]] += len(span["text"])
    if boxes:
        return Region(bounds, boxes, "\n".join(texts),
                      sizes.most_common(1)[0][0], pdf.sRGB_to_pdf(colors.most_common(1)[0][0]), horizontal)
    return None


def _placement(page, region, text):
    if not region.horizontal:
        return None
    rect = pdf.Rect(region.box.x0, region.box.y0, region.box.x1 + 0.75, region.box.y1 + 0.75)
    # Keep text out of neighboring cells and columns by using the source box.
    for ratio in (1, 0.92, 0.84, 0.75, 0.66):
        size = max(6.5, region.size * ratio)
        shape = page.new_shape()
        space = shape.insert_textbox(
            rect, text, fontname=_FONT, fontsize=size, color=region.color, lineheight=1.05
        )
        if space >= 0:
            return rect, size
        if size == 6.5:
            break
    return None


def _wrapped_lines(text, width, size):
    line = ""
    occupied = 0.0
    for char in text:
        if char in "\r\n":
            if char == "\n":
                yield line.rstrip()
                line, occupied = "", 0.0
            continue
        if not line and char.isspace():
            continue
        char_width = pdf.get_text_length(char, fontname=_FONT, fontsize=size)
        if occupied + char_width > width and line:
            yield line.rstrip()
            line, occupied = "", 0.0
        line += char
        occupied += char_width
    if line:
        yield line.rstrip()


def _add_pages(document, index, title, text):
    page = None
    y = 0
    for line in _wrapped_lines(text, 485, 11):
        if page is None or y > 775:
            page = document.new_page(pno=index, width=595, height=842)
            if index >= 0:
                index += 1
            page.insert_text((55, 66), title, fontsize=19, fontname=_FONT)
            y = 105
        if line:
            page.insert_text((55, y), line, fontsize=11, fontname=_FONT)
        y += 17


def translate_pdf(source, target, model, report):
    try:
        with source.open("rb") as stream:
            open_pdf_for_extraction(stream)
        with pdf.open(source) as document:
            if document.needs_pass and not document.authenticate(""):
                raise DocumentError("PDF를 열려면 비밀번호가 필요합니다. 잠금이 해제된 사본을 넣어 주세요.")
            pages = []
            sections = []
            for page in document:
                regions = list(_regions(page))
                images = page.get_image_info()
                if not regions and images:
                    raise DocumentError(f"PDF {page.number + 1}쪽의 텍스트를 읽을 수 없습니다. OCR을 적용한 PDF를 넣어 주세요.")
                # An OCR text layer does not erase the original letters painted
                # into a scan. Translate these regions on supplemental pages.
                page_area = page.rect.get_area()
                is_scan = any(pdf.Rect(item["bbox"]).get_area() >= page_area * 0.72 for item in images)
                pages.append((regions, is_scan))
                sections.extend(region.text for region in regions)
            if not sections:
                raise DocumentError("PDF에서 추출 가능한 글자를 찾지 못했습니다. 스캔본은 먼저 OCR을 적용해 주세요.")
            translations, summary = process_sections(sections, model, report)
            translated = iter(translations)
            overflow = []
            for page_number, (regions, is_scan) in enumerate(pages):
                page = document[page_number]
                use_supplement = is_scan or any(page.annots(types=[pdf.PDF_ANNOT_REDACT]))
                placements = []
                for region in regions:
                    korean = next(translated)
                    if region.text.strip() == korean.strip():
                        continue
                    placement = None if use_supplement else _placement(page, region, korean)
                    if placement is None:
                        x, y = round(region.box.x0), round(region.box.y0)
                        overflow.append(f"원본 {page_number + 1}쪽  ({x}, {y} pt)\n{korean}")
                        continue
                    rect, size = placement
                    placements.append((rect, size, korean, region.color))
                    for rect in region.lines:
                        # Mark the center of the original line to limit overlap
                        # with adjacent lines. Keep images and table rules intact.
                        height = rect.height
                        center = pdf.Rect(rect.x0, rect.y0 + height * 0.25, rect.x1, rect.y1 - height * 0.25)
                        page.add_redact_annot(center, fill=False, cross_out=False)
                if placements:
                    page.apply_redactions(images=0, graphics=0, text=0)
                    for rect, size, korean, color in placements:
                        space = page.insert_textbox(
                            rect, korean, fontname=_FONT, fontsize=size, color=color, lineheight=1.05
                        )
                        if space < 0:
                            raise DocumentError(f"PDF {page_number + 1}쪽에 번역문을 배치하지 못했습니다.")
            if overflow:
                summary += f"\n\n원래 위치에 배치하기 어려운 번역 {len(overflow)}개는 문서 끝의 보충 페이지에 있습니다."
                _add_pages(document, -1, "배치가 어려운 부분의 번역", "\n\n".join(overflow))
                report(f"PDF의 번역 구역 {len(overflow)}개를 문서 끝에 추가했습니다.")
            _add_pages(document, 0, "한국어 요약", summary)
            document.save(target, garbage=3, deflate=True)
    except (PdfReadError, pdf.FileDataError) as error:
        raise DocumentError("PDF를 읽지 못했습니다. 정상적으로 열리는 사본을 넣어 주세요.") from error
