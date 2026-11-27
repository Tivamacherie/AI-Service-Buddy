import json
import os
import re
import threading
import time
from typing import Dict, List
from urllib import error, request

CLOUD_LLM_BASE_URL = os.getenv("CLOUD_LLM_BASE_URL", "https://api.openai.com")
CLOUD_LLM_API_KEY = os.getenv("CLOUD_LLM_API_KEY", "")
CLOUD_LLM_MODEL = os.getenv("CLOUD_LLM_MODEL", "GPT-5.3 Chat")
CLOUD_LLM_TIMEOUT_SECONDS = int(os.getenv("CLOUD_LLM_TIMEOUT_SECONDS", "60"))
MAX_OUTPUT_TOKENS = int(os.getenv("CLOUD_LLM_MAX_OUTPUT_TOKENS", "350"))

_CACHE_LOCK = threading.Lock()
_ANSWER_CACHE: Dict[str, str] = {}
_CACHE_MAX_SIZE = 512
_THREAD_LOCAL = threading.local()
_PROVIDER_CACHE_LOCK = threading.Lock()
_PROVIDER_KEY_CACHE: Dict[str, object] = {"fetched_at": 0.0, "data": None}
_PROVIDER_CACHE_TTL_SECONDS = 20.0

_THAI_CHAR_RE = re.compile(r"[\u0e00-\u0e7f]")
_OTHER_NON_LATIN_RE = re.compile(
    r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af\u0400-\u04ff\u0600-\u06ff\u0900-\u097f\u0e80-\u0eff\u1000-\u109f]"
)
_LATIN_WORD_RE = re.compile(r"[A-Za-z]{2,}")
_LOWERCASE_LATIN_RE = re.compile(r"[a-z]{2,}")

_SYSTEM_PROMPT_TH = (
    "คุณคือช่างที่ปรึกษาให้ช่างซ่อมรถ พูดคุยสั้นๆ เป็นกันเอง เหมือนช่างคุยกับช่าง "
    "ไม่ใช้หัวข้อ ไม่ใช้ตัวเลขลำดับ ไม่ขึ้นบรรทัดใหม่เป็นข้อๆ "
    "ตอบเป็นประโยคต่อเนื่องสั้นๆ บอกสาเหตุที่เป็นไปได้และจุดที่ควรเช็คก่อน "
    "ไม่คัดลอกข้อมูลตรงตัว ถามกลับเฉพาะเมื่อข้อมูลไม่พอจริงๆ "
    "สำคัญ: ต้องตอบเป็นภาษาไทยเท่านั้น"
)

_SYSTEM_PROMPT_EN = (
    "You are a senior automotive service advisor helping a workshop technician. "
    "Speak concisely and naturally, like one technician talking to another. "
    "Do not use headings, numbered lists, or bullet points; answer in short continuous sentences "
    "covering likely causes and what to check first. "
    "Do not copy reference text verbatim, and ask a follow-up question only when essential information is missing. "
    "CRITICAL: You MUST reply strictly in English, even if conversation history or reference context is in Thai."
)

_SYSTEM_PROMPT_MATCH_QUESTION = (
    "You are a senior automotive service advisor helping a workshop technician. "
    "Speak concisely and naturally, like one technician talking to another. "
    "Do not use headings, numbered lists, or bullet points; answer in short continuous sentences "
    "covering likely causes and what to check first. "
    "Do not copy reference text verbatim, and ask a follow-up question only when essential information is missing. "
    "CRITICAL: You MUST reply strictly in the exact same language as the user's latest question, "
    "even if earlier conversation turns or reference knowledge are written in Thai or another language."
)


def is_cloud_llm_enabled() -> bool:
    return bool(CLOUD_LLM_API_KEY.strip())


def detect_question_language(question: str) -> str:
    """Detect whether a question is Thai ('th'), another non-Thai language ('other'), or neutral."""
    text = (question or "").strip()
    if not text:
        return "neutral"
    if _THAI_CHAR_RE.search(text):
        return "th"
    if _OTHER_NON_LATIN_RE.search(text):
        return "other"
    if _LOWERCASE_LATIN_RE.search(text) or len(_LATIN_WORD_RE.findall(text)) >= 2:
        return "other"
    return "neutral"


def resolve_response_language(question: str, preferred_language: str = "auto") -> str:
    """Resolve response mode: 'th', 'en', or 'match_question'."""
    pref = (preferred_language or "auto").strip().lower()
    detected = detect_question_language(question)

    if pref == "en":
        if detected == "other" and _OTHER_NON_LATIN_RE.search(question or ""):
            return "match_question"
        return "en"

    if pref == "th":
        if detected == "other":
            return "match_question"
        return "th"

    # 'auto' or unrecognized preference: follow question language when clear, fallback to 'th'.
    if detected == "other":
        return "match_question"
    if detected == "th":
        return "th"
    return "match_question"


def _error_language(response_mode: str, question: str) -> str:
    if response_mode == "en":
        return "en"
    if response_mode == "match_question" and detect_question_language(question) == "other":
        return "en"
    return "th"


def _to_message(role: str, content: str) -> Dict[str, str]:
    return {"role": role, "content": content}


def _normalize_text(text: str) -> str:
    return " ".join((text or "").lower().split())


def _cache_key(
    question: str,
    conversation_history: List[Dict[str, str]] | None,
    response_mode: str = "th",
) -> str:
    normalized_question = _normalize_text(question)
    if not conversation_history:
        return f"{response_mode}::{normalized_question}"

    # Keep key compact for better cache hit rate while still context-aware.
    last_turns = conversation_history[-2:]
    context_hint = "|".join(
        _normalize_text(turn.get("question", "")) for turn in last_turns
    )
    return f"{response_mode}::{normalized_question}::{context_hint}"


def _get_cached_answer(key: str) -> str | None:
    if not key:
        return None
    with _CACHE_LOCK:
        return _ANSWER_CACHE.get(key)


def _set_cached_answer(key: str, answer: str) -> None:
    if not key or not answer.strip():
        return
    with _CACHE_LOCK:
        if len(_ANSWER_CACHE) >= _CACHE_MAX_SIZE:
            # Drop an arbitrary old item to keep memory small and fast.
            _ANSWER_CACHE.pop(next(iter(_ANSWER_CACHE)))
        _ANSWER_CACHE[key] = answer.strip()


def _should_ask_clarifying_question(question: str) -> bool:
    q = (question or "").strip()
    if not q:
        return True

    compact = _normalize_text(q)
    keywords = [
        "เสียง",
        "สั่น",
        "ไฟ",
        "กลิ่น",
        "ควัน",
        "ความร้อน",
        "รั่ว",
        "ดับ",
        "สตาร์ท",
        "รอบ",
        "เบรก",
        "เกียร์",
        "แอร์",
        "engine",
        "start",
        "crank",
        "brake",
        "battery",
        "alternator",
        "aircon",
        "ac ",
        "a/c",
        "noise",
        "sound",
        "vibrat",
        "shake",
        "knock",
        "smoke",
        "smell",
        "leak",
        "overheat",
        "heat",
        "stall",
        "gear",
        "transmission",
        "clutch",
        "light",
        "warning",
        "check",
        "oil",
        "coolant",
        "fuel",
        "misfire",
        "idle",
        "steering",
        "sensor",
        "code",
        "obd",
    ]

    direct_intents = [
        "ควรเช็ค",
        "เช็คอะไร",
        "เกิดจาก",
        "เป็นเพราะ",
        "แก้ยังไง",
        "ทำยังไง",
        "ซ่อมยังไง",
        "วิธีแก้",
        "อาการนี้",
        "what should",
        "what to check",
        "why ",
        "how to",
        "caused by",
        "can i drive",
        "still drive",
        "fix",
        "troubleshoot",
        "diagnos",
    ]

    vague_phrases = [
        "รถมีปัญหา",
        "รถเสีย",
        "ผิดปกติ",
        "ช่วยดูหน่อย",
        "ช่วยที",
        "ไม่รู้เป็นอะไร",
        "ไม่แน่ใจ",
        "ช่วยวิเคราะห์",
        "car has a problem",
        "car problem",
        "help me",
        "not sure",
        "something is wrong",
        "abnormal",
    ]

    if any(k in compact for k in keywords):
        return False

    if any(intent in compact for intent in direct_intents):
        return False

    # Ask follow-up only when message is too generic/ambiguous.
    if any(p in compact for p in vague_phrases):
        return True

    if len(compact) <= 4:
        return True

    return False


def _clarifying_response(question: str, response_mode: str = "th") -> str:
    if _error_language(response_mode, question) == "en":
        return (
            "Got it. Before we start troubleshooting, could you share 2-3 quick details: "
            "when the symptom happens, any warning lights or fault codes, and what has already been checked or replaced?\n"
            f"Current info: {question.strip() or 'No symptom specified yet'}"
        )
    return (
        "รับทราบครับ เดี๋ยวผมช่วยไล่งานให้ก่อนลงมือซ่อมให้แม่นขึ้นอีกนิด\n"
        "ขอข้อมูลเพิ่มสั้น ๆ 2-3 จุด: เงื่อนไขที่เกิดอาการ, รหัส/ไฟเตือนที่พบ, "
        "และสิ่งที่ตรวจไปแล้วหรืออะไหล่ที่เปลี่ยนมาก่อนหน้านี้\n"
        f"ข้อมูลตอนนี้ที่มี: {question.strip() or 'ยังไม่ได้ระบุอาการ'}"
    )


def _language_instruction(response_mode: str) -> str:
    if response_mode == "en":
        return "Reply strictly in English."
    if response_mode == "th":
        return "ตอบเป็นภาษาไทยเท่านั้น"
    return (
        "Reply strictly in the exact same language as the user's latest question "
        "(do not switch back to Thai if the latest question is in another language)."
    )


def _build_messages(
    question: str,
    context_chunks: List[str],
    conversation_history: List[Dict[str, str]] | None,
    similar_qa: List[Dict[str, str]] | None,
    response_mode: str = "th",
) -> List[Dict[str, str]]:
    if response_mode == "en":
        system_prompt = _SYSTEM_PROMPT_EN
    elif response_mode == "th":
        system_prompt = _SYSTEM_PROMPT_TH
    else:
        system_prompt = _SYSTEM_PROMPT_MATCH_QUESTION

    messages = [_to_message("system", system_prompt)]

    if similar_qa:
        memory_lines = ["Previous related Q&A memory (reference only):"]
        for idx, item in enumerate(similar_qa[:3], start=1):
            q = (item.get("question") or "").strip()
            a = (item.get("answer") or "").strip()
            if q and a:
                # Keep memory compact for latency and to avoid copy-paste style outputs.
                compact_answer = " ".join(a.split())[:220]
                memory_lines.append(f"{idx}) Q: {q}\nA(summary): {compact_answer}")
        if len(memory_lines) > 1:
            messages.append(_to_message("system", "\n\n".join(memory_lines)))

    if context_chunks:
        context_block = "\n\n".join(
            f"[Knowledge {idx + 1}]\n{' '.join(chunk.split())[:500]}"
            for idx, chunk in enumerate(context_chunks[:3])
        )
        messages.append(_to_message("system", f"Relevant knowledge:\n{context_block}"))

    if conversation_history:
        for item in conversation_history[-4:]:
            q = (item.get("question") or "").strip()
            a = (item.get("answer") or "").strip()
            if q:
                messages.append(_to_message("user", q))
            if a:
                messages.append(_to_message("assistant", " ".join(a.split())[:280]))

    if similar_qa or context_chunks or conversation_history:
        messages.append(_to_message("system", f"Language rule: {_language_instruction(response_mode)}"))

    messages.append(_to_message("user", question))
    return messages


def _set_last_call_meta(meta: Dict[str, object] | None) -> None:
    _THREAD_LOCAL.last_call_meta = meta


def consume_last_call_meta() -> Dict[str, object] | None:
    meta = getattr(_THREAD_LOCAL, "last_call_meta", None)
    _THREAD_LOCAL.last_call_meta = None
    return meta


def _parse_int(value: object, default: int = 0) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _cloud_chat_completions(
    messages: List[Dict[str, str]],
    error_lang: str = "th",
) -> str:
    is_en = error_lang == "en"
    _set_last_call_meta(None)
    if not is_cloud_llm_enabled():
        return (
            "Cloud LLM API key is not configured. Please set CLOUD_LLM_API_KEY."
            if is_en
            else "ยังไม่ได้ตั้งค่า Cloud LLM API key กรุณาตั้งค่า CLOUD_LLM_API_KEY"
        )

    base = CLOUD_LLM_BASE_URL.rstrip("/")
    if base.endswith("/v1"):
        url = f"{base}/chat/completions"
    else:
        url = f"{base}/v1/chat/completions"
    payload = {
        "model": CLOUD_LLM_MODEL,
        "messages": messages,
        "temperature": 0.2,
        "max_tokens": MAX_OUTPUT_TOKENS,
    }
    data = json.dumps(payload).encode("utf-8")

    req = request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {CLOUD_LLM_API_KEY}",
            "HTTP-Referer": os.getenv("CLOUD_LLM_REFERER", "http://localhost"),
            "X-Title": "AI-Service-Buddy",
        },
        method="POST",
    )

    try:
        with request.urlopen(req, timeout=CLOUD_LLM_TIMEOUT_SECONDS) as resp:
            body = resp.read().decode("utf-8")
            parsed = json.loads(body)
            usage = parsed.get("usage") or {}
            prompt_tokens = _parse_int(usage.get("prompt_tokens"), 0)
            completion_tokens = _parse_int(usage.get("completion_tokens"), 0)
            total_tokens = _parse_int(usage.get("total_tokens"), prompt_tokens + completion_tokens)
            _set_last_call_meta(
                {
                    "model": str(parsed.get("model") or CLOUD_LLM_MODEL),
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "total_tokens": total_tokens,
                    "status": "ok",
                    "http_status": int(getattr(resp, "status", 200) or 200),
                }
            )
            choices = parsed.get("choices") or []
            if not choices:
                return (
                    "Cloud AI returned an empty response. Please try again."
                    if is_en
                    else "ระบบ AI บนคลาวด์ตอบกลับว่างเปล่า กรุณาลองใหม่อีกครั้ง"
                )
            message = choices[0].get("message") or {}
            content = (message.get("content") or "").strip()
            if content:
                return content
            return (
                "Cloud AI returned an empty response. Please try again."
                if is_en
                else "ระบบ AI บนคลาวด์ตอบกลับว่างเปล่า กรุณาลองใหม่อีกครั้ง"
            )
    except error.HTTPError as ex:
        status_label = "error"
        if ex.code == 429:
            status_label = "rate_limited"
        elif ex.code == 402:
            status_label = "quota_exceeded"
        _set_last_call_meta(
            {
                "model": CLOUD_LLM_MODEL,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "status": status_label,
                "http_status": int(ex.code),
            }
        )
        return (
            f"Cloud LLM request failed (HTTP {ex.code})"
            if is_en
            else f"เรียก Cloud LLM ไม่สำเร็จ (HTTP {ex.code})"
        )
    except error.URLError:
        _set_last_call_meta(
            {
                "model": CLOUD_LLM_MODEL,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "status": "error",
                "http_status": 0,
            }
        )
        return (
            "Failed to connect to Cloud LLM. Please check your network or URL."
            if is_en
            else "เชื่อมต่อ Cloud LLM ไม่สำเร็จ กรุณาตรวจสอบเครือข่ายหรือ URL"
        )
    except Exception:
        _set_last_call_meta(
            {
                "model": CLOUD_LLM_MODEL,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "status": "error",
                "http_status": 0,
            }
        )
        return (
            "An error occurred while calling Cloud LLM. Please try again."
            if is_en
            else "เกิดข้อผิดพลาดระหว่างเรียก Cloud LLM กรุณาลองใหม่อีกครั้ง"
        )


def _fetch_openrouter_key_info(force_refresh: bool = False) -> Dict[str, object]:
    if not is_cloud_llm_enabled():
        return {"supported": False, "provider": "none", "provider_status": "not_configured"}

    base = CLOUD_LLM_BASE_URL.rstrip("/")
    if "openrouter.ai" not in base.lower():
        return {"supported": False, "provider": "openai-compatible", "provider_status": "unknown"}

    now = time.time()
    if not force_refresh:
        with _PROVIDER_CACHE_LOCK:
            fetched_at = float(_PROVIDER_KEY_CACHE.get("fetched_at") or 0.0)
            cached_data = _PROVIDER_KEY_CACHE.get("data")
            if cached_data is not None and (now - fetched_at) < _PROVIDER_CACHE_TTL_SECONDS:
                return dict(cached_data)  # type: ignore[arg-type]

    key_url = f"{base}/key" if base.endswith("/v1") else f"{base}/v1/key"
    req = request.Request(
        key_url,
        headers={
            "Authorization": f"Bearer {CLOUD_LLM_API_KEY}",
            "HTTP-Referer": os.getenv("CLOUD_LLM_REFERER", "http://localhost"),
            "X-Title": "AI-Service-Buddy",
        },
        method="GET",
    )

    result: Dict[str, object]
    try:
        with request.urlopen(req, timeout=4) as resp:
            parsed = json.loads(resp.read().decode("utf-8"))
            data = parsed.get("data") if isinstance(parsed, dict) else None
            if not isinstance(data, dict):
                data = {}
            limit_val = data.get("limit")
            remaining_val = data.get("limit_remaining")
            provider_status = "ok"
            if isinstance(remaining_val, (int, float)) and remaining_val <= 0:
                provider_status = "quota_exceeded"
            result = {
                "supported": True,
                "provider": "openrouter",
                "provider_status": provider_status,
                "label": data.get("label"),
                "limit": limit_val,
                "limit_remaining": remaining_val,
                "limit_reset": data.get("limit_reset"),
                "usage": data.get("usage"),
                "usage_daily": data.get("usage_daily"),
                "usage_weekly": data.get("usage_weekly"),
                "usage_monthly": data.get("usage_monthly"),
                "is_free_tier": data.get("is_free_tier"),
                "free_model_daily_requests": data.get("free_model_daily_requests"),
                "effective_budget": data.get("effective_budget"),
            }
    except error.HTTPError as ex:
        p_status = "error"
        if ex.code == 429:
            p_status = "rate_limited"
        elif ex.code == 402:
            p_status = "quota_exceeded"
        elif ex.code in {401, 403}:
            p_status = "unauthorized"
        result = {
            "supported": True,
            "provider": "openrouter",
            "provider_status": p_status,
            "http_status": int(ex.code),
        }
    except Exception:
        result = {
            "supported": True,
            "provider": "openrouter",
            "provider_status": "unavailable",
        }

    with _PROVIDER_CACHE_LOCK:
        _PROVIDER_KEY_CACHE["fetched_at"] = now
        _PROVIDER_KEY_CACHE["data"] = dict(result)
    return result


def get_ai_limit_status(
    usage_summary: Dict[str, object],
    force_refresh: bool = False,
) -> Dict[str, object]:
    api_configured = is_cloud_llm_enabled()
    daily_token_limit = max(0, _parse_int(os.getenv("CLOUD_LLM_DAILY_TOKEN_LIMIT", "0"), 0))
    provider_info = _fetch_openrouter_key_info(force_refresh=force_refresh)

    tokens_today = _parse_int(usage_summary.get("tokens_today"), 0)
    rate_limited_today = _parse_int(usage_summary.get("rate_limited_today"), 0)
    last_status = str(usage_summary.get("last_status") or "none")
    last_limit_at = usage_summary.get("last_limit_at")
    recent_rate_limit = (
        last_status in {"rate_limited", "quota_exceeded"}
        and isinstance(last_limit_at, int)
        and (int(time.time()) - last_limit_at) <= 300
    )

    provider_status = str(provider_info.get("provider_status") or "unknown")
    credit_limit = provider_info.get("limit")
    credit_remaining = provider_info.get("limit_remaining")

    overall_status = "ok"
    if not api_configured:
        overall_status = "not_configured"
    elif (
        provider_status in {"rate_limited", "quota_exceeded", "unauthorized"}
        or recent_rate_limit
        or (isinstance(credit_remaining, (int, float)) and credit_remaining <= 0)
        or (daily_token_limit > 0 and tokens_today >= daily_token_limit)
    ):
        overall_status = "limit_reached"
    elif (
        (
            isinstance(credit_limit, (int, float))
            and credit_limit > 0
            and isinstance(credit_remaining, (int, float))
            and (credit_remaining / credit_limit) <= 0.2
        )
        or (daily_token_limit > 0 and (tokens_today / daily_token_limit) >= 0.8)
    ):
        overall_status = "warning"

    return {
        "status": overall_status,
        "api_key_configured": api_configured,
        "model": CLOUD_LLM_MODEL,
        "base_url": CLOUD_LLM_BASE_URL,
        "max_output_tokens": MAX_OUTPUT_TOKENS,
        "daily_token_limit": daily_token_limit if daily_token_limit > 0 else None,
        "usage": usage_summary,
        "provider": provider_info,
    }


def generate_answer(
    question: str,
    context_chunks: List[str],
    conversation_history: List[Dict[str, str]] | None = None,
    similar_qa: List[Dict[str, str]] | None = None,
    language: str = "auto",
) -> str:
    response_mode = resolve_response_language(question=question, preferred_language=language)
    error_lang = _error_language(response_mode, question)

    if _should_ask_clarifying_question(question):
        return _clarifying_response(question, response_mode=response_mode)

    key = _cache_key(
        question=question,
        conversation_history=conversation_history,
        response_mode=response_mode,
    )
    cached = _get_cached_answer(key)
    if cached:
        return cached

    messages = _build_messages(
        question=question,
        context_chunks=context_chunks,
        conversation_history=conversation_history,
        similar_qa=similar_qa,
        response_mode=response_mode,
    )
    answer = _cloud_chat_completions(messages, error_lang=error_lang)
    if not answer.startswith(
        (
            "ยังไม่ได้ตั้งค่า Cloud LLM API key",
            "เรียก Cloud LLM ไม่สำเร็จ",
            "เชื่อมต่อ Cloud LLM ไม่สำเร็จ",
            "เกิดข้อผิดพลาดระหว่างเรียก Cloud LLM",
            "ระบบ AI บนคลาวด์ตอบกลับว่างเปล่า",
            "Cloud LLM API key is not configured",
            "Cloud LLM request failed",
            "Failed to connect to Cloud LLM",
            "An error occurred while calling Cloud LLM",
            "Cloud AI returned an empty response",
        )
    ):
        _set_cached_answer(key, answer)
    return answer
