from rag.embeddings import EmbeddingGenerator
from rag.qdrant_vector_store import QdrantVectorStore
from rag.reranker import CrossEncoderReranker


def main():
    print("=" * 60)
    print("TEST CROSS-ENCODER ONLY")
    print("=" * 60)

    query = "Đặc điểm hình thái của rắn hổ mang chúa là gì?"

    # 1. Embedding
    print("\n🧠 Loading embedding model...")
    embedder = EmbeddingGenerator()

    # 2. Qdrant
    print("\n🔌 Connecting Qdrant...")
    vector_store = QdrantVectorStore()

    # 3. Lấy TOP 15 từ Qdrant
    query_embedding = embedder.generate_single_embedding(query)

    results_texts, results_scores = vector_store.search(
        query_embedding=query_embedding,
        k=15
    )

    if not results_texts:
        print("❌ Qdrant không trả về kết quả.")
        return

    # 4. Cross-Encoder
    print("\n🧠 Loading Cross-Encoder...")
    reranker = CrossEncoderReranker()

    # CHỈ Cross-Encoder, không kết hợp Qdrant score
    reranked_results = reranker.rerank(
        query=query,
        passages=results_texts,
        top_k=5
    )

    print("\n" + "=" * 60)
    print("CROSS-ENCODER ONLY — TOP 5")
    print("=" * 60)

    for i, (text, score) in enumerate(reranked_results, start=1):
        print(f"\n--- RESULT {i} ---")
        print(f"Cross-Encoder score: {score:.4f}")
        print("Text:")
        print(text)

    print("\n" + "=" * 60)
    print("✅ TEST HOÀN TẤT")
    print("=" * 60)


if __name__ == "__main__":
    main()