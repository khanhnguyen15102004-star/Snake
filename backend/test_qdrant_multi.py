from rag.embeddings import EmbeddingGenerator
from rag.qdrant_vector_store import QdrantVectorStore


QUERIES = [
    "Đặc điểm hình thái của rắn hổ mang chúa là gì?",
    "Rắn hổ mang chúa phân bố ở đâu?",
    "Rắn hổ mang chúa có độc không?",
    "Rắn hổ mang chúa ăn gì?",
    "Rắn hổ mang chúa sinh sản như thế nào?",
    "Nếu bị rắn hổ mang chúa cắn thì xử lý thế nào?",
    "Rắn hổ mang Xiêm có đặc điểm hình thái gì?",
    "Rắn hổ mang Xiêm phân bố ở đâu?",
    "Rắn hổ mang Xiêm có độc không?",
    "Rắn hổ mang Xiêm ăn gì?",
]


def main():
    print("=" * 70)
    print("TEST QDRANT RETRIEVAL - MULTIPLE QUERIES")
    print("=" * 70)

    print("\n🧠 Loading embedding model...")
    embedder = EmbeddingGenerator()

    print("\n🔌 Connecting Qdrant...")
    vector_store = QdrantVectorStore()

    for query_index, query in enumerate(QUERIES, start=1):

        print("\n" + "=" * 70)
        print(f"QUERY {query_index}/{len(QUERIES)}")
        print("=" * 70)

        print(f"\n🔎 {query}")

        query_embedding = embedder.generate_single_embedding(query)

        results_texts, results_scores = vector_store.search(
            query_embedding=query_embedding,
            k=5
        )

        if not results_texts:
            print("❌ Không có kết quả.")
            continue

        for i, (text, score) in enumerate(
            zip(results_texts, results_scores),
            start=1
        ):
            first_line = text.split("\n")[0]
            second_line = text.split("\n")[1]

            print(
                f"{i}. Score={score:.4f} | "
                f"{first_line} | {second_line}"
            )

    print("\n" + "=" * 70)
    print("✅ TEST HOÀN TẤT")
    print("=" * 70)


if __name__ == "__main__":
    main()