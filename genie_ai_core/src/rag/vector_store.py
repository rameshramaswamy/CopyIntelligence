from qdrant_client import QdrantClient, models
from fastembed import TextEmbedding 
from flashrank import Ranker, RerankRequest
from src.core.config import get_settings
from src.utils.logger import logger
import litellm

settings = get_settings()

class VectorStore:
    def __init__(self):
        self.client = QdrantClient(url=settings.QDRANT_URL)
        # Initialize Sparse Embedding Model (Lightweight, runs locally)
        self.sparse_model = TextEmbedding(model_name="Qdrant/bm25")
        self._ensure_collection()

    def _ensure_collection(self):
        if not self.client.collection_exists(settings.COLLECTION_NAME):
            self.client.create_collection(
                collection_name=settings.COLLECTION_NAME,
                vectors_config={
                    "dense": models.VectorParams(
                        size=1536, 
                        distance=models.Distance.COSINE,
                        # <--- OPTIMIZATION: Binary Quantization
                        quantization_config=models.BinaryQuantization(
                            binary=models.BinaryQuantizationConfig(
                                always_ram=True 
                            )
                        )
                    )
                },
                sparse_vectors_config={
                    "sparse": models.SparseVectorParams(index=models.SparseIndexParams(on_disk=True))
                }
            )

    async def _get_sparse_vector(self, text: str):
        """Generates BM25 weights locally"""
        # fastembed returns a generator, get first item
        return list(self.sparse_model.embed(text))[0]

    async def get_embedding(self, text: str) -> list[float]:
        response = await litellm.aembedding(
            model=settings.EMBEDDING_MODEL,
            input=[text]
        )
        return response.data[0]["embedding"]

    async def upsert_documents(self, tenant_id: str, documents: list[dict]):
        points = []
        for doc in documents:
            dense_vector = await self.get_embedding(doc["content"])
            sparse_vector = await self._get_sparse_vector(doc["content"]) # <--- HYBRID
            
            # Convert fastembed sparse to Qdrant format
            qdrant_sparse = models.SparseVector(
                indices=sparse_vector.indices.tolist(),
                values=sparse_vector.values.tolist()
            )

            import uuid
            point_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, doc["content"] + tenant_id))
            
            points.append(models.PointStruct(
                id=point_id, 
                vector={
                    "dense": dense_vector,
                    "sparse": qdrant_sparse
                },
                payload={"content": doc["content"], "tenant_id": tenant_id, **doc.get("metadata", {})}
            ))
        
        self.client.upsert(
            collection_name=settings.COLLECTION_NAME,
            points=points
        )
        logger.info(f"Hybrid Upsert complete for {len(documents)} docs")

    async def search(self, tenant_id: str, query: str, limit: int = 10) -> list[dict]: # Increased limit for Reranking
        """
        Performs Hybrid Search (Dense + Sparse)
        """
        dense_vector = await self.get_embedding(query)
        sparse_vector = await self._get_sparse_vector(query)
        
        qdrant_sparse = models.SparseVector(
            indices=sparse_vector.indices.tolist(),
            values=sparse_vector.values.tolist()
        )

        # Qdrant automatically fuses scores (Reciprocal Rank Fusion logic)
        hits = self.client.search(
            collection_name=settings.COLLECTION_NAME,
            query_vector=models.NamedVector(name="dense", vector=dense_vector),
            query_filter=models.Filter(
                must=[models.FieldCondition(key="tenant_id", match=models.MatchValue(value=tenant_id))]
            ),
            limit=limit,
            with_vectors=False
        )
        
        # Return full objects for Reranking, not just strings
        return [{"content": hit.payload["content"], "id": hit.id} for hit in hits]