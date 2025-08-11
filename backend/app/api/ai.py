"""
AI-powered drug Q&A API endpoints
"""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from app.db.database import get_db
from app.models.user import User
from app.api.auth import get_current_user
from app.services.rag_service import RAGService
from app.core.security import check_ai_safety

router = APIRouter()


class DrugQuestion(BaseModel):
    question: str
    language: str = "vi"  # vi or en
    drug_name: Optional[str] = None


class DrugAnswer(BaseModel):
    answer: str
    sources: List[dict]
    safety_flags: List[str]
    disclaimer: str
    confidence_score: float


@router.post("/answer", response_model=DrugAnswer)
async def get_drug_answer(
    question_data: DrugQuestion,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get AI-powered answer to drug-related questions"""
    
    question = question_data.question.strip()
    
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    
    if len(question) > 1000:
        raise HTTPException(status_code=400, detail="Question too long (max 1000 characters)")
    
    # Check for AI safety violations
    safety_flags = check_ai_safety(question)
    
    # Initialize RAG service
    rag_service = RAGService(db)
    
    try:
        # Get relevant knowledge from database
        relevant_docs = await rag_service.search_drug_knowledge(
            query=question,
            language=question_data.language,
            drug_name=question_data.drug_name,
            limit=5
        )
        
        if not relevant_docs:
            # No reliable sources found
            disclaimer = (
                "Không có thông tin đáng tin cậy về câu hỏi này. "
                "Vui lòng tham khảo ý kiến bác sĩ hoặc dược sĩ."
                if question_data.language == "vi" else
                "No reliable information available for this question. "
                "Please consult a healthcare professional."
            )
            
            return DrugAnswer(
                answer=disclaimer,
                sources=[],
                safety_flags=safety_flags,
                disclaimer=disclaimer,
                confidence_score=0.0
            )
        
        # Generate answer using Gemini with RAG context
        answer_result = await rag_service.generate_answer(
            question=question,
            context_docs=relevant_docs,
            language=question_data.language,
            safety_flags=safety_flags
        )
        
        # Format sources
        sources = []
        for doc in relevant_docs:
            sources.append({
                "title": doc.title,
                "content_type": doc.content_type,
                "source_type": doc.source_type,
                "confidence": doc.confidence_score,
                "reference": doc.source_reference
            })
        
        # Generate disclaimer
        disclaimer_text = {
            "vi": (
                "Thông tin này chỉ mang tính chất tham khảo và không thay thế "
                "lời khuyên y tế chuyên nghiệp. Luôn tham khảo ý kiến bác sĩ "
                "hoặc dược sĩ trước khi đưa ra quyết định về sức khỏe."
            ),
            "en": (
                "This information is for reference only and does not replace "
                "professional medical advice. Always consult with a doctor "
                "or pharmacist before making health decisions."
            )
        }
        
        disclaimer = disclaimer_text.get(question_data.language, disclaimer_text["en"])
        
        return DrugAnswer(
            answer=answer_result["answer"],
            sources=sources,
            safety_flags=safety_flags,
            disclaimer=disclaimer,
            confidence_score=answer_result["confidence"]
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate answer: {str(e)}"
        )


@router.get("/safety-check")
async def check_question_safety(
    question: str,
    current_user: User = Depends(get_current_user)
):
    """Check if a question violates AI safety guidelines"""
    
    safety_flags = check_ai_safety(question)
    
    return {
        "safe": len(safety_flags) == 0,
        "flags": safety_flags,
        "message": "Question is safe to ask" if not safety_flags else "Question contains restricted content"
    }


@router.get("/suggested-questions")
async def get_suggested_questions(
    drug_name: Optional[str] = None,
    category: str = "general",
    language: str = "vi",
    current_user: User = Depends(get_current_user)
):
    """Get suggested questions for drug Q&A"""
    
    suggestions = {
        "vi": {
            "general": [
                "Tác dụng phụ phổ biến của thuốc này là gì?",
                "Nên uống thuốc này vào lúc nào trong ngày?",
                "Có thể uống thuốc này cùng với thức ăn không?",
                "Thuốc này có tương tác với thuốc khác không?",
                "Triệu chứng nào cần ngừng thuốc và đi khám?"
            ],
            "antibiotic": [
                "Tại sao cần uống đủ liệu trình kháng sinh?",
                "Có thể uống sữa chua khi dùng kháng sinh không?",
                "Kháng sinh này thuộc nhóm nào?",
                "Dấu hiệu nào cho thấy kháng sinh không hiệu quả?",
                "Làm thế nào để phòng ngừa tái nhiễm sau khi uống kháng sinh?"
            ]
        },
        "en": {
            "general": [
                "What are the common side effects of this medication?",
                "When is the best time to take this medication?",
                "Can this medication be taken with food?",
                "Does this medication interact with other drugs?",
                "What symptoms require stopping the medication?"
            ],
            "antibiotic": [
                "Why is it important to complete the full antibiotic course?",
                "Can I take probiotics while on antibiotics?",
                "What class of antibiotic is this?",
                "What signs indicate the antibiotic isn't working?",
                "How to prevent reinfection after completing antibiotics?"
            ]
        }
    }
    
    lang_suggestions = suggestions.get(language, suggestions["en"])
    category_suggestions = lang_suggestions.get(category, lang_suggestions["general"])
    
    if drug_name:
        # Personalize suggestions with drug name
        personalized = []
        for suggestion in category_suggestions:
            if "thuốc này" in suggestion:
                personalized.append(suggestion.replace("thuốc này", drug_name))
            elif "this medication" in suggestion:
                personalized.append(suggestion.replace("this medication", drug_name))
            else:
                personalized.append(suggestion)
        category_suggestions = personalized
    
    return {
        "suggestions": category_suggestions,
        "category": category,
        "language": language,
        "drug_name": drug_name
    }