import io
from pypdf import PdfReader
from docx import Document

class DocumentLoader:
    @staticmethod
    def load(filename: str, file_content: bytes) -> str:
        """
        Parses raw bytes into text based on extension.
        """
        if filename.endswith(".pdf"):
            return DocumentLoader._read_pdf(file_content)
        elif filename.endswith(".docx"):
            return DocumentLoader._read_docx(file_content)
        elif filename.endswith(".txt"):
            return file_content.decode("utf-8")
        else:
            raise ValueError("Unsupported file format")

    @staticmethod
    def _read_pdf(content: bytes) -> str:
        text = []
        with io.BytesIO(content) as f:
            reader = PdfReader(f)
            for page in reader.pages:
                text.append(page.extract_text())
        return "\n".join(text)

    @staticmethod
    def _read_docx(content: bytes) -> str:
        with io.BytesIO(content) as f:
            doc = Document(f)
            return "\n".join([p.text for p in doc.paragraphs])