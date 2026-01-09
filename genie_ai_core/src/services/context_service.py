import asyncio
from flashrank import Ranker, RerankRequest
from src.rag.vector_store import VectorStore
from src.strategy.intent_classifier import StrategyRouter
from src.utils.logger import logger
import asyncio

class ContextService:
    def __init__(self):
        self.store = VectorStore()
        self.router = StrategyRouter()
        # Initialize Reranker (Nano model is ~40MB, super fast)
        self.reranker = Ranker(model_name="ms-marco-TinyBERT-L-2-v2", cache_dir="/app/model_cache")

    async def _expand_query(self, query: str) -> list[str]:
        """Generates 3 search variations to improve recall."""
        # Simple prompt, no need for structured output, just split by newline
        prompt = f"Generate 3 diverse search queries to find information relevant to this user request: '{query}'. Output only the queries, one per line."
        
        response = await self.router.client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}]
        )
        content = response.choices[0].message.content
        variations = [line.strip() for line in content.split('\n') if line.strip()]
        return [query] + variations[:3] 

    async def assemble_context(self, tenant_id: str, user_prompt: str):
        # 1. Parallel: Strategy + Initial Retrieval (Fetch top 10)

        queries = await self._expand_query(user_prompt)
        logger.info(f"Expanded Query into: {queries}")
        
        # 2. Parallel Search (Search for ALL variations at once)
        search_tasks = [self.store.search(tenant_id, q, limit=5) for q in queries]
        strategy_task = self.router.determine_strategy(user_prompt)
        
        results = await asyncio.gather(strategy_task, *search_tasks)

        strategy_result = results[0]
        all_docs_lists = results[1:]

        # 3. Flatten and Deduplicate Results
        unique_docs = {}
        for doc_list in all_docs_lists:
            for doc in doc_list:
                # Use doc['id'] or hash of content to dedup
                unique_docs[doc['id']] = doc

        raw_docs = list(unique_docs.values())
        
        rerank_request = RerankRequest(
            query=user_prompt,
            passages=[{"id": d["id"], "text": d["content"]} for d in raw_docs]
        )
        
        # Sorts by relevance score
        ranked_results = self.reranker.rank(rerank_request)
        
        # QUALITY GATE: If the top result has low confidence, ignore it.
        # FlashRank returns a score (usually 0 to 1)
        valid_docs = []
        for res in ranked_results:
            if res["score"] > 0.6: # Threshold for "Relevance"
                valid_docs.append(res["text"])
        
        if not valid_docs:
            logger.warning("RAG retrieved documents but they were irrelevant (Low Rerank Score). Ignoring.")
            context_str = "No specific brand guidelines found. Rely on general best practices."
        else:
            context_str = "\n\n".join(valid_docs[:3])
            
        return { "strategy": strategy_result, "brand_context": context_str }
    
    async def get_gold_standard(self, tenant_id: str, query: str) -> str:
        """
        Retrieves the single best performing post that matches the user's intent.
        Used to calibrate the Judge.
        """
        # Search specifically for high-performing metadata (requires Phase 2 metadata update)
        # For now, we perform a standard search but filter for "winning_copy" tag
        results = await self.store.search(tenant_id, query + " high performing", limit=1)
        return results[0]["content"] if results else "No reference available."