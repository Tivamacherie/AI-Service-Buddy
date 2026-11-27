import os
import uuid

from flask import Blueprint, jsonify, request

from rag.generator import (
    consume_last_call_meta,
    detect_question_language,
    generate_answer,
    get_ai_limit_status,
    resolve_response_language,
)
from rag.retriever import retrieve_context
from storage.qa_store import (
    clear_chat_history,
    delete_chat_session,
    get_answer_sources,
    get_best_similar_answer,
    get_daily_searches,
    get_daily_usage,
    get_dashboard_stats,
    get_hourly_usage,
    get_llm_usage_summary,
    get_recent_turns,
    get_similar_qa,
    get_top_search_sources,
    get_top_searches,
    record_llm_usage,
    save_chat_turn,
)

chat_bp = Blueprint("chat", __name__)
USE_MANUAL_CONTEXT = os.getenv("USE_MANUAL_CONTEXT", "false").strip().lower() == "true"
FAST_REUSE_MIN_SCORE = float(os.getenv("FAST_REUSE_MIN_SCORE", "0.96"))
ENABLE_FAST_REUSE = os.getenv("ENABLE_FAST_REUSE", "false").strip().lower() == "true"


def _normalize_top_k(value: object, default: int = 3) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return min(max(parsed, 1), 10)


def _normalize_limit(value: object, default: int = 5) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return min(max(parsed, 1), 10)


def _normalize_source_limit(value: object, default: int = 20) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return min(max(parsed, 1), 50)


def _is_answer_language_compatible(answer: str, question: str, response_mode: str) -> bool:
    ans_lang = detect_question_language(answer)
    if response_mode == "th":
        return ans_lang == "th"
    if response_mode == "en":
        return ans_lang != "th"
    q_lang = detect_question_language(question)
    if q_lang == "neutral":
        return True
    return ans_lang == q_lang


@chat_bp.post("/ask")
def ask():
    payload = request.get_json(silent=True) or {}
    question = (payload.get("question") or "").strip()
    session_id = (payload.get("session_id") or "").strip() or str(uuid.uuid4())
    top_k = _normalize_top_k(payload.get("top_k"), default=3)
    force_fresh = bool(payload.get("force_fresh", False))
    language = (payload.get("language") or "auto").strip().lower()
    if language not in {"th", "en", "auto"}:
        language = "auto"

    if not question:
        return jsonify({"error": "question is required"}), 400

    if USE_MANUAL_CONTEXT:
        context_chunks = retrieve_context(question=question, top_k=top_k)
    else:
        context_chunks = []

    conversation_history = get_recent_turns(session_id=session_id, limit=8)
    similar_qa = get_similar_qa(question=question, limit=3)
    response_mode = resolve_response_language(question=question, preferred_language=language)

    source = "cloud-llm"
    if not force_fresh and ENABLE_FAST_REUSE:
        candidate_best = get_best_similar_answer(question=question, min_score=FAST_REUSE_MIN_SCORE)
        if candidate_best and _is_answer_language_compatible(
            candidate_best.get("answer") or "",
            question=question,
            response_mode=response_mode,
        ):
            best = candidate_best
        else:
            best = None
    else:
        best = None

    if best and (best.get("answer") or "").strip():
        answer = (best.get("answer") or "").strip()
        source = "memory-reuse"
    else:
        answer = generate_answer(
            question=question,
            context_chunks=context_chunks,
            conversation_history=conversation_history,
            similar_qa=similar_qa,
            language=language,
        )
        call_meta = consume_last_call_meta()
        if call_meta:
            record_llm_usage(
                session_id=session_id,
                model=str(call_meta.get("model") or ""),
                prompt_tokens=int(call_meta.get("prompt_tokens") or 0),
                completion_tokens=int(call_meta.get("completion_tokens") or 0),
                total_tokens=int(call_meta.get("total_tokens") or 0),
                status=str(call_meta.get("status") or "ok"),
                http_status=int(call_meta.get("http_status") or 0),
            )
        if (
            best
            and (best.get("answer") or "").strip()
            and (
                answer.startswith("เรียก Cloud LLM ไม่สำเร็จ")
                or answer.startswith("เชื่อมต่อ Cloud LLM ไม่สำเร็จ")
                or answer.startswith("เกิดข้อผิดพลาดระหว่างเรียก Cloud LLM")
                or answer.startswith("Cloud LLM request failed")
                or answer.startswith("Failed to connect to Cloud LLM")
                or answer.startswith("An error occurred while calling Cloud LLM")
            )
        ):
            answer = (best.get("answer") or "").strip()
            source = "memory-reuse-fallback"

    save_chat_turn(
        session_id=session_id,
        question=question,
        answer=answer,
        source=source,
    )

    return jsonify(
        {
            "session_id": session_id,
            "question": question,
            "answer": answer,
            "sources": context_chunks,
            "source": source,
            "top_k": top_k,
            "memory_turns": len(conversation_history),
        }
    )


@chat_bp.get("/history/<session_id>")
def history(session_id: str):
    turns = get_recent_turns(session_id=session_id, limit=30)
    return jsonify({"session_id": session_id, "turns": turns})


@chat_bp.delete("/history/<session_id>")
def delete_history(session_id: str):
    deleted = delete_chat_session(session_id=session_id)
    return jsonify({"session_id": session_id, "deleted": deleted})


@chat_bp.delete("/history")
def clear_history():
    deleted = clear_chat_history()
    return jsonify({"deleted": deleted})


@chat_bp.get("/top-searches")
def top_searches():
    limit = _normalize_limit(request.args.get("limit"), default=5)
    items = get_top_searches(limit=limit)
    return jsonify({"items": items, "limit": limit})


@chat_bp.get("/top-searches/sources")
def top_search_sources():
    keyword = (request.args.get("keyword") or "").strip()
    if not keyword:
        return jsonify({"error": "keyword is required"}), 400

    limit = _normalize_source_limit(request.args.get("limit"), default=20)
    sessions = get_top_search_sources(keyword=keyword, limit=limit)
    return jsonify({"keyword": keyword, "sessions": sessions, "limit": limit})


@chat_bp.get("/dashboard/stats")
def dashboard_stats():
    stats = get_dashboard_stats()
    return jsonify(stats)


@chat_bp.get("/dashboard/daily-usage")
def dashboard_daily_usage():
    days = _normalize_limit(request.args.get("days"), default=7)
    data = get_daily_usage(days=days)
    return jsonify({"days": days, "data": data})


@chat_bp.get("/dashboard/daily-searches")
def dashboard_daily_searches():
    days = _normalize_limit(request.args.get("days"), default=7)
    data = get_daily_searches(days=days)
    return jsonify({"days": days, "data": data})


@chat_bp.get("/dashboard/hourly-usage")
def dashboard_hourly_usage():
    days = _normalize_limit(request.args.get("days"), default=7)
    data = get_hourly_usage(days=days)
    return jsonify({"days": days, "data": data})


@chat_bp.get("/dashboard/top-searches")
def dashboard_top_searches():
    limit = _normalize_limit(request.args.get("limit"), default=5)
    items = get_top_searches(limit=limit)
    return jsonify({"items": items, "limit": limit})


@chat_bp.get("/dashboard/answer-sources")
def dashboard_answer_sources():
    sources = get_answer_sources()
    return jsonify(sources)


@chat_bp.get("/ai-status")
def ai_status():
    force_refresh = request.args.get("refresh", "").strip().lower() in {"1", "true", "yes"}
    usage_summary = get_llm_usage_summary()
    status_payload = get_ai_limit_status(usage_summary=usage_summary, force_refresh=force_refresh)
    return jsonify(status_payload)
