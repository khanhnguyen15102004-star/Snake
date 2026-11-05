import json

import torch
import torch.nn as nn

from PIL import Image
from torchvision import models, transforms
from ultralytics import YOLO

from backend.rag.embeddings import EmbeddingGenerator
from backend.rag.qdrant_vector_store import QdrantVectorStore
from backend.rag.llm import GeminiLLM


# ============================================================
# CONFIG
# ============================================================

YOLO_PATH = "best.pt"
SWIN_PATH = "swin_tiny_best_3.pth"
CLASS_NAMES_PATH = "class_names.json"

IMAGE_PATH = "1743417365_1.webp"


# ============================================================
# DEVICE
# ============================================================

device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)


# ============================================================
# LOAD CLASS NAMES
# ============================================================

with open(
    CLASS_NAMES_PATH,
    "r",
    encoding="utf-8"
) as f:
    class_names = json.load(f)

num_classes = len(class_names)


# ============================================================
# LOAD YOLO
# ============================================================

print("Loading YOLO...")

yolo = YOLO(YOLO_PATH)

print("✓ YOLO loaded")


# ============================================================
# LOAD SWIN
# ============================================================

print("Loading Swin-Tiny...")

checkpoint = torch.load(
    SWIN_PATH,
    map_location=device
)

if (
    isinstance(checkpoint, dict)
    and "model_state_dict" in checkpoint
):
    checkpoint = checkpoint["model_state_dict"]


checkpoint_num_classes = checkpoint[
    "head.weight"
].shape[0]


swin = models.swin_t(
    weights=None
)

swin.head = nn.Linear(
    swin.head.in_features,
    checkpoint_num_classes
)

swin.load_state_dict(
    checkpoint
)

swin = swin.to(device)
swin.eval()

print(
    f"✓ Swin-Tiny loaded "
    f"(output={checkpoint_num_classes}, "
    f"real classes={num_classes})"
)


# ============================================================
# TRANSFORM
# ============================================================

transform = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(
        [0.485, 0.456, 0.406],
        [0.229, 0.224, 0.225]
    )
])


# ============================================================
# SWIN PREDICT
# ============================================================

def swin_predict(image):

    image_tensor = transform(image)

    image_tensor = image_tensor.unsqueeze(0)

    image_tensor = image_tensor.to(device)

    with torch.no_grad():

        output = swin(
            image_tensor
        )

        probabilities = torch.softmax(
            output,
            dim=1
        )

    # Chỉ xét 122 class thật
    probabilities = probabilities[
        0,
        :num_classes
    ]

    pred_idx = torch.argmax(
        probabilities
    ).item()

    confidence = probabilities[
        pred_idx
    ].item()

    species = class_names[
        pred_idx
    ]

    return species, confidence


# ============================================================
# YOLO + SWIN
# ============================================================

def recognize_snake(image_path):

    image = Image.open(
        image_path
    ).convert("RGB")

    results = yolo(
        image_path
    )

    if (
        len(results) == 0
        or results[0].boxes is None
        or len(results[0].boxes) == 0
    ):
        raise RuntimeError(
            "YOLO không phát hiện rắn."
        )

    result = results[0]

    confidences = result.boxes.conf

    best_idx = torch.argmax(
        confidences
    ).item()

    box = result.boxes.xyxy[
        best_idx
    ].cpu().numpy()

    yolo_confidence = confidences[
        best_idx
    ].item()

    x1, y1, x2, y2 = map(
        int,
        box
    )

    width, height = image.size

    x1 = max(
        0,
        min(x1, width)
    )

    y1 = max(
        0,
        min(y1, height)
    )

    x2 = max(
        0,
        min(x2, width)
    )

    y2 = max(
        0,
        min(y2, height)
    )

    if (
        x2 <= x1
        or y2 <= y1
    ):
        raise RuntimeError(
            "Bounding box không hợp lệ."
        )

    crop = image.crop(
        (x1, y1, x2, y2)
    )

    species, swin_confidence = (
        swin_predict(crop)
    )

    return (
        species,
        yolo_confidence,
        swin_confidence
    )


# ============================================================
# RAG - RETRIEVE
# ============================================================

def retrieve_species_info(
    species,
    question,
    k=5
):

    print()
    print("Loading embedding model...")

    embedder = EmbeddingGenerator()

    vector_store = QdrantVectorStore()

    query = (
        f"Loài rắn: {species}. "
        f"Câu hỏi: {question}"
    )

    query_embedding = (
        embedder.generate_single_embedding(
            query
        )
    )

    texts, scores = vector_store.search(
        query_embedding=query_embedding,
        k=k
    )

    return texts, scores


# ============================================================
# FOLLOW-UP QUESTIONS
# ============================================================

def build_follow_up_questions(
    species
):

    return [

        (
            f"Tên khoa học và tên thông thường "
            f"của {species} có ý nghĩa nguồn gốc "
            f"như thế nào?"
        ),

        (
            f"Phân loại học của {species} "
            f"có điểm gì đặc biệt về mặt di truyền?"
        ),

        (
            f"Phân vùng địa lý và môi trường sống "
            f"của {species} có nguy cơ bị ảnh hưởng "
            f"như thế nào?"
        ),

        (
            f"Đặc điểm sinh sản của {species} "
            f"diễn ra như thế nào?"
        ),

        (
            f"Nghiên cứu {species} có giá trị gì "
            f"đối với đa dạng sinh học và y học?"
        )

    ]


# ============================================================
# PRINT QUESTIONS
# ============================================================

def print_follow_up_questions(
    questions
):

    print()
    print("=" * 70)
    print("CÂU HỎI GỢI Ý")
    print("=" * 70)

    for i, question in enumerate(
        questions,
        start=1
    ):

        print(
            f"{i}. {question}"
        )


# ============================================================
# MAIN
# ============================================================

def main():

    # ========================================================
    # 1. NHẬN DIỆN
    # ========================================================

    print()
    print("=" * 70)
    print("BẮT ĐẦU NHẬN DIỆN")
    print("=" * 70)

    (
        species,
        yolo_confidence,
        swin_confidence
    ) = recognize_snake(
        IMAGE_PATH
    )

    print()
    print("=" * 70)
    print("NHẬN DIỆN")
    print("=" * 70)

    print(
        f"YOLO       : Snake "
        f"({yolo_confidence:.2f})"
    )

    print(
        f"Species    : {species}"
    )

    print(
        f"Confidence : "
        f"{swin_confidence:.2f}"
    )


    # ========================================================
    # 2. GEMINI
    # ========================================================

    print()
    print("=" * 70)
    print("KHỞI TẠO GEMINI")
    print("=" * 70)

    llm = GeminiLLM()

    print("✓ Gemini initialized")


    # ========================================================
    # 3. RAG + GEMINI - CÂU HỎI BAN ĐẦU
    # ========================================================

    initial_question = (

        f"Hãy giới thiệu ngắn gọn về loài "
        f"{species}, bao gồm đặc điểm nhận dạng, "
        f"môi trường sống và mức độ nguy hiểm."

    )

    print()
    print("=" * 70)
    print("RAG - CÂU HỎI BAN ĐẦU")
    print("=" * 70)

    contexts, scores = retrieve_species_info(
        species=species,
        question=initial_question,
        k=5
    )

    print(
        f"Retrieved: {len(contexts)} chunks"
    )

    print()
    print("Đang tạo câu trả lời...")


    answer = llm.generate_response(
        query=initial_question,
        context=contexts
    )


    # ========================================================
    # 4. OUTPUT BAN ĐẦU
    # ========================================================

    print()
    print("=" * 70)
    print("KẾT QUẢ")
    print("=" * 70)

    print(answer)


    # ========================================================
    # 5. TẠO CÂU HỎI GỢI Ý
    # ========================================================

    follow_up_questions = (
        build_follow_up_questions(
            species
        )
    )


    # ========================================================
    # 6. CHO PHÉP CHỌN CÂU HỎI
    # ========================================================

    while True:

        print_follow_up_questions(
            follow_up_questions
        )

        print()
        print(
            "Nhập 1-5 để hỏi tiếp."
        )

        print(
            "Nhấn Enter để kết thúc."
        )

        choice = input(
            "\nChọn câu hỏi: "
        ).strip()


        # ----------------------------------------------------
        # THOÁT
        # ----------------------------------------------------

        if choice == "":

            print()
            print("=" * 70)
            print("KẾT THÚC")
            print("=" * 70)

            break


        # ----------------------------------------------------
        # KIỂM TRA INPUT
        # ----------------------------------------------------

        if choice not in [
            "1",
            "2",
            "3",
            "4",
            "5"
        ]:

            print()
            print(
                "❌ Vui lòng nhập số từ 1 đến 5."
            )

            continue


        # ----------------------------------------------------
        # LẤY CÂU HỎI ĐƯỢC CHỌN
        # ----------------------------------------------------

        selected_question = (
            follow_up_questions[
                int(choice) - 1
            ]
        )


        # ====================================================
        # 7. RAG LẠI CHO CÂU HỎI MỚI
        # ====================================================

        print()
        print("=" * 70)
        print("CÂU HỎI TIẾP THEO")
        print("=" * 70)

        print(
            selected_question
        )

        print()
        print("=" * 70)
        print("RAG")
        print("=" * 70)


        new_contexts, new_scores = (
            retrieve_species_info(
                species=species,
                question=selected_question,
                k=5
            )
        )


        print(
            f"Retrieved: "
            f"{len(new_contexts)} chunks"
        )


        # ====================================================
        # 8. GEMINI TRẢ LỜI
        # ====================================================

        print()
        print(
            "Đang tạo câu trả lời..."
        )


        follow_up_answer = (
            llm.generate_response(
                query=selected_question,
                context=new_contexts
            )
        )


        # ====================================================
        # 9. HIỂN THỊ CÂU TRẢ LỜI
        # ====================================================

        print()
        print("=" * 70)
        print("TRẢ LỜI")
        print("=" * 70)

        print(
            follow_up_answer
        )


# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":

    main()