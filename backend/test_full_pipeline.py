import json
import torch
import torch.nn as nn

from PIL import Image
from torchvision import models, transforms
from ultralytics import YOLO

from rag.embeddings import EmbeddingGenerator
from rag.qdrant_vector_store import QdrantVectorStore
from rag.llm import GeminiLLM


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

yolo = YOLO(YOLO_PATH)


# ============================================================
# LOAD SWIN
# ============================================================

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

        output = swin(image_tensor)

        probabilities = torch.softmax(
            output,
            dim=1
        )

    # Chỉ xét 122 class thật
    probabilities = probabilities[
        0, :num_classes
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

    x1 = max(0, min(x1, width))
    y1 = max(0, min(y1, height))
    x2 = max(0, min(x2, width))
    y2 = max(0, min(y2, height))

    if x2 <= x1 or y2 <= y1:
        raise RuntimeError(
            "Bounding box không hợp lệ."
        )

    crop = image.crop(
        (x1, y1, x2, y2)
    )

    species, swin_confidence = swin_predict(
        crop
    )

    return (
        species,
        yolo_confidence,
        swin_confidence
    )


# ============================================================
# RAG
# ============================================================

def retrieve_species_info(species):

    embedder = EmbeddingGenerator()

    vector_store = QdrantVectorStore()

    query = (
        f"Thông tin về loài rắn {species}"
    )

    query_embedding = (
        embedder.generate_single_embedding(
            query
        )
    )

    texts, scores = vector_store.search(
        query_embedding=query_embedding,
        k=5
    )

    return texts


# ============================================================
# MAIN
# ============================================================

def main():

    # --------------------------------------------------------
    # 1. NHẬN DIỆN
    # --------------------------------------------------------

    species, yolo_confidence, swin_confidence = (
        recognize_snake(IMAGE_PATH)
    )

    print()
    print("=" * 50)
    print("NHẬN DIỆN")
    print("=" * 50)

    print(
        f"YOLO       : Snake ({yolo_confidence:.2f})"
    )

    print(
        f"Species    : {species}"
    )

    print(
        f"Confidence : {swin_confidence:.2f}"
    )


    # --------------------------------------------------------
    # 2. RAG
    # --------------------------------------------------------

    print()
    print("=" * 50)
    print("RAG")
    print("=" * 50)

    contexts = retrieve_species_info(
        species
    )

    print(
        f"Retrieved  : {len(contexts)} chunks"
    )


    # --------------------------------------------------------
    # 3. GEMINI
    # --------------------------------------------------------

    llm = GeminiLLM()

    question = (
        f"Hãy giới thiệu ngắn gọn về loài "
        f"{species}, bao gồm đặc điểm nhận dạng, "
        f"môi trường sống và mức độ nguy hiểm."
    )

    answer = llm.generate_response(
        query=question,
        context=contexts
    )


    # --------------------------------------------------------
    # 4. OUTPUT
    # --------------------------------------------------------

    print()
    print("=" * 50)
    print("KẾT QUẢ")
    print("=" * 50)

    print(answer)


# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":
    main()