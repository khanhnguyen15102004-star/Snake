from google import genai
from google.genai import types

from backend.config.rag_config import RagConfig

from typing import List, Dict


class GeminiLLM:
    """Gemini 2.5 Flash LLM for generating responses"""

    def __init__(self):
        """Initialize Gemini LLM client"""

        RagConfig.validate()

        self.client = genai.Client(
            api_key=RagConfig.GOOGLE_API_KEY
        )

        self.model = RagConfig.LLM_MODEL

    def generate_response(
        self,
        query: str,
        context: List[str],
        custom_prompt_template: str = None
    ) -> str:

        """
        Generate response using query and retrieved context
        """

        # Prepare context
        context_text = "\n\n".join(
            [
                f"Context {i + 1}: {text}"
                for i, text in enumerate(context)
            ]
        )

        # Use custom prompt if provided
        if custom_prompt_template:

            prompt = custom_prompt_template.format(
                context=context_text,
                query=query
            )

        else:

            prompt = f"""
# Vai trò:

Hãy trả lời như một chuyên gia về rắn thực thụ,
với văn phong khoa học, tự nhiên và chuyên nghiệp.

Hãy sử dụng thông tin ngữ cảnh để trả lời câu hỏi
của người dùng một cách tự nhiên và chuyên nghiệp.

Không được phép trả lời là dựa vào thông tin ngữ cảnh
hay ngữ cảnh được cung cấp mà phải trả lời như một
chuyên gia thực thụ.

# Thông tin ngữ cảnh:

{context_text}

# Câu hỏi:

{query}

# Yêu cầu:

- Chỉ sử dụng thông tin có trong phần "Thông tin ngữ cảnh".
- Không nói rằng câu trả lời được lấy từ ngữ cảnh.
- Không suy đoán hoặc bổ sung kiến thức bên ngoài ngữ cảnh.

# Yêu cầu định dạng:

- Tuyệt đối KHÔNG sử dụng ký hiệu markdown như ##, ###
  hoặc dấu * để định dạng tiêu đề.
- Tuyệt đối KHÔNG sử dụng ký hiệu ** ** để bọc tên rắn.
- Tên khoa học của rắn được viết hoa chữ cái đầu.
- Tên thông dụng tiếng Việt được viết ngay sau tên khoa học.
- Ví dụ: Bungarus fasciatus (Rắn cạp nống).
- Chia nội dung thành các phần được đánh số (1, 2, 3, ...).
- Sử dụng các đoạn văn ngắn, ngắt dòng rõ ràng.
- Văn phong khoa học, giống như một nhà nghiên cứu
  viết trong tài liệu Word.

# Kết thúc:

Ở cuối câu trả lời, hãy đề xuất 3–5 câu hỏi liên quan
dạng gạch đầu dòng để người đọc có thể tìm hiểu sâu hơn
về loài rắn này.

Các chủ đề có thể bao gồm:

- Tên khoa học và tên thông thường
- Phân loại học
- Đặc điểm nhận dạng
- Độc tính
- Hành vi săn mồi
- Hành vi và sinh thái học
- Phân bố địa lý và môi trường sống
- Sinh sản
- Tình trạng bảo tồn
- Nghiên cứu có giá trị
- Ý nghĩa đối với con người
- Triệu chứng khi bị cắn
- Xử lý khi bị rắn cắn

# Ví dụ mẫu:

Bungarus fasciatus (Rắn cạp nống)

1. Đặc điểm nhận dạng

Bungarus fasciatus có thân hình tròn,
kích thước trung bình đến lớn.

Màu sắc đặc trưng gồm các khoang màu đen
và vàng xen kẽ rõ ràng dọc theo chiều dài cơ thể.

2. Môi trường sống và phân bố địa lý

Theo thông tin trong ngữ cảnh, loài này phân bố
tại một số khu vực thuộc Đông Nam Á.

3. Mức độ nguy hiểm

Bungarus fasciatus là loài rắn có nọc độc thần kinh.
Nọc độc có thể gây liệt cơ và suy hô hấp nếu không
được điều trị kịp thời.

Câu hỏi gợi ý:

- ...
- ...
"""

        try:

            contents = [
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(
                            text=prompt
                        ),
                    ],
                ),
            ]

            # Disable thinking
            generate_content_config = (
                types.GenerateContentConfig(
                    thinking_config=types.ThinkingConfig(
                        thinking_budget=0,
                    ),
                )
            )

            response = (
                self.client.models.generate_content(
                    model=self.model,
                    contents=contents,
                    config=generate_content_config
                )
            )

            final_response = (
                response
                .candidates[0]
                .content
                .parts[0]
                .text
            )

            return final_response

        except Exception as e:

            print(
                f"Error generating response: {e}"
            )

            return (
                "Sorry, I encountered an error while "
                f"generating the response: {str(e)}"
            )

    def generate_response_with_history(
        self,
        query: str,
        context: List[str],
        chat_history: List[Dict[str, str]],
        summary: str = None,
        custom_prompt_template: str = None
    ) -> str:

        """
        Generate response with chat history and summary.
        """

        # Prepare context
        context_text = "\n\n".join(
            [
                f"Context {i + 1}: {text}"
                for i, text in enumerate(context)
            ]
        )

        # Prepare chat history
        history_text = ""

        if chat_history:

            history_lines = []

            for msg in chat_history:

                role = (
                    "User"
                    if msg["role"] == "human"
                    else "Assistant"
                )

                history_lines.append(
                    f"{role}: {msg['content']}"
                )

            history_text = "\n".join(
                history_lines
            )

        # Prepare summary
        summary_text = (
            f"\n\nConversation Summary:\n{summary}"
            if summary
            else ""
        )

        # Build prompt
        if custom_prompt_template:

            prompt = f"""
# Vai trò:

Hãy trả lời như một chuyên gia về rắn thực thụ,
với văn phong khoa học, tự nhiên và chuyên nghiệp.

Hãy sử dụng thông tin ngữ cảnh và lịch sử trò chuyện
để trả lời câu hỏi của người dùng.

Không được phép nói rằng câu trả lời dựa vào
thông tin ngữ cảnh.

# Lịch sử trò chuyện gần đây:

{summary_text}

{history_text if history_text else "(Không có tin nhắn trước đó)"}

# Thông tin ngữ cảnh:

{custom_prompt_template.format(
    context=context_text,
    query=query
)}
"""

        else:

            prompt = f"""
# Vai trò:

Hãy trả lời như một chuyên gia về rắn thực thụ,
với văn phong khoa học, tự nhiên và chuyên nghiệp.

Hãy sử dụng thông tin ngữ cảnh và lịch sử trò chuyện
để trả lời câu hỏi của người dùng.

Không được phép nói rằng câu trả lời dựa vào
thông tin ngữ cảnh.

# Lịch sử trò chuyện gần đây:

{summary_text}

{history_text if history_text else "(Không có tin nhắn trước đó)"}

# Thông tin ngữ cảnh:

{context_text}

# Câu hỏi hiện tại:

{query}

# Yêu cầu:

- Chỉ sử dụng thông tin có trong phần
  "Thông tin ngữ cảnh".
- Không suy đoán hoặc bổ sung kiến thức
  bên ngoài ngữ cảnh.

# Yêu cầu định dạng:

- Không sử dụng ## hoặc ###.
- Không sử dụng ** để bọc tên rắn.
- Tên khoa học viết hoa chữ cái đầu.
- Tên thông dụng tiếng Việt viết ngay sau tên khoa học.
- Chia nội dung thành các phần được đánh số.
- Sử dụng đoạn văn ngắn.
- Văn phong khoa học, chuyên nghiệp.

# Kết thúc:

Đề xuất 3–5 câu hỏi liên quan để người dùng
có thể tìm hiểu sâu hơn về loài rắn.
"""

        try:

            contents = [
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(
                            text=prompt
                        ),
                    ],
                ),
            ]

            generate_content_config = (
                types.GenerateContentConfig(
                    thinking_config=types.ThinkingConfig(
                        thinking_budget=0,
                    ),
                )
            )

            response = (
                self.client.models.generate_content(
                    model=self.model,
                    contents=contents,
                    config=generate_content_config
                )
            )

            return (
                response
                .candidates[0]
                .content
                .parts[0]
                .text
            )

        except Exception as e:

            print(
                "Error generating response with history: "
                f"{e}"
            )

            return (
                "Sorry, I encountered an error: "
                f"{str(e)}"
            )

    def generate_summary(
        self,
        messages: List[Dict[str, str]]
    ) -> str:

        """
        Tạo tóm tắt cho cuộc hội thoại.
        """

        conversation_lines = []

        for msg in messages:

            role = (
                "User"
                if msg["role"] == "human"
                else "Assistant"
            )

            conversation_lines.append(
                f"{role}: {msg['content']}"
            )

        conversation_text = "\n".join(
            conversation_lines
        )

        prompt = f"""
Hãy tóm tắt ngắn gọn cuộc hội thoại sau đây
về loài rắn.

Tập trung vào:

- Các chủ đề chính được thảo luận.
- Các câu hỏi quan trọng.
- Thông tin quan trọng được cung cấp.

Giữ bản tóm tắt dưới 200 từ.

Conversation:

{conversation_text}

Summary:
"""

        try:

            contents = [
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(
                            text=prompt
                        ),
                    ],
                ),
            ]

            generate_content_config = (
                types.GenerateContentConfig(
                    thinking_config=types.ThinkingConfig(
                        thinking_budget=0,
                    ),
                )
            )

            response = (
                self.client.models.generate_content(
                    model=self.model,
                    contents=contents,
                    config=generate_content_config
                )
            )

            return (
                response
                .candidates[0]
                .content
                .parts[0]
                .text
            )

        except Exception as e:

            print(
                f"Error generating summary: {e}"
            )

            return "Error generating summary."