import os
import json
from io import BytesIO

import torch
import torch.nn as nn
from PIL import Image
from torchvision import models, transforms
from ultralytics import YOLO


class ImageService:
    def __init__(self):
        # ========================================
        # DEVICE
        # ========================================
        self.device = torch.device(
            "cuda" if torch.cuda.is_available() else "cpu"
        )

        print(f"Using device: {self.device}")

        # ========================================
        # PROJECT ROOT
        # ========================================
        # ImageService.py:
        # Snake_Dictionary/backend/services/ImageService.py
        #
        # => đi lên 3 cấp để về Snake_Dictionary
        self.project_root = os.path.dirname(
            os.path.dirname(
                os.path.dirname(
                    os.path.abspath(__file__)
                )
            )
        )

        # ========================================
        # MODEL PATHS
        # ========================================
        self.yolo_path = os.path.join(
            self.project_root,
            "best.pt"
        )

        self.swin_path = os.path.join(
            self.project_root,
            "swin_tiny_best_3.pth"
        )

        self.class_names_path = os.path.join(
            self.project_root,
            "class_names.json"
        )

        # ========================================
        # CHECK FILES
        # ========================================
        for path in [
            self.yolo_path,
            self.swin_path,
            self.class_names_path
        ]:
            if not os.path.exists(path):
                raise FileNotFoundError(
                    f"Không tìm thấy file model/config:\n{path}"
                )

        # ========================================
        # CLASS NAMES
        # ========================================
        with open(
            self.class_names_path,
            "r",
            encoding="utf-8"
        ) as f:
            self.class_names = json.load(f)

        self.num_classes = len(self.class_names)

        if self.num_classes != 122:
            raise ValueError(
                f"class_names.json phải có 122 class, "
                f"nhưng hiện tại có {self.num_classes}"
            )

        print(
            f"Loaded class names: {self.num_classes} classes"
        )

        # ========================================
        # YOLOv8
        # ========================================
        print("Loading YOLO...")

        self.yolo = YOLO(self.yolo_path)

        print("✓ YOLO loaded")

        # ========================================
        # SWIN-TINY
        # ========================================
        print("Loading Swin-Tiny...")

        self.model = models.swin_t(weights=None)

        # Checkpoint thực tế có head 127 output
        # Dataset thực tế chỉ có 122 class
        self.model.head = nn.Linear(
            self.model.head.in_features,
            127
        )

        checkpoint = torch.load(
            self.swin_path,
            map_location=self.device
        )

        # Hỗ trợ cả:
        # 1. checkpoint thuần state_dict
        # 2. checkpoint có key "state_dict"
        if isinstance(checkpoint, dict) and "state_dict" in checkpoint:
            state_dict = checkpoint["state_dict"]
        else:
            state_dict = checkpoint

        self.model.load_state_dict(
            state_dict,
            strict=True
        )

        self.model.to(self.device)
        self.model.eval()

        print("✓ Swin-Tiny loaded")
        print("✓ Swin output: 127")
        print("✓ Real classes: 122")
        # ========================================
        # TRANSFORM
        # ========================================
        self.transform = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(
                mean=[0.485, 0.456, 0.406],
                std=[0.229, 0.224, 0.225]
            )
        ])

        print("✓ ImageService ready")

    # ============================================================
    # DETECT + CLASSIFY
    # ============================================================
    async def detect_image(self, file_bytes: bytes):

        # ========================================
        # LOAD IMAGE
        # ========================================
        try:
            image = Image.open(
                BytesIO(file_bytes)
            ).convert("RGB")
        except Exception as e:
            raise ValueError(
                f"Không thể đọc ảnh: {e}"
            )

        # ========================================
        # YOLO DETECTION
        # ========================================
        results = self.yolo.predict(
            image,
            verbose=False
        )

        result = results[0]

        # Không phát hiện object
        if result.boxes is None or len(result.boxes) == 0:
            raise RuntimeError(
                "Không phát hiện được con rắn trong ảnh."
            )

        # ========================================
        # LẤY BOX CÓ CONFIDENCE CAO NHẤT
        # ========================================
        confidences = result.boxes.conf

        best_box_idx = torch.argmax(
            confidences
        ).item()

        yolo_confidence = float(
            confidences[best_box_idx].item()
        )

        box = (
            result
            .boxes
            .xyxy[best_box_idx]
            .cpu()
            .numpy()
            .astype(int)
        )

        x1, y1, x2, y2 = box

        # ========================================
        # CROP SNAKE
        # ========================================
        crop = image.crop(
            (x1, y1, x2, y2)
        )

        # ========================================
        # SWIN INPUT
        # ========================================
        image_tensor = self.transform(
            crop
        ).unsqueeze(0).to(self.device)

        # ========================================
        # SWIN CLASSIFICATION
        # ========================================
        with torch.no_grad():

            outputs = self.model(
                image_tensor
            )

            probabilities = torch.softmax(
                outputs,
                dim=1
            )[0]

            # ====================================
            # CHỈ 122 OUTPUT ĐẦU LÀ CLASS THẬT
            # ====================================
            #
            # Checkpoint có 127 output.
            # Dataset thực tế có 122 species.
            #
            # 122 -> 126 là 5 output không dùng.
            #
            real_probabilities = probabilities[
                :self.num_classes
            ]

            pred_idx = int(
                torch.argmax(
                    real_probabilities
                ).item()
            )

            pred_probability = float(
                real_probabilities[pred_idx].item()
            )

        # ========================================
        # MAP INDEX -> SPECIES
        # ========================================
        predicted_class = self.class_names[
            pred_idx
        ]

        # ========================================
        # RETURN
        # ========================================
        return {
            "predicted_class": predicted_class,
            "probability": round(
                pred_probability,
                4
            )
        }