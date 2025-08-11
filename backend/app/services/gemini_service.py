"""
Google Gemini AI service for vision and text processing
"""
import json
import google.generativeai as genai
from typing import Dict, List, Optional
import PIL.Image

from app.core.config import settings


class GeminiService:
    def __init__(self):
        genai.configure(api_key=settings.GOOGLE_API_KEY)
        self.vision_model = genai.GenerativeModel('gemini-pro-vision')
        self.text_model = genai.GenerativeModel('gemini-pro')
    
    async def extract_medication_info(self, image_path: str) -> Dict:
        """Extract medication information from invoice/prescription image"""
        
        try:
            # Load image
            image = PIL.Image.open(image_path)
            
            # Prepare extraction prompt
            prompt = """
You are an expert system for extracting medication information from Vietnamese pharmacy invoices and prescriptions.

Extract all medication items from this image and return a JSON object with this exact structure:

{
  "items": [
    {
      "raw": "original text from image",
      "drug_name": "brand/commercial name",
      "substance": "active ingredient/generic name",
      "strength_value": numeric_value_or_null,
      "strength_unit": "mg/ml/g/etc",
      "form": "tablet/capsule/syrup/etc",
      "dose_amount": numeric_dose_or_null,
      "dose_unit": "mg/ml/tablet/etc",
      "times_per_day": number_or_null,
      "days": duration_in_days_or_null,
      "quantity": total_quantity_or_null,
      "route": "oral/topical/injection/etc",
      "notes": "any_special_instructions",
      "confidence": 0.0_to_1.0
    }
  ],
  "warnings": ["any warnings or unclear items"],
  "pharmacy_info": {
    "name": "pharmacy name if visible",
    "address": "address if visible",
    "invoice_number": "invoice number if visible",
    "date": "date if visible in YYYY-MM-DD format"
  }
}

IMPORTANT RULES:
1. Only extract what is clearly visible - use null for uncertain values
2. Do not infer missing dosage information
3. Confidence should reflect how clearly the text is visible (0.0-1.0)
4. Include Vietnamese drug names as they appear
5. If text is unclear, add to warnings array
6. Do not provide medical advice
7. Focus on factual extraction only

Return ONLY valid JSON, no additional text.
            """
            
            # Generate content
            response = self.vision_model.generate_content([prompt, image])
            
            # Parse JSON response
            try:
                result = json.loads(response.text)
                
                # Validate and clean the response
                if "items" not in result:
                    result["items"] = []
                
                if "warnings" not in result:
                    result["warnings"] = []
                
                if "pharmacy_info" not in result:
                    result["pharmacy_info"] = {}
                
                # Validate each item
                validated_items = []
                for item in result["items"]:
                    validated_item = self._validate_extracted_item(item)
                    if validated_item:
                        validated_items.append(validated_item)
                
                result["items"] = validated_items
                
                return result
                
            except json.JSONDecodeError:
                # If JSON parsing fails, return error structure
                return {
                    "items": [],
                    "warnings": ["Failed to parse AI response as JSON"],
                    "pharmacy_info": {},
                    "error": "JSON parsing error"
                }
                
        except Exception as e:
            return {
                "items": [],
                "warnings": [f"Image processing error: {str(e)}"],
                "pharmacy_info": {},
                "error": str(e)
            }
    
    def _validate_extracted_item(self, item: Dict) -> Optional[Dict]:
        """Validate and normalize extracted item"""
        
        required_fields = ["raw", "drug_name"]
        
        # Check required fields
        for field in required_fields:
            if field not in item or not item[field]:
                return None
        
        # Normalize confidence score
        confidence = item.get("confidence", 0.5)
        if not isinstance(confidence, (int, float)) or confidence < 0 or confidence > 1:
            confidence = 0.5
        
        # Ensure numeric fields are properly typed
        numeric_fields = ["strength_value", "dose_amount", "times_per_day", "days", "quantity"]
        for field in numeric_fields:
            if field in item and item[field] is not None:
                try:
                    item[field] = float(item[field]) if "." in str(item[field]) else int(item[field])
                except (ValueError, TypeError):
                    item[field] = None
        
        item["confidence"] = confidence
        
        return item
    
    async def generate_drug_answer(
        self,
        question: str,
        context_documents: List[Dict],
        language: str = "vi",
        safety_flags: List[str] = None
    ) -> Dict:
        """Generate AI answer for drug-related questions"""
        
        if safety_flags is None:
            safety_flags = []
        
        # If there are safety violations, return safe response
        if safety_flags:
            safe_response = {
                "vi": "Tôi không thể trả lời câu hỏi này vì nó liên quan đến việc chẩn đoán hoặc kê đơn thuốc. Vui lòng tham khảo ý kiến bác sĩ.",
                "en": "I cannot answer this question as it relates to diagnosis or prescribing. Please consult a healthcare professional."
            }
            
            return {
                "answer": safe_response.get(language, safe_response["en"]),
                "confidence": 0.0,
                "safety_blocked": True
            }
        
        # Prepare context from retrieved documents
        context_text = ""
        for doc in context_documents:
            context_text += f"Source: {doc.get('title', 'Unknown')}\n"
            context_text += f"Type: {doc.get('content_type', 'Unknown')}\n"
            context_text += f"Content: {doc.get('content', '')}\n\n"
        
        # Prepare prompt based on language
        if language == "vi":
            system_prompt = """
Bạn là một chuyên gia dược học hỗ trợ người dùng hiểu về thuốc một cách an toàn.

NGUYÊN TẮC QUAN TRỌNG:
1. KHÔNG bao giờ đưa ra lời khuyên về liều lượng, chẩn đoán, hoặc thay đổi đơn thuốc
2. CHỈ cung cấp thông tin giáo dục dựa trên tài liệu đáng tin cậy
3. LUÔN khuyến khích tham khảo ý kiến bác sĩ/dược sĩ
4. Trả lời bằng tiếng Việt
5. Trích dẫn nguồn từ tài liệu được cung cấp

Dựa trên thông tin sau, hãy trả lời câu hỏi một cách chính xác và an toàn:
            """
        else:
            system_prompt = """
You are a pharmaceutical expert helping users understand medications safely.

IMPORTANT PRINCIPLES:
1. NEVER provide dosage advice, diagnosis, or prescription changes
2. ONLY provide educational information based on reliable sources
3. ALWAYS encourage consulting healthcare professionals
4. Respond in English
5. Cite sources from provided documents

Based on the following information, answer the question accurately and safely:
            """
        
        full_prompt = f"{system_prompt}\n\nCONTEXT:\n{context_text}\n\nQUESTION: {question}\n\nANSWER:"
        
        try:
            response = self.text_model.generate_content(full_prompt)
            
            # Calculate confidence based on context relevance
            confidence = min(0.9, len(context_documents) * 0.2) if context_documents else 0.1
            
            return {
                "answer": response.text,
                "confidence": confidence,
                "safety_blocked": False
            }
            
        except Exception as e:
            error_response = {
                "vi": f"Xin lỗi, đã xảy ra lỗi khi tạo câu trả lời: {str(e)}",
                "en": f"Sorry, an error occurred while generating the answer: {str(e)}"
            }
            
            return {
                "answer": error_response.get(language, error_response["en"]),
                "confidence": 0.0,
                "safety_blocked": False
            }