
import os
import uuid
from datetime import datetime
from io import BytesIO
from typing import Annotated

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    Form,
    HTTPException,
    status,
    Depends,
)

from PIL import Image

from backend.services.UserService import UserService
from backend.services.RagService import RagService
from backend.services.ImageService import ImageService
from backend.config.rag_config import RagConfig
from backend.services.ChatHistoryService import ChatHistoryService

from backend.pydantics.chat import (
    ChatRequest,
    ChatResponse,
    RenameChatRequest,
)


app_router = APIRouter()


# ============================================================
# INITIALIZE SERVICES
# ============================================================

rag_service = RagService()
image_service = ImageService()


# ============================================================
# LOAD EXISTING RAG INDEX
# ============================================================

if not rag_service.load_existing_index():
    print("Warning: No existing RAG index found.")


# ============================================================
# CONFIGURATION
# ============================================================

MAX_MESSAGES_BEFORE_SUMMARY = 4

RECENT_MESSAGES_COUNT = 3


# ============================================================
# HELPER: SAVE UPLOADED IMAGE
# ============================================================

async def save_uploaded_snake_image(
    file_bytes: bytes,
    original_filename: str,
    snake_name: str,
    probability: float
):
    """
    Lưu ảnh rắn vào static/<snake_name>/
    và lưu lịch sử prediction.
    """

    base_upload_folder = "static"

    snake_folder = os.path.join(
        base_upload_folder,
        snake_name
    )

    os.makedirs(
        snake_folder,
        exist_ok=True
    )

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S"
    )

    unique_filename = (
        f"{timestamp}_"
        f"{uuid.uuid4().hex[:8]}_"
        f"{original_filename}"
    )

    file_path = os.path.join(
        snake_folder,
        unique_filename
    )

    image = Image.open(
        BytesIO(file_bytes)
    )

    image = image.convert("RGB")

    image.save(file_path)

    relative_path = (
        f"{snake_name}/{unique_filename}"
    )

    print(
        f"Saving predicted snake image: "
        f"{relative_path}"
    )

    await ChatHistoryService.add_history_predict(
        label=snake_name,
        confident=f"{probability:.2%}",
        file_name=relative_path
    )

    return unique_filename, relative_path


# ============================================================
# POST /prompt
# USER AUTHENTICATED
# ============================================================

@app_router.post(
    "/prompt",
    response_model=ChatResponse,
    status_code=status.HTTP_200_OK
)
async def get_answer(
    current_user: Annotated[
        dict,
        Depends(UserService.get_current_user)
    ],
    chat_id: str = Form(None),
    message: str = Form(None),
    file: UploadFile = File(None)
):

    user_id = current_user["_id"]

    try:

        # ====================================================
        # VALIDATION
        # ====================================================

        if not message and not file:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "You must provide either "
                    "a message or a file."
                )
            )

        snake_name = None
        metadata = {}
        relative_path = None
        user_message_content = message or ""

        # ====================================================
        # STEP 1: PROCESS IMAGE
        # ====================================================

        if file:

            print(
                "📸 Processing uploaded image..."
            )

            file_bytes = await file.read()

            detection_result = (
                await image_service.detect_image(
                    file_bytes
                )
            )

            snake_name = (
                detection_result[
                    "predicted_class"
                ]
            )

            probability = (
                detection_result[
                    "probability"
                ]
            )

            metadata[
                "snake_detected"
            ] = snake_name

            metadata[
                "probability"
            ] = probability

            print(
                f"Detected snake: "
                f"{snake_name} "
                f"(confidence: "
                f"{probability:.2%})"
            )

            # --------------------------------------------
            # SAVE IMAGE
            # --------------------------------------------

            (
                unique_filename,
                relative_path
            ) = await save_uploaded_snake_image(
                file_bytes=file_bytes,
                original_filename=file.filename,
                snake_name=snake_name,
                probability=probability
            )

            # --------------------------------------------
            # IMAGE ONLY MODE
            # --------------------------------------------

            if not message:

                user_message_content = (
                    f"[Uploaded image of "
                    f"{snake_name}]"
                )

                print(
                    "Image-only mode: "
                    "Auto-generated message"
                )

        # ====================================================
        # STEP 2: CREATE / VERIFY CHAT
        # ====================================================

        if not chat_id:

            title = (
                message
                if message
                else (
                    f"Chat về {snake_name}"
                    if snake_name
                    else "New Chat"
                )
            )

            chat_id = (
                await ChatHistoryService
                .create_new_chat_history(
                    user_id=user_id,
                    title=title
                )
            )

            print(
                f"Created new chat: {chat_id}"
            )

        else:

            existing_chat = (
                await ChatHistoryService
                .get_chat_history(
                    chat_id
                )
            )

            if not existing_chat:

                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Chat not found"
                )

        # ====================================================
        # STEP 3: SAVE USER MESSAGE
        # ====================================================

        print(
            "Saving user message to MongoDB..."
        )

        success = (
            await ChatHistoryService.add_message(
                chat_id=chat_id,
                role="human",
                content=user_message_content,
                file_name=relative_path,
                metadata=metadata
            )
        )

        if not success:

            raise HTTPException(
                status_code=(
                    status.HTTP_500_INTERNAL_SERVER_ERROR
                ),
                detail="Failed to save user message"
            )

        # ====================================================
        # STEP 4: GET CHAT HISTORY
        # ====================================================

        print(
            "Fetching recent chat history..."
        )

        recent_messages = (
            await ChatHistoryService
            .get_recent_messages(
                chat_id=chat_id,
                limit=RECENT_MESSAGES_COUNT
            )
        )

        summary = (
            await ChatHistoryService
            .get_chat_summary(
                chat_id
            )
        )

        print(
            f"Retrieved "
            f"{len(recent_messages)} "
            f"recent messages"
        )

        if summary:

            print(
                f"Found existing summary: "
                f"{summary[:100]}..."
            )

        # ====================================================
        # STEP 5: QUERY RAG
        # ====================================================

        print(
            "Querying RAG for relevant context..."
        )

        if snake_name:

            print(
                f"Image detected: "
                f"{snake_name}"
            )

            if message:

                print(
                    f"User question: "
                    f"{message}"
                )

            else:

                print(
                    "No specific question - "
                    "general description"
                )

            rag_result = (
                rag_service.query_with_image(
                    snake_name=snake_name,
                    user_question=message,
                    top_k=RagConfig.TOP_K_RESULTS,
                    chat_history=recent_messages,
                    summary=summary
                )
            )

        else:

            print(
                f"Text-only query: "
                f"{message}"
            )

            rag_result = (
                rag_service.query(
                    question=message,
                    top_k=RagConfig.TOP_K_RESULTS,
                    chat_history=recent_messages,
                    summary=summary
                )
            )

        # ====================================================
        # CHECK RAG ERROR
        # ====================================================

        if "error" in rag_result:

            raise HTTPException(
                status_code=(
                    status.HTTP_500_INTERNAL_SERVER_ERROR
                ),
                detail=(
                    f"RAG query failed: "
                    f"{rag_result['error']}"
                )
            )

        # ====================================================
        # STEP 6: GET AI RESPONSE
        # ====================================================

        ai_response = (
            rag_result["response"]
        )

        context_used = (
            rag_result.get(
                "num_context_chunks",
                0
            )
        )

        print(
            f"RAG response generated "
            f"(used {context_used} "
            f"context chunks)"
        )

        # ====================================================
        # STEP 7: SAVE AI MESSAGE
        # ====================================================

        ai_metadata = {

            "context_chunks_used":
                context_used,

            "reranking_used":
                rag_result.get(
                    "rerank_info",
                    {}
                ).get(
                    "reranking_used",
                    False
                )
        }

        success = (
            await ChatHistoryService.add_message(
                chat_id=chat_id,
                role="ai",
                content=ai_response,
                metadata=ai_metadata
            )
        )

        if not success:

            raise HTTPException(
                status_code=(
                    status.HTTP_500_INTERNAL_SERVER_ERROR
                ),
                detail="Failed to save AI response"
            )

        # ====================================================
        # STEP 8: SUMMARY
        # ====================================================

        was_summarized = False

        total_messages = (
            await ChatHistoryService
            .get_message_count(
                chat_id
            )
        )

        print(
            f"Total messages in chat: "
            f"{total_messages}"
        )

        if (
            total_messages
            >= MAX_MESSAGES_BEFORE_SUMMARY
            and not summary
        ):

            print(
                "Generating chat summary..."
            )

            all_messages = (
                await ChatHistoryService
                .get_recent_messages(
                    chat_id=chat_id,
                    limit=total_messages
                )
            )

            summary_text = (
                rag_service.llm
                .generate_summary(
                    all_messages
                )
            )

            await ChatHistoryService.update_summary(
                chat_id,
                summary_text
            )

            was_summarized = True

            print(
                f"Summary generated: "
                f"{summary_text[:100]}..."
            )

        # ====================================================
        # RETURN
        # ====================================================

        return ChatResponse(
            chat_id=chat_id,
            message=ai_response,
            context_used=context_used,
            was_summarized=was_summarized,
            history_used=len(
                recent_messages
            ),
            has_summary=(
                summary is not None
            )
        )

    except HTTPException:
        raise

    except Exception as e:

        print(
            f"Error in send_message: {e}"
        )

        import traceback
        traceback.print_exc()

        raise HTTPException(
            status_code=(
                status.HTTP_500_INTERNAL_SERVER_ERROR
            ),
            detail=str(e)
        )


# ============================================================
# POST /prompt-public
# PUBLIC USER
# ============================================================

@app_router.post(
    "/prompt-public",
    response_model=ChatResponse,
    status_code=status.HTTP_200_OK
)
async def get_answer_public(
    chat_id: str = Form(None),
    message: str = Form(None),
    file: UploadFile = File(None)
):

    try:

        # ====================================================
        # VALIDATION
        # ====================================================

        if not message and not file:

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "You must provide either "
                    "a message or a file."
                )
            )

        snake_name = None
        metadata = {}
        relative_path = None
        user_message_content = message or ""

        # ====================================================
        # STEP 1: IMAGE
        # ====================================================

        if file:

            print(
                "📸 Processing uploaded image..."
            )

            file_bytes = await file.read()

            detection_result = (
                await image_service.detect_image(
                    file_bytes
                )
            )

            snake_name = (
                detection_result[
                    "predicted_class"
                ]
            )

            probability = (
                detection_result[
                    "probability"
                ]
            )

            metadata[
                "snake_detected"
            ] = snake_name

            metadata[
                "probability"
            ] = probability

            print(
                f"Detected snake: "
                f"{snake_name} "
                f"(confidence: "
                f"{probability:.2%})"
            )

            (
                unique_filename,
                relative_path
            ) = await save_uploaded_snake_image(
                file_bytes=file_bytes,
                original_filename=file.filename,
                snake_name=snake_name,
                probability=probability
            )

            if not message:

                user_message_content = (
                    f"[Uploaded image of "
                    f"{snake_name}]"
                )

        # ====================================================
        # STEP 2: CREATE / VERIFY PUBLIC CHAT
        # ====================================================

        if not chat_id:

            title = (
                message
                if message
                else (
                    f"Chat về {snake_name}"
                    if snake_name
                    else "New Chat"
                )
            )

            chat_id = (
                await ChatHistoryService
                .create_new_chat_public_history(
                    title=title
                )
            )

            print(
                f"Created public chat: "
                f"{chat_id}"
            )

        else:

            existing_chat = (
                await ChatHistoryService
                .get_chat_public_history(
                    chat_id
                )
            )

            if not existing_chat:

                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Chat not found"
                )

        # ====================================================
        # STEP 3: SAVE USER MESSAGE
        # ====================================================

        success = (
            await ChatHistoryService
            .add_message_public(
                chat_id=chat_id,
                role="human",
                content=user_message_content,
                file_name=relative_path,
                metadata=metadata
            )
        )

        if not success:

            raise HTTPException(
                status_code=(
                    status.HTTP_500_INTERNAL_SERVER_ERROR
                ),
                detail="Failed to save user message"
            )

        # ====================================================
        # STEP 4: HISTORY
        # ====================================================

        recent_messages = (
            await ChatHistoryService
            .get_recent_messages_public(
                chat_id=chat_id,
                limit=RECENT_MESSAGES_COUNT
            )
        )

        summary = (
            await ChatHistoryService
            .get_chat_public_summary(
                chat_id
            )
        )

        # ====================================================
        # STEP 5: RAG
        # ====================================================

        if snake_name:

            rag_result = (
                rag_service.query_with_image(
                    snake_name=snake_name,
                    user_question=message,
                    top_k=RagConfig.TOP_K_RESULTS,
                    chat_history=recent_messages,
                    summary=summary
                )
            )

        else:

            rag_result = (
                rag_service.query(
                    question=message,
                    top_k=RagConfig.TOP_K_RESULTS,
                    chat_history=recent_messages,
                    summary=summary
                )
            )

        if "error" in rag_result:

            raise HTTPException(
                status_code=(
                    status.HTTP_500_INTERNAL_SERVER_ERROR
                ),
                detail=(
                    f"RAG query failed: "
                    f"{rag_result['error']}"
                )
            )

        ai_response = (
            rag_result["response"]
        )

        context_used = (
            rag_result.get(
                "num_context_chunks",
                0
            )
        )

        # ====================================================
        # STEP 6: SAVE AI RESPONSE
        # ====================================================

        ai_metadata = {

            "context_chunks_used":
                context_used,

            "reranking_used":
                rag_result.get(
                    "rerank_info",
                    {}
                ).get(
                    "reranking_used",
                    False
                )
        }

        success = (
            await ChatHistoryService
            .add_message_public(
                chat_id=chat_id,
                role="ai",
                content=ai_response,
                metadata=ai_metadata
            )
        )

        if not success:

            raise HTTPException(
                status_code=(
                    status.HTTP_500_INTERNAL_SERVER_ERROR
                ),
                detail="Failed to save AI response"
            )

        # ====================================================
        # STEP 7: SUMMARY
        # ====================================================

        was_summarized = False

        total_messages = (
            await ChatHistoryService
            .get_message_count_public(
                chat_id
            )
        )

        if (
            total_messages
            >= MAX_MESSAGES_BEFORE_SUMMARY
            and not summary
        ):

            all_messages = (
                await ChatHistoryService
                .get_recent_messages_public(
                    chat_id=chat_id,
                    limit=total_messages
                )
            )

            summary_text = (
                rag_service.llm
                .generate_summary(
                    all_messages
                )
            )

            await ChatHistoryService.update_summary_public(
                chat_id,
                summary_text
            )

            was_summarized = True

        # ====================================================
        # RETURN
        # ====================================================

        return ChatResponse(
            chat_id=chat_id,
            message=ai_response,
            context_used=context_used,
            was_summarized=was_summarized,
            history_used=len(
                recent_messages
            ),
            has_summary=(
                summary is not None
            )
        )

    except HTTPException:
        raise

    except Exception as e:

        print(
            f"Error in public prompt: {e}"
        )

        import traceback
        traceback.print_exc()

        raise HTTPException(
            status_code=(
                status.HTTP_500_INTERNAL_SERVER_ERROR
            ),
            detail=str(e)
        )


# ============================================================
# POST /follow-up
# AUTHENTICATED USER
# ============================================================

@app_router.post(
    "/follow-up"
)
async def follow_up_question(
    current_user: Annotated[
        dict,
        Depends(UserService.get_current_user)
    ],
    chat_id: str = Form(...),
    species: str = Form(...),
    question: str = Form(...)
):

    try:

        # ====================================================
        # VALIDATION
        # ====================================================

        if not species.strip():

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Species is required."
            )

        if not question.strip():

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Question is required."
            )

        user_id = current_user["_id"]

        print("=" * 70)
        print("FOLLOW-UP QUESTION")
        print("=" * 70)
        print(f"User    : {user_id}")
        print(f"Chat ID : {chat_id}")
        print(f"Species : {species}")
        print(f"Question: {question}")

        # ====================================================
        # STEP 1: VERIFY CHAT
        # ====================================================

        existing_chat = (
            await ChatHistoryService
            .get_chat_history(
                chat_id
            )
        )

        if not existing_chat:

            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chat not found."
            )

        # ====================================================
        # STEP 2: SAVE USER QUESTION
        # ====================================================

        success = (
            await ChatHistoryService.add_message(
                chat_id=chat_id,
                role="human",
                content=question,
                metadata={
                    "follow_up": True,
                    "species": species
                }
            )
        )

        if not success:

            raise HTTPException(
                status_code=(
                    status.HTTP_500_INTERNAL_SERVER_ERROR
                ),
                detail=(
                    "Failed to save "
                    "follow-up question."
                )
            )

        # ====================================================
        # STEP 3: GET HISTORY
        # ====================================================

        recent_messages = (
            await ChatHistoryService
            .get_recent_messages(
                chat_id=chat_id,
                limit=RECENT_MESSAGES_COUNT
            )
        )

        summary = (
            await ChatHistoryService
            .get_chat_summary(
                chat_id
            )
        )

        # ====================================================
        # STEP 4: QUERY RAG AGAIN
        # ====================================================

        print(
            "Querying RAG for follow-up..."
        )

        rag_result = (
            rag_service.query_with_image(
                snake_name=species,
                user_question=question,
                top_k=RagConfig.TOP_K_RESULTS,
                chat_history=recent_messages,
                summary=summary
            )
        )

        if "error" in rag_result:

            raise HTTPException(
                status_code=(
                    status.HTTP_500_INTERNAL_SERVER_ERROR
                ),
                detail=(
                    f"RAG query failed: "
                    f"{rag_result['error']}"
                )
            )

        # ====================================================
        # STEP 5: GEMINI RESPONSE
        # ====================================================

        ai_response = (
            rag_result["response"]
        )

        context_used = (
            rag_result.get(
                "num_context_chunks",
                0
            )
        )

        print(
            f"Follow-up response generated "
            f"(used {context_used} chunks)"
        )

        # ====================================================
        # STEP 6: SAVE AI RESPONSE
        # ====================================================

        success = (
            await ChatHistoryService.add_message(
                chat_id=chat_id,
                role="ai",
                content=ai_response,
                metadata={
                    "follow_up": True,
                    "species": species,
                    "context_chunks_used":
                        context_used,
                    "reranking_used":
                        rag_result.get(
                            "rerank_info",
                            {}
                        ).get(
                            "reranking_used",
                            False
                        )
                }
            )
        )

        if not success:

            raise HTTPException(
                status_code=(
                    status.HTTP_500_INTERNAL_SERVER_ERROR
                ),
                detail=(
                    "Failed to save "
                    "AI follow-up response."
                )
            )

        # ====================================================
        # RETURN
        # ====================================================

        return {
            "chat_id": chat_id,
            "species": species,
            "question": question,
            "message": ai_response,
            "context_used": context_used
        }

    except HTTPException:
        raise

    except Exception as e:

        print(
            f"Error in follow-up: {e}"
        )

        import traceback
        traceback.print_exc()

        raise HTTPException(
            status_code=(
                status.HTTP_500_INTERNAL_SERVER_ERROR
            ),
            detail=str(e)
        )


# ============================================================
# POST /follow-up-public
# PUBLIC USER
# ============================================================

@app_router.post(
    "/follow-up-public"
)
async def follow_up_public(
    chat_id: str = Form(...),
    species: str = Form(...),
    question: str = Form(...)
):

    try:

        # ====================================================
        # VALIDATION
        # ====================================================

        if not species.strip():

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Species is required."
            )

        if not question.strip():

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Question is required."
            )

        print("=" * 70)
        print("FOLLOW-UP QUESTION - PUBLIC")
        print("=" * 70)
        print(f"Chat ID : {chat_id}")
        print(f"Species : {species}")
        print(f"Question: {question}")

        # ====================================================
        # STEP 1: VERIFY PUBLIC CHAT
        # ====================================================

        existing_chat = (
            await ChatHistoryService
            .get_chat_public_history(
                chat_id
            )
        )

        if not existing_chat:

            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chat not found."
            )

        # ====================================================
        # STEP 2: SAVE USER QUESTION
        # ====================================================

        success = (
            await ChatHistoryService
            .add_message_public(
                chat_id=chat_id,
                role="human",
                content=question,
                metadata={
                    "follow_up": True,
                    "species": species
                }
            )
        )

        if not success:

            raise HTTPException(
                status_code=(
                    status.HTTP_500_INTERNAL_SERVER_ERROR
                ),
                detail=(
                    "Failed to save "
                    "follow-up question."
                )
            )

        # ====================================================
        # STEP 3: GET HISTORY
        # ====================================================

        recent_messages = (
            await ChatHistoryService
            .get_recent_messages_public(
                chat_id=chat_id,
                limit=RECENT_MESSAGES_COUNT
            )
        )

        summary = (
            await ChatHistoryService
            .get_chat_public_summary(
                chat_id
            )
        )

        # ====================================================
        # STEP 4: QUERY RAG AGAIN
        # ====================================================

        print(
            "Querying RAG for follow-up..."
        )

        rag_result = (
            rag_service.query_with_image(
                snake_name=species,
                user_question=question,
                top_k=RagConfig.TOP_K_RESULTS,
                chat_history=recent_messages,
                summary=summary
            )
        )

        if "error" in rag_result:

            raise HTTPException(
                status_code=(
                    status.HTTP_500_INTERNAL_SERVER_ERROR
                ),
                detail=(
                    f"RAG query failed: "
                    f"{rag_result['error']}"
                )
            )

        # ====================================================
        # STEP 5: GEMINI RESPONSE
        # ====================================================

        ai_response = (
            rag_result["response"]
        )

        context_used = (
            rag_result.get(
                "num_context_chunks",
                0
            )
        )

        print(
            f"Follow-up response generated "
            f"(used {context_used} chunks)"
        )

        # ====================================================
        # STEP 6: SAVE AI RESPONSE
        # ====================================================

        success = (
            await ChatHistoryService
            .add_message_public(
                chat_id=chat_id,
                role="ai",
                content=ai_response,
                metadata={
                    "follow_up": True,
                    "species": species,
                    "context_chunks_used":
                        context_used,
                    "reranking_used":
                        rag_result.get(
                            "rerank_info",
                            {}
                        ).get(
                            "reranking_used",
                            False
                        )
                }
            )
        )

        if not success:

            raise HTTPException(
                status_code=(
                    status.HTTP_500_INTERNAL_SERVER_ERROR
                ),
                detail=(
                    "Failed to save "
                    "AI follow-up response."
                )
            )

        # ====================================================
        # STEP 7: SUMMARY
        # ====================================================

        total_messages = (
            await ChatHistoryService
            .get_message_count_public(
                chat_id
            )
        )

        if (
            total_messages
            >= MAX_MESSAGES_BEFORE_SUMMARY
            and not summary
        ):

            all_messages = (
                await ChatHistoryService
                .get_recent_messages_public(
                    chat_id=chat_id,
                    limit=total_messages
                )
            )

            summary_text = (
                rag_service.llm
                .generate_summary(
                    all_messages
                )
            )

            await ChatHistoryService.update_summary_public(
                chat_id,
                summary_text
            )

        # ====================================================
        # RETURN
        # ====================================================

        return {
            "chat_id": chat_id,
            "species": species,
            "question": question,
            "message": ai_response,
            "context_used": context_used
        }

    except HTTPException:
        raise

    except Exception as e:

        print(
            f"Error in public follow-up: {e}"
        )

        import traceback
        traceback.print_exc()

        raise HTTPException(
            status_code=(
                status.HTTP_500_INTERNAL_SERVER_ERROR
            ),
            detail=str(e)
        )


# ============================================================
# DELETE CHAT
# ============================================================

@app_router.delete(
    "/{chat_id}"
)
async def delete_chat_history(
    chat_id: str,
    current_user: Annotated[
        dict,
        Depends(UserService.get_current_user)
    ]
):

    try:

        user_id = current_user["_id"]

        result = (
            await ChatHistoryService
            .delete_chat_history(
                user_id,
                chat_id
            )
        )

        if not result:

            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=(
                    "Chat history not found "
                    "or not belong to user."
                )
            )

        return {
            "message":
                "Chat history deleted successfully."
        }

    except HTTPException:
        raise

    except Exception as e:

        print(
            f"Error deleting chat: {e}"
        )

        raise HTTPException(
            status_code=(
                status.HTTP_500_INTERNAL_SERVER_ERROR
            ),
            detail="Internal server error"
        )


# ============================================================
# RENAME CHAT
# ============================================================

@app_router.put(
    "/rename/{chat_id}"
)
async def rename_chat_history(
    chat_id: str,
    newName: RenameChatRequest,
    current_user: Annotated[
        dict,
        Depends(UserService.get_current_user)
    ],
):

    try:

        new_name = (
            newName.dict()["newName"]
        )

        user_id = current_user["_id"]

        result = (
            await ChatHistoryService
            .rename_chat_history(
                user_id,
                chat_id,
                new_name
            )
        )

        if not result:

            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=(
                    "Chat history not found "
                    "or does not belong "
                    "to the current user."
                )
            )

        return {
            "message":
                "Chat history renamed successfully."
        }

    except HTTPException:
        raise

    except Exception as e:

        print(
            f"Error renaming chat: {e}"
        )

        raise HTTPException(
            status_code=(
                status.HTTP_500_INTERNAL_SERVER_ERROR
            ),
            detail="Internal server error"
        )

