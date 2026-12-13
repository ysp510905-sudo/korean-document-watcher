"""지정한 파일에서 번역할 본문을 읽는다."""

import codecs
from pathlib import Path
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from pypdf import PasswordType, PdfReader
from pypdf.constants import UserAccessPermissions
from pypdf.errors import DependencyError


SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf", ".docx"}


class DocumentError(ValueError):
    """원본 수정이나 다른 형식으로의 저장이 필요한 경우."""


def _read_plain(path: Path) -> str:
    data = path.read_bytes()
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        encodings = ("utf-16",)
    elif data.startswith(codecs.BOM_UTF8):
        encodings = ("utf-8-sig",)
    else:
        encodings = ("utf-8", "cp949")
    for encoding in encodings:
        try:
            text = data.decode(encoding)
        except UnicodeDecodeError:
            continue
        if "\x00" not in text:
            return text.replace("\r\n", "\n").replace("\r", "\n")
    raise DocumentError("문자 인코딩을 읽을 수 없습니다. UTF-8로 다시 저장해 주세요.")


_WORD_CONTAINERS = {
    "body", "p", "r", "tbl", "tr", "tc", "hyperlink", "sdt", "sdtContent",
    "ins", "moveTo", "customXml", "smartTag", "fldSimple", "dir", "bdo",
}


def _word_text(node: ElementTree.Element, namespace: str) -> str:
    if not node.tag.startswith(namespace):
        return ""
    tag = node.tag[len(namespace):]
    if tag == "t":
        return node.text or ""
    if tag == "tab":
        return "\t"
    if tag in {"br", "cr"}:
        return "\n"
    if tag == "noBreakHyphen":
        return "\N{NON-BREAKING HYPHEN}"
    if tag not in _WORD_CONTAINERS:
        return ""
    content = "".join(_word_text(child, namespace) for child in node)
    if tag == "p":
        return content + "\n\n"
    if tag == "tc":
        return content.strip() + "\t"
    if tag == "tr":
        return content.rstrip("\t") + "\n"
    if tag == "tbl":
        return content + "\n"
    return content


def _read_docx(path: Path) -> str:
    try:
        with ZipFile(path) as archive, archive.open("word/document.xml") as body_file:
            root = ElementTree.parse(body_file).getroot()
    except (BadZipFile, KeyError, ElementTree.ParseError, RuntimeError) as exc:
        raise DocumentError("DOCX 본문을 열 수 없습니다. Word에서 암호 없이 .docx로 다시 저장해 주세요.") from exc
    namespace = root.tag.partition("}")[0] + "}"
    body = root.find(namespace + "body")
    if body is None:
        raise DocumentError("DOCX에서 문서 본문을 찾지 못했습니다.")
    return _word_text(body, namespace)


def open_pdf_for_extraction(stream):
    try:
        reader = PdfReader(stream)
        if reader.is_encrypted:
            if reader.decrypt("") == PasswordType.NOT_DECRYPTED:
                raise DocumentError("PDF를 열려면 비밀번호가 필요합니다. 잠금이 해제된 사본을 넣어 주세요.")
            if reader.are_permissions_valid is False:
                raise DocumentError("PDF의 추출 권한 정보를 확인할 수 없습니다. 원본 제공자에게 사본을 요청하세요.")
            permissions = reader.user_access_permissions
            if permissions is None or not (permissions & UserAccessPermissions.EXTRACT):
                raise DocumentError("PDF에서 텍스트 복사·추출이 제한되어 있습니다. 원본 제공자에게 추출이 허용된 사본을 요청하세요.")
        return reader
    except DependencyError as exc:
        raise DocumentError("이 PDF의 암호화 형식을 읽는 데 필요한 패키지가 없습니다. setup.cmd를 다시 실행해 주세요.") from exc


def _read_pdf(path: Path) -> str:
    pages = []
    with path.open("rb") as stream:
        try:
            reader = open_pdf_for_extraction(stream)
            for number, page in enumerate(reader.pages, start=1):
                text = (page.extract_text() or "").strip()
                if text:
                    pages.append(text)
                    continue
                # Inspect the drawing operators without decoding raster images.
                contents = page.get_contents()
                if contents is not None and any(
                    operator in {b"Do", b"INLINE IMAGE"} for _, operator in contents.operations
                ):
                    raise DocumentError(
                        f"PDF {number}쪽에는 그림이 있고 추출 가능한 글자가 없습니다. "
                        "문자 인식(OCR)을 적용한 PDF로 다시 저장해 주세요."
                    )
        except (OSError, DocumentError):
            raise
        except Exception as exc:
            raise DocumentError("PDF를 읽지 못했습니다. 파일이 열리는지 확인하고 암호 없이 다시 저장해 주세요.") from exc
    if not pages:
        raise DocumentError("PDF에서 추출 가능한 글자를 찾지 못했습니다. 스캔본은 문자 인식(OCR)이 필요합니다.")
    return "\n\n".join(pages)


def extract_text(path: Path) -> str:
    """본문을 문서 순서대로 읽고 텍스트가 없는 파일에는 DocumentError를 발생시킨다."""
    suffix = path.suffix.lower()
    if suffix in {".txt", ".md"}:
        text = _read_plain(path)
    elif suffix == ".pdf":
        text = _read_pdf(path)
    elif suffix == ".docx":
        text = _read_docx(path)
    else:
        raise DocumentError(f"지원하지 않는 파일 형식입니다 ({suffix}).")
    text = text.strip()
    if not text:
        raise DocumentError("문서 본문에서 텍스트를 찾지 못했습니다.")
    return text
