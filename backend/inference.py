import json
import torch
import torch.nn as nn

from PIL import Image
from torchvision import models, transforms
from ultralytics import YOLO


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
# LOAD SWIN CHECKPOINT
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


# Lấy số output thật của checkpoint
checkpoint_num_classes = checkpoint[
    "head.weight"
].shape[0]


# ============================================================
# LOAD SWIN-TINY
# ============================================================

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
# SWIN PREDICTION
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
    real_probabilities = probabilities[
        0, :num_classes
    ]

    pred_idx = torch.argmax(
        real_probabilities
    ).item()

    confidence = real_probabilities[
        pred_idx
    ].item()

    species = class_names[
        pred_idx
    ]

    return species, confidence


# ============================================================
# MAIN
# ============================================================

def predict(image_path):

    image = Image.open(
        image_path
    ).convert("RGB")


    # ========================================================
    # YOLO DETECTION
    # ========================================================

    results = yolo(image_path)

    if (
        len(results) == 0
        or results[0].boxes is None
        or len(results[0].boxes) == 0
    ):
        print("YOLO: Không phát hiện rắn")
        return


    result = results[0]

    # Lấy bounding box có confidence cao nhất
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


    # ========================================================
    # CẮT ẢNH RẮN
    # ========================================================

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
        print("YOLO: Bounding box không hợp lệ")
        return


    crop = image.crop(
        (
            x1,
            y1,
            x2,
            y2
        )
    )


    # ========================================================
    # SWIN CLASSIFICATION
    # ========================================================

    species, swin_confidence = swin_predict(
        crop
    )


    # ========================================================
    # KẾT QUẢ
    # ========================================================

    print()
    print("=" * 40)
    print("KẾT QUẢ")
    print("=" * 40)

    print(
        f"YOLO       : Snake ({yolo_confidence:.2f})"
    )

    print(
        f"Species    : {species}"
    )

    print(
        f"Confidence : {swin_confidence:.2f}"
    )

    print("=" * 40)


# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":

    predict(
        IMAGE_PATH
    )