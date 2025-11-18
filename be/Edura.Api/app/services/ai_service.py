# app/services/ai_service.py

from google import genai
from google.genai.errors import APIError
import pdfplumber  # <-- THƯ VIỆN MỚI: Dùng để trích xuất text từ PDF
import os
from dotenv import load_dotenv
from docx import Document

load_dotenv()

# Lấy Key từ biến môi trường
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Tên mô hình bạn muốn sử dụng
MODEL_NAME = "gemini-2.5-flash" 

class AIService:
    """Class dịch vụ để tương tác với Gemini API."""
    def __init__(self):
        if not GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY chưa được cấu hình trong .env")
        
        # Khởi tạo client
        self.client = genai.Client(api_key=GEMINI_API_KEY)

    # ----------------------------------------------------
    # HÀM MỚI: Khắc phục lỗi AttributeError
    # ----------------------------------------------------
    def extract_text_from_pdf_stream(self, file_stream):
        """Trích xuất toàn bộ văn bản từ luồng file PDF."""
        try:
            # pdfplumber có thể đọc trực tiếp từ luồng byte
            with pdfplumber.open(file_stream) as pdf:
                # Trích xuất văn bản từ tất cả các trang
                full_text = "".join([page.extract_text() + "\n" for page in pdf.pages if page.extract_text()])
                return full_text
        except Exception as e:
            print(f"Lỗi khi trích xuất văn bản từ PDF (pdfplumber): {e}")
            return None
            
    # ----------------------------------------------------
    # HÀM ĐÃ SỬA: Trả về Tuple (summary, keywords)
    # ----------------------------------------------------
    def summarize_content(self, document_text: str):
        """Sử dụng Gemini để tóm tắt văn bản và trích xuất keywords."""
        
        # Giới hạn nội dung gửi đi (tránh lỗi token dài)
        content_to_send = document_text[:4000] 
        
        prompt = (
            "Bạn là một trợ lý tóm tắt tài liệu chuyên nghiệp. "
            "Hãy thực hiện hai việc sau với văn bản đã trích xuất: "
            "1. Viết một Tóm tắt ngắn gọn (tối đa 5 câu, bằng tiếng Việt). "
            "2. Liệt kê 10 Từ khóa quan trọng nhất, tách nhau bằng dấu phẩy. "
            "TRẢ VỀ KẾT QUẢ THEO ĐỊNH DẠNG DUY NHẤT SAU:\n"
            "Tóm tắt: [Nội dung tóm tắt]\n"
            "Từ khóa: [Từ khóa 1], [Từ khóa 2], [Từ khóa 3]..."
            f"\n\nNỘI DUNG TÀI LIỆU:\n{content_to_send}"
        )
        
        try:
            response = self.client.models.generate_content(
                model=MODEL_NAME,
                contents=prompt,
                config={
                    "system_instruction": "Bạn là một trợ lý tóm tắt tài liệu chuyên nghiệp.",
                    "temperature": 0.3,
                }
            )
            result_text = response.text.strip()
            
            # PHÂN TÍCH KẾT QUẢ: Chia chuỗi thành Summary và Keywords
            summary_part = result_text.split("Tóm tắt:")[1].split("Từ khóa:")[0].strip()
            keywords_str = result_text.split("Từ khóa:")[1].strip()
            keywords = [k.strip() for k in keywords_str.split(',') if k.strip()]
            
            # Trả về cả hai giá trị
            return summary_part, keywords 
            
        except APIError as e:
            print(f"Lỗi Gemini API: {e}")
            return None, None
        except Exception as e:
            print(f"Lỗi phân tích kết quả AI: {e}")
            return None, None
            
       # ============================================================
# HÀM: Đọc file Word định dạng + / - (dòng in đậm là đúng)
# ============================================================
from docx import Document

def parse_quiz_docx(file_path: str):
    """
    Đọc file .docx theo quy tắc:
      + Dòng bắt đầu bằng '+' : câu hỏi
      - Dòng bắt đầu bằng '-' : đáp án
      Đáp án đúng được in đậm (bold) trong Word.

    Trả về: (title, questions[])
    """
    doc = Document(file_path)
    questions = []
    qid = 1
    current_question = None
    current_choices = []
    correct_letter = None

    for para in doc.paragraphs:
        text = (para.text or "").strip()
        if not text:
            continue

        # Câu hỏi
        if text.startswith("+"):
            # lưu câu trước (nếu có)
            if current_question and current_choices:
                questions.append({
                    "id": f"q{qid}",
                    "text": current_question,
                    "choices": current_choices,
                    "answer": correct_letter or "A"
                })
                qid += 1

            current_question = text[1:].strip()
            current_choices = []
            correct_letter = None
            continue

        # Đáp án
        if text.startswith("-") and current_question:
            # kiểm tra in đậm ở bất kỳ run nào
            is_bold = any(bool(getattr(run, "bold", False)) for run in para.runs)
            choice_text = text[1:].strip()
            choice_letter = chr(65 + len(current_choices))  # A, B, C, D,...

            current_choices.append({
                "id": choice_letter,
                "text": choice_text
            })
            if is_bold:
                correct_letter = choice_letter

    # thêm câu cuối cùng (nếu còn dở)
    if current_question and current_choices:
        questions.append({
            "id": f"q{qid}",
            "text": current_question,
            "choices": current_choices,
            "answer": correct_letter or "A"
        })

    title = "Bộ câu hỏi từ file Word"
    return (title, questions)


# Khởi tạo một thể hiện (instance) để các controller sử dụng
try:
    ai_service = AIService()
except ValueError as e:
    # Xử lý nếu Key chưa được cấu hình
    print(e)
    ai_service = None