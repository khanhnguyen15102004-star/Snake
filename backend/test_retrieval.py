from rag.embeddings import EmbeddingGenerator
from rag.qdrant_vector_store import QdrantVectorStore


def main():
    print("=" * 60)
    print("TEST RAG RETRIEVAL")
    print("=" * 60)

    # =========================================================
    # 1. CÂU HỎI TEST
    # =========================================================
    query = "Đặc điểm hình thái của rắn hổ mang chúa là gì?"

    # =========================================================
    # 2. LOAD EMBEDDING MODEL
    # =========================================================
    print("\n🧠 Loading embedding model...")
    embedder = EmbeddingGenerator()

    # =========================================================
    # 3. KẾT NỐI QDRANT
    # =========================================================
    print("\n🔌 Connecting Qdrant...")
    vector_store = QdrantVectorStore()

    # =========================================================
    # 4. HIỂN THỊ CÂU HỎI
    # =========================================================
    print("\n🔎 Query:")
    print(query)

    # =========================================================
    # 5. EMBEDDING CÂU HỎI
    # =========================================================
    query_embedding = embedder.generate_single_embedding(query)

    print("\n✓ Query embedding dimension:", len(query_embedding))

    # =========================================================
    # 6. SEARCH QDRANT
    # =========================================================
    results_texts, results_scores = vector_store.search(
        query_embedding=query_embedding,
        k=5
    )

    # =========================================================
    # 7. HIỂN THỊ KẾT QUẢ
    # =========================================================
    print("\n" + "=" * 60)
    print("TOP 5 RESULTS")
    print("=" * 60)

    if not results_texts:
        print("❌ Không tìm thấy kết quả.")
        return

    for i, (text, score) in enumerate(
        zip(results_texts, results_scores),
        start=1
    ):
        print(f"\n--- RESULT {i} ---")
        print(f"Score: {score:.4f}")
        print("Text:")
        print(text)

    # =========================================================
    # 8. TỔNG KẾT
    # =========================================================
    print("\n" + "=" * 60)
    print("✅ RETRIEVAL TEST HOÀN TẤT")
    print("=" * 60)
    print(f"Số kết quả: {len(results_texts)}")


if __name__ == "__main__":
    main()