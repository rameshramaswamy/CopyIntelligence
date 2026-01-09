from langchain_text_splitters import RecursiveCharacterTextSplitter
from src.rag.vector_store import VectorStore
from src.ingestion.loader import DocumentLoader
from src.utils.logger import logger
from src.ingestion.metadata import MetadataExtractor

class IngestionPipeline:
    def __init__(self):
        self.vector_store = VectorStore()
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=512, # Smaller chunks = more precise retrieval
            chunk_overlap=100,
            separators=["\n\n", "\n", ". ", "? ", "! ", " ", ""] # Strict sentence boundaries
        )
        self.meta_extractor = MetadataExtractor()

    async def process_file(self, tenant_id: str, filename: str, file_content: bytes):
        """
        Processes a single file upload from the API.
        """
        logger.info(f"Ingesting file {filename} for tenant {tenant_id}")
        
        # 1. Parse Text
        raw_text = DocumentLoader.load(filename, file_content)

        # 1. Intelligent Tagging (The "Librarian" Step)
        metadata = await self.meta_extractor.extract(raw_text, filename)
        logger.info(f"Generated Metadata: {metadata}")

        # 2. Chunk
        chunks = self.splitter.split_text(raw_text)
        
        documents = []
        for chunk in chunks:
            documents.append({
                "content": chunk, 
                "metadata": {
                    "source": filename,
                    **metadata # <--- Spread metadata into payload
                }
            })
        
        # 3. Secure Upsert
        await self.vector_store.upsert_documents(tenant_id, documents)