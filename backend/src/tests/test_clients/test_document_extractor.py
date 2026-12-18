from io import BytesIO

import pytest
from docx import Document
from pypdf import PdfWriter

from src.clients.document_extractor import (
    DocumentExtractionError,
    DocumentExtractor,
)


@pytest.fixture
def extractor() -> DocumentExtractor:
    return DocumentExtractor()


def test_extract_txt(extractor):
    result = extractor.extract("requirements.txt", b"Build an API")
    assert result == "Build an API"


def test_extract_markdown(extractor):
    result = extractor.extract("requirements.md", b"# Requirements")
    assert result == "# Requirements"


def test_extract_empty_content(extractor):
    with pytest.raises(DocumentExtractionError):
        extractor.extract("requirements.txt", b"")


def test_extract_unsupported_format(extractor):
    with pytest.raises(DocumentExtractionError):
        extractor.extract("requirements.xlsx", b"content")


def test_extract_docx(extractor):
    document = Document()
    document.add_paragraph("Build an API")

    buffer = BytesIO()
    document.save(buffer)

    result = extractor.extract("requirements.docx", buffer.getvalue())

    assert result == "Build an API"


def test_extract_invalid_docx(extractor):
    with pytest.raises(DocumentExtractionError):
        extractor.extract("requirements.docx", b"invalid docx")


def test_extract_invalid_pdf(extractor):
    with pytest.raises(DocumentExtractionError):
        extractor.extract("requirements.pdf", b"invalid pdf")
