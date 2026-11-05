from sentence_transformers import SentenceTransformer
from backend.config.rag_config import RagConfig

import numpy as np
from typing import List, Union
import time
import torch
import os


# Force offline mode for HuggingFace to use cached models
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_HUB_OFFLINE"] = "1"


class EmbeddingGenerator:
    """Handles text embedding generation using local embedding model"""

    def __init__(self):
        """Initialize the embedding generator with local model"""

        print(
            f"Loading embedding model: "
            f"{RagConfig.EMBEDDING_MODEL}"
        )

        # Set device
        self.device = (
            "cuda"
            if torch.cuda.is_available()
            else "cpu"
        )

        print(
            f"Using device: {self.device}"
        )

        try:
            # Load model from cache
            self.model = SentenceTransformer(
                RagConfig.EMBEDDING_MODEL,
                device=self.device
            )

            print(
                "✓ Model loaded from cache! "
                f"Embedding dimension: "
                f"{self.model.get_sentence_embedding_dimension()}"
            )

        except Exception as e:

            print(
                f"❌ Error loading model: {e}"
            )

            print(
                "💡 Model may not be cached yet. "
                "Please run once with internet to download:"
            )

            print(
                "   python -c "
                "\"from sentence_transformers import "
                "SentenceTransformer; "
                f"SentenceTransformer('{RagConfig.EMBEDDING_MODEL}')\""
            )

            raise

    def generate_embeddings(
        self,
        texts: Union[str, List[str]],
        batch_size: int = None,
        show_progress: bool = True
    ) -> np.ndarray:
        """
        Generate embeddings for given text(s)
        using local model.
        """

        if isinstance(texts, str):
            texts = [texts]

        if batch_size is None:
            batch_size = (
                RagConfig.EMBEDDING_BATCH_SIZE
            )

        try:
            # E5 model: passage prefix
            processed_texts = [
                f"passage: {text}"
                for text in texts
            ]

            print(
                f"  Generating {len(texts)} embeddings "
                f"with {RagConfig.EMBEDDING_MODEL}..."
            )

            embeddings = self.model.encode(
                processed_texts,
                batch_size=batch_size,
                show_progress_bar=show_progress,
                convert_to_numpy=True,
                normalize_embeddings=True
            )

            print(
                f"  ✓ Successfully generated "
                f"{len(embeddings)} embeddings"
            )

            return embeddings

        except Exception as e:

            print(
                f"Error generating embeddings: {e}"
            )

            raise

    def generate_single_embedding(
        self,
        text: str
    ) -> np.ndarray:
        """
        Generate embedding for a single text.
        Optimized for query.
        """

        try:
            # E5 model: query prefix
            processed_text = (
                f"query: {text}"
            )

            embedding = self.model.encode(
                processed_text,
                convert_to_numpy=True,
                normalize_embeddings=True
            )

            return embedding

        except Exception as e:

            print(
                f"Error generating single embedding: {e}"
            )

            raise