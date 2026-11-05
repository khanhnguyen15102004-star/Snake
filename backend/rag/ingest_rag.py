import json
import uuid

from qdrant_client.models import PointStruct

from rag.embeddings import EmbeddingGenerator
from rag.qdrant_vector_store import QdrantVectorStore


# =========================================================
# CONFIG
# =========================================================

JSON_PATH = "rag_documents_122_species.json"

BATCH_SIZE = 32

# True: xóa collection cũ và tạo lại từ đầu
# Dùng True khi ingest lần đầu hoặc muốn rebuild toàn bộ RAG.
RECREATE_COLLECTION = True


# Những field này KHÔNG đưa vào embedding
# nhưng name/url vẫn được lưu trong payload.
SKIP_FIELDS = {
    "id",
    "name_en",
    "name_vn",
    "url",
}


# =========================================================
# LOAD JSON
# =========================================================

def load_documents():
    print("=" * 60)
    print("📂 ĐỌC RAG JSON")
    print("=" * 60)

    with open(JSON_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Trường hợp:
    # {
    #     "documents": [...]
    # }
    if isinstance(data, dict):
        if "documents" not in data:
            raise ValueError(
                "JSON là dict nhưng không có key 'documents'."
            )

        documents = data["documents"]

    # Trường hợp JSON là:
    # [...]
    elif isinstance(data, list):
        documents = data

    else:
        raise ValueError(
            "Cấu trúc JSON không hợp lệ."
        )

    if not isinstance(documents, list):
        raise ValueError(
            "'documents' phải là một list."
        )

    print(f"✓ Số loài đọc được: {len(documents)}")

    return documents


# =========================================================
# BUILD CHUNKS
# =========================================================

def build_chunks(documents):

    print()
    print("=" * 60)
    print("🧩 TÁCH DOCUMENT THÀNH CHUNKS")
    print("=" * 60)

    chunks = []

    for doc in documents:

        species_id = str(doc.get("id", "")).strip()
        name_en = str(doc.get("name_en", "")).strip()
        name_vn = str(doc.get("name_vn", "")).strip()

        # URL ảnh không embedding
        url = doc.get("url", "")

        if url is None:
            url = ""

        url = str(url).strip()

        # Kiểm tra thông tin cơ bản
        if not species_id:
            print("⚠️ Có document thiếu id")

        if not name_en:
            print(
                f"⚠️ Species {species_id} thiếu name_en"
            )

        if not name_vn:
            print(
                f"⚠️ Species {species_id} thiếu name_vn"
            )

        # -----------------------------------------------
        # Mỗi field kiến thức = 1 chunk
        # -----------------------------------------------

        for field, content in doc.items():

            # Không embed metadata
            if field in SKIP_FIELDS:
                continue

            # Bỏ field rỗng
            if content is None:
                continue

            content = str(content).strip()

            if not content:
                continue

            # Nội dung đưa vào embedding
            text = (
                f"Loài: {name_en} ({name_vn})\n"
                f"Chủ đề: {field}\n"
                f"Nội dung: {content}"
            )

            chunks.append({
                "species_id": species_id,
                "name_en": name_en,
                "name_vn": name_vn,
                "section": field,
                "text": text,
                "url": url,
            })

    print(f"✓ Tổng số chunks: {len(chunks)}")

    if len(documents) > 0:
        avg = len(chunks) / len(documents)

        print(
            f"✓ Trung bình: {avg:.2f} chunks/loài"
        )

    return chunks


# =========================================================
# QDRANT COLLECTION
# =========================================================

def prepare_collection(vector_store):

    print()
    print("=" * 60)
    print("🗄️ CHUẨN BỊ QDRANT")
    print("=" * 60)

    client = vector_store.client
    collection_name = vector_store.collection_name

    collections = client.get_collections().collections

    exists = any(
        collection.name == collection_name
        for collection in collections
    )

    if exists:

        print(
            f"✓ Collection đã tồn tại: "
            f"{collection_name}"
        )

        if RECREATE_COLLECTION:

            print("🗑️ Xóa collection cũ...")

            client.delete_collection(
                collection_name=collection_name
            )

            print("✓ Đã xóa collection cũ")

            exists = False

    if not exists:

        print(
            f"🆕 Collection chưa tồn tại: "
            f"{collection_name}"
        )

        # QdrantVectorStore của anh đã có
        # dimension trong config.
        dimension = vector_store.dimension

        print(
            f"✓ Tạo collection "
            f"(dimension={dimension}, COSINE)"
        )

        from qdrant_client.models import (
            VectorParams,
            Distance
        )

        client.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(
                size=dimension,
                distance=Distance.COSINE,
            ),
        )

        print("✓ Tạo collection thành công")

    return client, collection_name


# =========================================================
# INGEST
# =========================================================

def ingest_chunks(
    chunks,
    embedder,
    client,
    collection_name,
):

    print()
    print("=" * 60)
    print("🚀 EMBEDDING + UPLOAD QDRANT")
    print("=" * 60)

    total = len(chunks)

    if total == 0:
        print("❌ Không có chunk để ingest.")
        return

    total_batches = (
        total + BATCH_SIZE - 1
    ) // BATCH_SIZE

    for batch_index, start in enumerate(
        range(0, total, BATCH_SIZE),
        start=1,
    ):

        end = min(
            start + BATCH_SIZE,
            total,
        )

        batch = chunks[start:end]

        print()
        print(
            f"📦 Batch "
            f"{batch_index}/{total_batches}"
            f" | {start + 1}-{end}/{total}"
        )

        # -----------------------------------------------
        # TEXT
        # -----------------------------------------------

        texts = [
            item["text"]
            for item in batch
        ]

        # -----------------------------------------------
        # EMBEDDING
        # -----------------------------------------------

        embeddings = embedder.generate_embeddings(
            texts,
            batch_size=BATCH_SIZE,
            show_progress=False,
        )

        if len(embeddings) != len(batch):
            raise RuntimeError(
                "Số embedding không khớp số chunk."
            )

        # -----------------------------------------------
        # QDRANT POINTS
        # -----------------------------------------------

        points = []

        for item, embedding in zip(
            batch,
            embeddings,
        ):

            point = PointStruct(
                id=str(uuid.uuid4()),

                vector=embedding.tolist(),

                payload={
                    # Nội dung RAG
                    "text": item["text"],

                    # Thông tin loài
                    "species_id": item["species_id"],
                    "name_en": item["name_en"],
                    "name_vn": item["name_vn"],

                    # Chủ đề
                    "section": item["section"],

                    # URL ảnh
                    "url": item["url"],
                },
            )

            points.append(point)

        # -----------------------------------------------
        # UPSERT
        # -----------------------------------------------

        client.upsert(
            collection_name=collection_name,
            points=points,
        )

        print(
            f"✓ Upload {len(points)} vectors"
        )


# =========================================================
# VERIFY
# =========================================================

def verify_qdrant(
    client,
    collection_name,
):

    print()
    print("=" * 60)
    print("🔎 KIỂM TRA QDRANT")
    print("=" * 60)

    info = client.get_collection(
        collection_name=collection_name
    )

    print(
        f"Collection : {collection_name}"
    )

    print(
        f"Vectors    : {info.points_count}"
    )

    if info.points_count > 0:
        print(
            "✅ Qdrant đã có dữ liệu."
        )
    else:
        print(
            "❌ Collection đang rỗng."
        )


# =========================================================
# MAIN
# =========================================================

def main():

    print()
    print("=" * 60)
    print("🐍 SNAKE RAG INGEST")
    print("=" * 60)

    # -----------------------------------------------------
    # 1. JSON
    # -----------------------------------------------------

    documents = load_documents()

    # -----------------------------------------------------
    # 2. CHUNKS
    # -----------------------------------------------------

    chunks = build_chunks(documents)

    # -----------------------------------------------------
    # 3. EMBEDDING MODEL
    # -----------------------------------------------------

    print()
    print("=" * 60)
    print("🧠 KHỞI TẠO EMBEDDING MODEL")
    print("=" * 60)

    embedder = EmbeddingGenerator()

    print(
        "✓ Embedding model đã sẵn sàng"
    )

    # -----------------------------------------------------
    # 4. QDRANT
    # -----------------------------------------------------

    print()
    print("=" * 60)
    print("🔌 KẾT NỐI QDRANT")
    print("=" * 60)

    vector_store = QdrantVectorStore()

    print(
        "✓ Qdrant client đã sẵn sàng"
    )

    # -----------------------------------------------------
    # 5. COLLECTION
    # -----------------------------------------------------

    client, collection_name = (
        prepare_collection(vector_store)
    )

    # -----------------------------------------------------
    # 6. INGEST
    # -----------------------------------------------------

    ingest_chunks(
        chunks=chunks,
        embedder=embedder,
        client=client,
        collection_name=collection_name,
    )

    # -----------------------------------------------------
    # 7. VERIFY
    # -----------------------------------------------------

    verify_qdrant(
        client=client,
        collection_name=collection_name,
    )

    print()
    print("=" * 60)
    print("🎉 INGEST RAG HOÀN TẤT")
    print("=" * 60)


# =========================================================
# RUN
# =========================================================

if __name__ == "__main__":
    main()