from rag.embeddings import EmbeddingGenerator
from rag.qdrant_vector_store import QdrantVectorStore
from rag.reranker import CrossEncoderReranker


def main():
    print("=" * 60)
    print("TEST RAG RERANKER")
    print("=" * 60)

    query = "Đặc điểm hình thái của rắn hổ mang chúa là gì?"

    # =========================
    # 1. EMBEDDING
    # =========================
    print("\n🧠 Loading embedding model...")
    embedder = EmbeddingGenerator()

    # =========================
    # 2. QDRANT
    # =========================
    print("\n🔌 Connecting Qdrant...")
    vector_store = QdrantVectorStore()

    # =========================
    # 3. RETRIEVAL TOP 15
    # =========================
    print("\n🔎 Query:")
    print(query)

    query_embedding = embedder.generate_single_embedding(query)

    print("\n✓ Query embedding dimension:", len(query_embedding))

    results_texts, results_scores = vector_store.search(
        query_embedding=query_embedding,
        k=15
    )

    if not results_texts:
        print("❌ Qdrant không trả về kết quả.")
        return

    passages_with_scores = list(
        zip(results_texts, results_scores)
    )

    print("\n" + "=" * 60)
    print("QDRANT TOP 15")
    print("=" * 60)

    for i, (text, score) in enumerate(
        passages_with_scores,
        start=1
    ):
        print(f"\n--- QDRANT RESULT {i} ---")
        print(f"Score: {score:.4f}")
        print(text[:500])

    # =========================
    # 4. RERANKER
    # =========================
    print("\n" + "=" * 60)
    print("🧠 LOADING CROSS-ENCODER")
    print("=" * 60)

    reranker = CrossEncoderReranker()

    print("\n✓ Model info:")
    print(reranker.get_model_info())

    # =========================
    # 5. RERANK
    # =========================
    print("\n" + "=" * 60)
    print("🚀 RERANK TOP 15 → TOP 5")
    print("=" * 60)

    reranked_results = reranker.rerank_with_original_scores(
        query=query,
        passages_with_scores=passages_with_scores,
        alpha=0.7,
        top_k=5
    )

    # =========================
    # 6. HIỂN THỊ
    # =========================
    print("\n" + "=" * 60)
    print("FINAL TOP 5 AFTER RERANKING")
    print("=" * 60)

    for i, (
        text,
        combined_score,
        cross_encoder_score,
        original_score
    ) in enumerate(reranked_results, start=1):

        print(f"\n--- FINAL RESULT {i} ---")
        print(f"Combined score : {combined_score:.4f}")
        print(f"Cross-Encoder  : {cross_encoder_score:.4f}")
        print(f"Qdrant score   : {original_score:.4f}")
        print("Text:")
        print(text)

    print("\n" + "=" * 60)
    print("✅ RERANKER TEST HOÀN TẤT")
    print("=" * 60)


if __name__ == "__main__":
    main()