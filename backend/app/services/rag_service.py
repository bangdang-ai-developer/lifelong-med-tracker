"""
RAG (Retrieval Augmented Generation) service for drug Q&A
"""
import json
from typing import List, Dict, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pgvector.sqlalchemy import Vector
import numpy as np

from app.models.drug import DrugKnowledge
from app.services.gemini_service import GeminiService


class RAGService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.gemini_service = GeminiService()
    
    async def search_drug_knowledge(
        self,
        query: str,
        language: str = "vi",
        drug_name: Optional[str] = None,
        limit: int = 5,
        min_similarity: float = 0.7
    ) -> List[DrugKnowledge]:
        """Search for relevant drug knowledge using vector similarity"""
        
        try:
            # Generate embedding for the query
            query_embedding = await self._generate_embedding(query)
            
            if not query_embedding:
                # Fallback to text search if embedding fails
                return await self._fallback_text_search(query, language, drug_name, limit)
            
            # Vector similarity search
            query_filter = select(DrugKnowledge).filter(
                DrugKnowledge.language == language,
                DrugKnowledge.is_verified == True
            )
            
            if drug_name:
                # Add drug-specific filtering if drug name is provided
                query_filter = query_filter.filter(
                    DrugKnowledge.title.ilike(f"%{drug_name}%")
                )
            
            # Calculate cosine similarity and filter by threshold
            query_filter = query_filter.order_by(
                DrugKnowledge.embedding.cosine_distance(query_embedding)
            ).limit(limit * 2)  # Get more results to filter by similarity threshold
            
            result = await self.db.execute(query_filter)
            candidates = result.scalars().all()
            
            # Filter by similarity threshold
            relevant_docs = []
            for doc in candidates:
                if doc.embedding:
                    similarity = self._calculate_cosine_similarity(
                        query_embedding, 
                        np.array(doc.embedding)
                    )
                    
                    if similarity >= min_similarity:
                        # Add similarity score to the document object
                        doc.similarity_score = similarity
                        relevant_docs.append(doc)
            
            # Sort by similarity and return top results
            relevant_docs.sort(key=lambda x: x.similarity_score, reverse=True)
            return relevant_docs[:limit]
            
        except Exception as e:
            print(f"Vector search error: {e}")
            # Fallback to text search
            return await self._fallback_text_search(query, language, drug_name, limit)
    
    async def _fallback_text_search(
        self,
        query: str,
        language: str,
        drug_name: Optional[str],
        limit: int
    ) -> List[DrugKnowledge]:
        """Fallback text-based search when vector search fails"""
        
        search_terms = query.lower().split()
        
        # Build text search query
        search_filter = select(DrugKnowledge).filter(
            DrugKnowledge.language == language,
            DrugKnowledge.is_verified == True
        )
        
        # Add text matching conditions
        text_conditions = []
        for term in search_terms:
            text_conditions.append(
                func.lower(DrugKnowledge.title).like(f"%{term}%")
            )
            text_conditions.append(
                func.lower(DrugKnowledge.content).like(f"%{term}%")
            )
        
        if text_conditions:
            from sqlalchemy import or_
            search_filter = search_filter.filter(or_(*text_conditions))
        
        if drug_name:
            search_filter = search_filter.filter(
                DrugKnowledge.title.ilike(f"%{drug_name}%")
            )
        
        search_filter = search_filter.limit(limit)
        
        result = await self.db.execute(search_filter)
        return result.scalars().all()
    
    async def generate_answer(
        self,
        question: str,
        context_docs: List[DrugKnowledge],
        language: str = "vi",
        safety_flags: List[str] = None
    ) -> Dict:
        """Generate AI answer using RAG context"""
        
        if not context_docs:
            no_info_message = {
                "vi": "Không có thông tin đáng tin cậy về câu hỏi này trong cơ sở dữ liệu.",
                "en": "No reliable information available for this question in the database."
            }
            
            return {
                "answer": no_info_message.get(language, no_info_message["en"]),
                "confidence": 0.0
            }
        
        # Prepare context from documents
        context_data = []
        for doc in context_docs:
            context_data.append({
                "title": doc.title,
                "content": doc.content,
                "content_type": doc.content_type,
                "source_type": doc.source_type,
                "confidence": getattr(doc, 'similarity_score', doc.confidence_score)
            })
        
        # Generate answer using Gemini
        answer_result = await self.gemini_service.generate_drug_answer(
            question=question,
            context_documents=context_data,
            language=language,
            safety_flags=safety_flags
        )
        
        return answer_result
    
    async def _generate_embedding(self, text: str) -> Optional[np.ndarray]:
        """Generate embedding for text (placeholder - would use actual embedding service)"""
        
        # TODO: Implement actual embedding generation
        # This could use OpenAI embeddings, Sentence Transformers, or other services
        
        # For now, return None to trigger fallback text search
        return None
    
    def _calculate_cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Calculate cosine similarity between two vectors"""
        
        try:
            # Normalize vectors
            vec1_norm = vec1 / np.linalg.norm(vec1)
            vec2_norm = vec2 / np.linalg.norm(vec2)
            
            # Calculate cosine similarity
            similarity = np.dot(vec1_norm, vec2_norm)
            
            return float(similarity)
        except:
            return 0.0
    
    async def add_knowledge_entry(
        self,
        title: str,
        content: str,
        content_type: str,
        language: str = "vi",
        source_type: str = "manual",
        source_reference: str = "",
        drug_id: Optional[int] = None
    ) -> DrugKnowledge:
        """Add new knowledge entry to the database"""
        
        # Generate embedding for the content
        embedding = await self._generate_embedding(f"{title} {content}")
        
        knowledge_entry = DrugKnowledge(
            drug_id=drug_id,
            title=title,
            content=content,
            content_type=content_type,
            language=language,
            source_type=source_type,
            source_reference=source_reference,
            embedding=embedding.tolist() if embedding is not None else None,
            is_verified=False  # Manual review required
        )
        
        self.db.add(knowledge_entry)
        await self.db.commit()
        await self.db.refresh(knowledge_entry)
        
        return knowledge_entry
    
    async def update_embeddings(self, batch_size: int = 100) -> int:
        """Update embeddings for knowledge entries that don't have them"""
        
        # Find entries without embeddings
        result = await self.db.execute(
            select(DrugKnowledge)
            .filter(DrugKnowledge.embedding.is_(None))
            .limit(batch_size)
        )
        
        entries_without_embeddings = result.scalars().all()
        updated_count = 0
        
        for entry in entries_without_embeddings:
            try:
                # Generate embedding
                text = f"{entry.title} {entry.content}"
                embedding = await self._generate_embedding(text)
                
                if embedding is not None:
                    entry.embedding = embedding.tolist()
                    updated_count += 1
                    
            except Exception as e:
                print(f"Failed to generate embedding for entry {entry.id}: {e}")
                continue
        
        if updated_count > 0:
            await self.db.commit()
        
        return updated_count