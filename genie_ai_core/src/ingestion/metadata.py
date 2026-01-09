import instructor
from pydantic import BaseModel, Field
from openai import AsyncOpenAI
from src.core.config import get_settings
from src.utils.logger import logger

settings = get_settings()

class DocumentMetadata(BaseModel):
    title: str = Field(..., description="A concise title for the document")
    topics: list[str] = Field(..., description="List of 3-5 main topics/themes")
    document_type: str = Field(..., description="e.g., 'Brand Guide', 'Case Study', 'Technical Spec'")
    summary: str = Field(..., description="One sentence summary of the content")

class MetadataExtractor:
    def __init__(self):
        client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        self.client = instructor.patch(client, mode=instructor.Mode.TOOLS)

    async def extract(self, text: str, filename: str) -> dict:
        """
        Reads the first 2000 characters of a doc to generate tagging metadata.
        """
        try:
            # Only analyze the start of the doc to save tokens
            preview_text = text[:2000]
            
            meta = await self.client.chat.completions.create(
                model="gpt-3.5-turbo", # Fast, cheap model is sufficient here
                response_model=DocumentMetadata,
                messages=[
                    {"role": "system", "content": "You are a Data Librarian. Tag this document."},
                    {"role": "user", "content": f"Filename: {filename}\n\nContent Preview:\n{preview_text}"}
                ]
            )
            return meta.model_dump()
        except Exception as e:
            logger.warning(f"Metadata extraction failed: {e}")
            return {"title": filename, "topics": ["General"], "document_type": "Unknown", "summary": ""}