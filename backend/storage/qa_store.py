import os
import re
import sqlite3
import threading
import time
from difflib import SequenceMatcher
from pathlib import Path
from typing import List, Dict

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:  # PostgreSQL is optional for local SQLite development.
    psycopg = None
    dict_row = None

_DB_LOCK = threading.Lock()
_DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
TERM_PATTERN = re.compile(r"[0-9a-zA-Zก-๙]+")
LEADING_NOISE_PATTERN = re.compile(
    r"^(?:อาการ|ปัญหา|เรื่อง|กรณี|ช่วยดู|ช่วยเช็ค|ช่วยวิเคราะห์|รถ|รถยนต์|car|vehicle)\s*",
    re.IGNORECASE,
)
TRAILING_NOISE_PATTERN = re.compile(
    r"(?:\s*(?:ควรเช็คจุดไหนก่อน|ควรเช็คอะไร|ต้องเช็คอะไร|น่าจะเสียที่อะไร|เกิดจากอะไร|เป็นเพราะอะไร|ทำยังไง|ยังไงดี|แก้ยังไง|ซ่อมยังไง|วิธีแก้|ขับต่อได้ไหม|อันตรายไหม|ครับ|ค่ะ|คับ|หน่อย|ที|what should i check.*|what causes.*|how to fix.*|is it safe.*|can i drive.*|please))+\s*[?!.]*$",
    re.IGNORECASE,
)

# Canonical symptom groups: (canonical_th, canonical_en, compiled_patterns)
_CANONICAL_SYMPTOM_GROUPS: tuple[tuple[str, str, tuple[re.Pattern[str], ...]], ...] = (
    (
        "แอร์มีกลิ่น",
        "AC bad smell",
        (
            re.compile(r"(?:แอร์|\ba/?c\b|aircon|air\s*cond).*?(?:กลิ่น|เหม็น|smell|odor)", re.IGNORECASE),
        ),
    ),
    (
        "แอร์ไม่เย็น",
        "AC not cooling",
        (
            re.compile(
                r"(?:แอร์|\ba/?c\b|aircon|air\s*cond).*?(?:ไม่เย็น|ไม่ค่อยเย็น|เย็นไม่ฉ่ำ|มีแต่ลม|ไม่ทำงาน|เสีย|พัง|not\s+cool\w*|not\s+cold|warm|no\s+cold|isn't\s+cool\w*|not\s+work\w*)",
                re.IGNORECASE,
            ),
        ),
    ),
    (
        "สตาร์ทไม่ติด / สตาร์ทยาก",
        "Won't start / Hard start",
        (
            re.compile(
                r"(?:สตาร์[ทต]์(?:ติด)?(?:ไม่ติด|ยาก)|เครื่องไม่ติด|ไม่ติดตอนเช้า|won'?t\s+start|will\s+not\s+start|no\s+start|not\s+starting|hard\s+(?:to\s+)?start|doesn'?t\s+start|does\s+not\s+start|crank\s+no\s+start)",
                re.IGNORECASE,
            ),
        ),
    ),
    (
        "ไฟเครื่องโชว์",
        "Check engine light",
        (
            re.compile(
                r"(?:ไฟเครื่อง(?:ยนต์)?โชว์|ไฟรูปเครื่อง|ไฟเตือนเครื่อง|เตือนเครื่องยนต์|ไฟเอนจิ้น|ไฟเช็คเครื่อง|ไฟ\s*engine\s*โชว์|check\s*engine|engine\s+light|malfunction\s+indicator)",
                re.IGNORECASE,
            ),
        ),
    ),
    (
        "เบรกมีเสียงดัง",
        "Brake noise",
        (
            re.compile(
                r"(?:เบรก.*?(?:เสียงดัง|ดัง)|(?:เสียงดัง|ดัง).*?เบรก|brakes?\s+(?:make\s+)?noise|squeak\w*\s+brake|brake\s+(?:noise|squeal|grind\w*))",
                re.IGNORECASE,
            ),
        ),
    ),
    (
        "เบรกไม่อยู่ / เบรกแข็ง / เบรกค้าง",
        "Brake failure / Stiff brake",
        (
            re.compile(
                r"(?:เบรก(?:ไม่อยู่|ไม่ค่อยอยู่|ค้าง|แข็ง|จม|ทื่อ)|brake\s+fail\w*|(?:stiff|hard|spongy)\s+brake)",
                re.IGNORECASE,
            ),
        ),
    ),
    (
        "รถสั่น / เครื่องสั่น",
        "Car / Engine vibration",
        (
            re.compile(
                r"(?:รถสั่น|เครื่องสั่น|พวงมาลัยสั่น|สั่นตอนออกตัว|สั่นรอบเดินเบา|vibrat\w*|shudder\w*|\bshak(?:e|ing)\b)",
                re.IGNORECASE,
            ),
        ),
    ),
    (
        "เครื่องดับ / ดับกลางทาง",
        "Engine stalling",
        (
            re.compile(
                r"(?:เครื่องดับ|รถดับ|ดับกลางทาง|ดับเอง|ติดๆ\s*ดับๆ|\bstall(?:s|ing|ed)?\b|dies\s+while\s+driving|cuts\s+out)",
                re.IGNORECASE,
            ),
        ),
    ),
    (
        "ความร้อนขึ้น / โอเวอร์ฮีท",
        "Engine overheating",
        (
            re.compile(
                r"(?:ความร้อนขึ้น|เครื่องร้อน|ร้อนจัด|หม้อน้ำเดือด|โอเวอร์ฮีท|overheat\w*|running\s+hot|high\s+temp)",
                re.IGNORECASE,
            ),
        ),
    ),
    (
        "เร่งไม่ขึ้น / รถอืด / เครื่องสะดุด",
        "Loss of power / Misfire",
        (
            re.compile(
                r"(?:เร่งไม่ขึ้น|เหยียบไม่ขึ้น|รถอืด|ไม่มีแรง|เครื่องสะดุด|กระตุก|รอบตก|รอบสวิง|\bmisfir\w*\b|loss\s+of\s+power|sluggish|hesitat\w*|rough\s+idle|rpm\s+drop)",
                re.IGNORECASE,
            ),
        ),
    ),
    (
        "แบตเสื่อม / ไดชาร์จ",
        "Battery / Alternator issue",
        (
            re.compile(
                r"(?:แบต(?:เสื่อม|หมด)|ไฟแบตโชว์|ชาร์จไม่เข้า|ไฟไม่ชาร์จ|ไดชาร์จ|(?:dead|weak)\s+battery|battery\s+(?:dead|drain|light)|alternator|not\s+charging)",
                re.IGNORECASE,
            ),
        ),
    ),
    (
        "ปัญหาเกียร์ / คลัตช์",
        "Transmission / Clutch issue",
        (
            re.compile(
                r"(?:เกียร์(?:ไม่เปลี่ยน|กระตุก|วืด)|เข้าเกียร์(?:ไม่ได้|ยาก)|คลั[ตท]ช์ลื่น|transmission|gear\s+slip|won'?t\s+shift|clutch\s+slip)",
                re.IGNORECASE,
            ),
        ),
    ),
    (
        "น้ำมัน / น้ำรั่ว",
        "Fluid / Oil / Coolant leak",
        (
            re.compile(
                r"(?:น้ำมัน(?:เครื่อง)?(?:รั่ว|หยด)|น้ำ(?:ยาหล่อเย็น)?(?:รั่ว|หยด)|(?:oil|coolant|water|fluid)\s+leak\w*)",
                re.IGNORECASE,
            ),
        ),
    ),
    (
        "ควันผิดปกติ",
        "Abnormal exhaust smoke",
        (
            re.compile(
                r"(?:ควัน(?:ขาว|ดำ|ฟ้า|เยอะ)|(?:white|black|blue|exhaust)\s+smoke)",
                re.IGNORECASE,
            ),
        ),
    ),
    (
        "พวงมาลัยหนัก",
        "Heavy steering",
        (
            re.compile(
                r"(?:พวงมาลัยหนัก|หมุนพวงมาลัยไม่ไป|heavy\s+steering|hard\s+to\s+steer|power\s+steering)",
                re.IGNORECASE,
            ),
        ),
    ),
    (
        "ไฟเตือนหน้าปัดโชว์",
        "Dashboard warning light",
        (
            re.compile(
                r"(?:ไฟโชว์|ไฟเตือน|ไฟ\s*abs|warning\s+light|dashboard\s+light|abs\s+light)",
                re.IGNORECASE,
            ),
        ),
    ),
    (
        "มีเสียงดังผิดปกติ",
        "Abnormal noise",
        (
            re.compile(
                r"(?:เสียงดัง|เสียงหอน|เสียงแปลก|เสียงกึก|เสียงเขก|knocking|rattling|whining|(?:weird|strange)\s+noise)",
                re.IGNORECASE,
            ),
        ),
    ),
)

_CANONICAL_EN_BY_TH = {th: en for th, en, _ in _CANONICAL_SYMPTOM_GROUPS}
KEYWORD_STOPWORDS = {
    "ครับ",
    "ค่ะ",
    "คับ",
    "หน่อย",
    "ที",
    "หน่อยครับ",
    "หน่อยค่ะ",
    "ช่วย",
    "ช่วยดู",
    "ช่วยเช็ค",
    "ช่วยวิเคราะห์",
    "รบกวน",
    "please",
    "help",
    "check",
    "analyze",
    "analysis",
}

# Heuristic symptom vocabulary for Thai automotive troubleshooting queries.
SYMPTOM_HINTS = {
    "สตาร์ทไม่ติด",
    "สตาร์ทยาก",
    "สตาร์ทติดยาก",
    "เครื่องไม่ติด",
    "เครื่องดับ",
    "ดับกลางทาง",
    "ดับเอง",
    "เร่งไม่ขึ้น",
    "อืด",
    "สั่น",
    "กระตุก",
    "เสียงดัง",
    "เสียงหอน",
    "เสียงแปลก",
    "เบรกค้าง",
    "เบรกแข็ง",
    "เบรกไม่อยู่",
    "แอร์ไม่เย็น",
    "แอร์ไม่ทำงาน",
    "แอร์มีกลิ่น",
    "ไฟเครื่องโชว์",
    "ไฟโชว์",
    "เตือนเครื่องยนต์",
    "ความร้อนขึ้น",
    "ร้อนจัด",
    "โอเวอร์ฮีท",
    "น้ำรั่ว",
    "น้ำมันรั่ว",
    "ควันขาว",
    "ควันดำ",
    "ควันฟ้า",
    "แบตเสื่อม",
    "แบตหมด",
    "ชาร์จไม่เข้า",
    "ไดชาร์จ",
    "พวงมาลัยหนัก",
    "พวงมาลัยสั่น",
    "เกียร์ไม่เปลี่ยน",
    "เข้าเกียร์ไม่ได้",
    "คลัตช์ลื่น",
    "รถไม่วิ่ง",
    "ติดๆดับๆ",
    "เครื่องสะดุด",
    "won't start",
    "no start",
    "hard start",
    "check engine",
    "engine light",
    "ac not cold",
    "aircon",
    "overheat",
    "vibration",
    "brake noise",
    "stall",
    "misfire",
}

NON_SYMPTOM_HINTS = {
    "ราคา",
    "โปรโมชั่น",
    "โปรโมชัน",
    "ส่วนลด",
    "ผ่อน",
    "ดาวน์",
    "ไฟแนนซ์",
    "จองรถ",
    "สเปค",
    "รุ่น",
    "สีรถ",
    "ตารางผ่อน",
    "ศูนย์บริการ",
    "เวลาเปิด",
    "เบอร์โทร",
    "ที่อยู่",
    "ประกัน",
    "เอกสาร",
    "ภาษี",
    "พรบ",
}


def _db_path() -> Path:
    configured = os.getenv("QA_DB_PATH", "")
    if configured.strip():
        return Path(configured).expanduser().resolve()
    return Path(__file__).resolve().parent.parent / "db" / "chat_memory.sqlite3"


class _DatabaseConnection:
    def __init__(self) -> None:
        if _DATABASE_URL:
            if psycopg is None or dict_row is None:
                raise RuntimeError("psycopg is required when DATABASE_URL is configured")
            self.backend = "postgres"
            self._connection = psycopg.connect(_DATABASE_URL, row_factory=dict_row)
        else:
            self.backend = "sqlite"
            self._connection = sqlite3.connect(_db_path())

    def execute(self, sql: str, params: tuple = ()):
        if self.backend == "postgres":
            sql = sql.replace("?", "%s")
        return self._connection.execute(sql, params)

    @property
    def row_factory(self):
        return getattr(self._connection, "row_factory", None)

    @row_factory.setter
    def row_factory(self, value) -> None:
        if self.backend == "sqlite":
            self._connection.row_factory = value

    def commit(self) -> None:
        self._connection.commit()

    def close(self) -> None:
        self._connection.close()


def _connect() -> _DatabaseConnection:
    return _DatabaseConnection()


def _using_postgres() -> bool:
    return bool(_DATABASE_URL)


def _day_expression() -> str:
    if _using_postgres():
        return "(TO_TIMESTAMP(created_at) AT TIME ZONE 'UTC')::date"
    return "DATE(created_at, 'unixepoch')"


def _hour_expression() -> str:
    if _using_postgres():
        return "TO_CHAR(TO_TIMESTAMP(created_at) AT TIME ZONE 'UTC', 'HH24')"
    return "STRFTIME('%H', created_at, 'unixepoch')"


def init_db() -> None:
    if not _using_postgres():
        path = _db_path()
        path.parent.mkdir(parents=True, exist_ok=True)

    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(
                f"""
                CREATE TABLE IF NOT EXISTS chat_turns (
                    id {"BIGSERIAL" if _using_postgres() else "INTEGER"} PRIMARY KEY {"" if _using_postgres() else "AUTOINCREMENT"},
                    session_id TEXT NOT NULL,
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    source TEXT NOT NULL DEFAULT 'cloud-llm',
                    created_at INTEGER NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_chat_session_time ON chat_turns(session_id, created_at DESC)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_chat_question ON chat_turns(question)"
            )
            conn.execute(
                f"""
                CREATE TABLE IF NOT EXISTS top_search_events (
                    id {"BIGSERIAL" if _using_postgres() else "INTEGER"} PRIMARY KEY {"" if _using_postgres() else "AUTOINCREMENT"},
                    session_id TEXT NOT NULL,
                    keyword TEXT NOT NULL,
                    keyword_norm TEXT NOT NULL,
                    question TEXT NOT NULL,
                    created_at INTEGER NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_top_search_keyword_time ON top_search_events(keyword_norm, created_at DESC)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_top_search_session_time ON top_search_events(session_id, created_at DESC)"
            )
            conn.execute(
                f"""
                CREATE TABLE IF NOT EXISTS llm_usage_events (
                    id {"BIGSERIAL" if _using_postgres() else "INTEGER"} PRIMARY KEY {"" if _using_postgres() else "AUTOINCREMENT"},
                    session_id TEXT NOT NULL,
                    model TEXT NOT NULL DEFAULT '',
                    prompt_tokens INTEGER NOT NULL DEFAULT 0,
                    completion_tokens INTEGER NOT NULL DEFAULT 0,
                    total_tokens INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'ok',
                    http_status INTEGER NOT NULL DEFAULT 200,
                    created_at INTEGER NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_llm_usage_time ON llm_usage_events(created_at DESC)"
            )
            conn.commit()
        finally:
            conn.close()


def save_chat_turn(session_id: str, question: str, answer: str, source: str = "cloud-llm") -> None:
    sid = session_id.strip()
    q = question.strip()
    a = answer.strip()
    if not sid or not q or not a:
        return

    keyword = _extract_symptom_keyword(q)
    keyword_norm = _normalize_text(keyword)
    created_at = int(time.time())

    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(
                "INSERT INTO chat_turns(session_id, question, answer, source, created_at) VALUES(?, ?, ?, ?, ?)",
                (sid, q, a, source.strip(), created_at),
            )
            if keyword and keyword_norm:
                conn.execute(
                    "INSERT INTO top_search_events(session_id, keyword, keyword_norm, question, created_at) VALUES(?, ?, ?, ?, ?)",
                    (sid, keyword, keyword_norm, q, created_at),
                )
            conn.commit()
        finally:
            conn.close()


def delete_chat_session(session_id: str) -> int:
    sid = session_id.strip()
    if not sid:
        return 0

    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.execute("DELETE FROM chat_turns WHERE session_id = ?", (sid,))
            conn.execute("DELETE FROM top_search_events WHERE session_id = ?", (sid,))
            conn.commit()
            return int(cur.rowcount or 0)
        finally:
            conn.close()


def clear_chat_history() -> int:
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.execute("DELETE FROM chat_turns")
            conn.execute("DELETE FROM top_search_events")
            conn.commit()
            return int(cur.rowcount or 0)
        finally:
            conn.close()


def get_recent_turns(session_id: str, limit: int = 8) -> List[Dict[str, str]]:
    if not session_id.strip():
        return []

    n = max(1, min(limit, 30))
    with _DB_LOCK:
        conn = _connect()
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(
                """
                SELECT question, answer
                FROM chat_turns
                WHERE session_id = ?
                ORDER BY created_at DESC, id DESC
                LIMIT ?
                """,
                (session_id.strip(), n),
            ).fetchall()
        finally:
            conn.close()

    # Return chronological order for prompt building.
    out = [{"question": r["question"], "answer": r["answer"]} for r in rows]
    out.reverse()
    return out


_ERROR_ANSWER_PREFIXES = (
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


def _is_error_answer(answer: str) -> bool:
    text = (answer or "").strip()
    return any(text.startswith(prefix) for prefix in _ERROR_ANSWER_PREFIXES)


def get_similar_qa(question: str, limit: int = 3) -> List[Dict[str, str]]:
    q = question.strip().lower()
    if not q:
        return []

    # Lightweight similarity via SQL LIKE; portable across machines without extra deps.
    token = q[:24]
    n = max(1, min(limit, 5))

    with _DB_LOCK:
        conn = _connect()
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(
                """
                SELECT question, answer
                FROM chat_turns
                WHERE lower(question) LIKE ?
                ORDER BY created_at DESC, id DESC
                LIMIT ?
                """,
                (f"%{token}%", n * 4),
            ).fetchall()
        finally:
            conn.close()

    results: List[Dict[str, str]] = []
    for r in rows:
        if _is_error_answer(r["answer"]):
            continue
        results.append({"question": r["question"], "answer": r["answer"]})
        if len(results) >= n:
            break
    return results


def get_top_searches(limit: int = 5) -> List[Dict[str, object]]:
    n = max(1, min(limit, 10))

    with _DB_LOCK:
        conn = _connect()
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(
                """
                SELECT keyword, keyword_norm, question, created_at
                FROM top_search_events
                WHERE TRIM(keyword_norm) != ''
                ORDER BY created_at DESC, id DESC
                LIMIT 3000
                """,
            ).fetchall()
        finally:
            conn.close()

    aggregated: dict[str, dict[str, object]] = {}
    for row in rows:
        raw_keyword = (row["keyword"] or "").strip()
        raw_question = (row["question"] or raw_keyword).strip()
        canonical_th, canonical_en, normalized = _canonicalize_stored_keyword(
            raw_keyword,
            row["keyword_norm"] or "",
            raw_question,
        )
        if not canonical_th or not normalized:
            continue

        entry = aggregated.get(normalized)
        if not entry:
            aggregated[normalized] = {
                "keyword": canonical_th,
                "keyword_en": canonical_en,
                "count": 1,
                "latest_at": int(row["created_at"] or 0),
            }
            continue

        entry["count"] = int(entry["count"]) + 1
        entry["latest_at"] = max(int(entry["latest_at"]), int(row["created_at"] or 0))

    ranked = sorted(
        aggregated.values(),
        key=lambda x: (-int(x["count"]), -int(x["latest_at"]), str(x["keyword"])),
    )[:n]

    return [
        {
            "question": str(item["keyword"]),
            "keyword": str(item["keyword"]),
            "keyword_en": str(item["keyword_en"]),
            "count": int(item["count"]),
        }
        for item in ranked
    ]


def get_top_search_sources(keyword: str, limit: int = 20) -> List[Dict[str, object]]:
    n = max(1, min(limit, 50))
    target_keyword = _extract_symptom_keyword(keyword)
    target_normalized = _normalize_text(target_keyword)
    if not target_normalized:
        return []

    with _DB_LOCK:
        conn = _connect()
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(
                """
                SELECT session_id, keyword, keyword_norm, question, created_at
                FROM top_search_events
                WHERE TRIM(keyword_norm) != ''
                ORDER BY created_at DESC, id DESC
                LIMIT 5000
                """,
            ).fetchall()
        finally:
            conn.close()

    aggregated: dict[str, dict[str, object]] = {}
    for row in rows:
        _, _, row_norm = _canonicalize_stored_keyword(
            row["keyword"] or "",
            row["keyword_norm"] or "",
            row["question"] or "",
        )
        if row_norm != target_normalized:
            continue

        session_id = (row["session_id"] or "").strip()
        if not session_id:
            continue

        entry = aggregated.get(session_id)
        if not entry:
            aggregated[session_id] = {
                "session_id": session_id,
                "count": 1,
                "latest_at": int(row["created_at"] or 0),
                "latest_question": (row["question"] or "").strip(),
            }
            continue

        entry["count"] = int(entry["count"]) + 1
        current_time = int(row["created_at"] or 0)
        if current_time >= int(entry["latest_at"]):
            entry["latest_at"] = current_time
            entry["latest_question"] = (row["question"] or "").strip()

    ranked = sorted(
        aggregated.values(),
        key=lambda x: (-int(x["count"]), -int(x["latest_at"]), str(x["session_id"])),
    )[:n]

    return [
        {
            "session_id": str(item["session_id"]),
            "count": int(item["count"]),
            "latest_at": int(item["latest_at"]),
            "latest_question": str(item["latest_question"]),
        }
        for item in ranked
    ]


def _match_canonical_symptom(text: str) -> tuple[str, str] | None:
    cleaned = " ".join((text or "").strip().split())
    if not cleaned:
        return None
    for canonical_th, canonical_en, patterns in _CANONICAL_SYMPTOM_GROUPS:
        if any(pattern.search(cleaned) for pattern in patterns):
            return canonical_th, canonical_en
    return None


def _canonicalize_stored_keyword(
    raw_keyword: str,
    raw_norm: str,
    raw_question: str = "",
) -> tuple[str, str, str]:
    for candidate in (raw_question, raw_keyword, raw_norm):
        matched = _match_canonical_symptom(candidate)
        if matched:
            th, en = matched
            return th, en, _normalize_text(th)

    cleaned = _cleanup_keyword_chunk(raw_keyword)
    if not cleaned:
        cleaned = (raw_keyword or "").strip()
    norm = _normalize_text(cleaned) or _normalize_text(raw_norm)
    en = _CANONICAL_EN_BY_TH.get(cleaned, cleaned)
    return cleaned, en, norm


def _cleanup_keyword_chunk(text: str) -> str:
    cleaned = LEADING_NOISE_PATTERN.sub("", text.strip())
    cleaned = TRAILING_NOISE_PATTERN.sub("", cleaned)
    return cleaned.strip(" -_.,:;!?()[]{}\"'“”’`~")


def _is_vehicle_symptom_text(text: str) -> bool:
    normalized = _normalize_text(text)
    if not normalized:
        return False

    if _match_canonical_symptom(normalized):
        return True

    has_symptom_hint = any(hint in normalized for hint in SYMPTOM_HINTS)
    if has_symptom_hint:
        return True

    # If query is purely service/sales/admin intent, do not keep as symptom keyword.
    has_non_symptom_hint = any(hint in normalized for hint in NON_SYMPTOM_HINTS)
    if has_non_symptom_hint:
        return False

    return False


def _extract_symptom_keyword(question: str) -> str:
    normalized = " ".join((question or "").strip().split())
    if not normalized:
        return ""

    canonical = _match_canonical_symptom(normalized)
    if canonical:
        return canonical[0]

    if not _is_vehicle_symptom_text(normalized):
        return ""

    chunks = [part.strip() for part in re.split(r"[,/|]+", normalized) if part.strip()]
    if not chunks:
        chunks = [normalized]

    for chunk in chunks:
        candidate = _cleanup_keyword_chunk(chunk)
        if not candidate:
            continue
        lowered = candidate.lower()
        if lowered in KEYWORD_STOPWORDS:
            continue
        if len(candidate) < 3:
            continue
        return candidate

    fallback = _cleanup_keyword_chunk(normalized)
    if not fallback:
        return ""
    if fallback.lower() in KEYWORD_STOPWORDS:
        return ""
    return fallback


def _normalize_text(text: str) -> str:
    return " ".join(text.lower().split())


def _extract_terms(text: str) -> set[str]:
    return {token for token in TERM_PATTERN.findall(_normalize_text(text)) if len(token) > 1}


def _similarity_score(left: str, right: str) -> float:
    l = _normalize_text(left)
    r = _normalize_text(right)
    if not l or not r:
        return 0.0

    l_terms = _extract_terms(l)
    r_terms = _extract_terms(r)

    if l_terms and r_terms:
        jaccard = len(l_terms & r_terms) / max(len(l_terms | r_terms), 1)
    else:
        jaccard = 0.0

    sequence = SequenceMatcher(None, l, r).ratio()
    contains_bonus = 0.1 if (l in r or r in l) else 0.0

    return min(1.0, (0.6 * sequence) + (0.4 * jaccard) + contains_bonus)


def get_best_similar_answer(question: str, min_score: float = 0.9) -> Dict[str, str] | None:
    q = question.strip()
    if not q:
        return None

    with _DB_LOCK:
        conn = _connect()
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(
                """
                SELECT question, answer
                FROM chat_turns
                ORDER BY created_at DESC, id DESC
                LIMIT 300
                """
            ).fetchall()
        finally:
            conn.close()

    best: Dict[str, str] | None = None
    best_score = 0.0
    for row in rows:
        candidate_q = row["question"]
        candidate_a = row["answer"]
        if _is_error_answer(candidate_a):
            continue
        score = _similarity_score(q, candidate_q)
        if score > best_score:
            best_score = score
            best = {
                "question": candidate_q,
                "answer": candidate_a,
                "score": f"{score:.3f}",
            }

    if not best:
        return None
    if float(best["score"]) < max(0.0, min(min_score, 1.0)):
        return None
    return best


def get_dashboard_stats() -> Dict[str, object]:
    with _DB_LOCK:
        conn = _connect()
        conn.row_factory = sqlite3.Row
        try:
            total_chats = conn.execute(
                "SELECT COUNT(*) as cnt FROM chat_turns"
            ).fetchone()["cnt"]
            total_sessions = conn.execute(
                "SELECT COUNT(DISTINCT session_id) as cnt FROM chat_turns"
            ).fetchone()["cnt"]
            total_searches = conn.execute(
                "SELECT COUNT(*) as cnt FROM top_search_events"
            ).fetchone()["cnt"]
            keyword_rows = conn.execute(
                """
                SELECT keyword, keyword_norm, question
                FROM top_search_events
                WHERE TRIM(keyword_norm) != ''
                """
            ).fetchall()
            unique_keywords = len(
                {
                    _canonicalize_stored_keyword(
                        r["keyword"] or "",
                        r["keyword_norm"] or "",
                        r["question"] or "",
                    )[2]
                    for r in keyword_rows
                    if (r["keyword"] or r["keyword_norm"] or "").strip()
                }
            )

            source_rows = conn.execute(
                """
                SELECT source, COUNT(*) as cnt
                FROM chat_turns
                GROUP BY source
                """
            ).fetchall()
        finally:
            conn.close()

    source_breakdown = {
        str(row["source"] or "unknown"): int(row["cnt"]) for row in source_rows
    }

    return {
        "total_chats": int(total_chats or 0),
        "total_sessions": int(total_sessions or 0),
        "total_searches": int(total_searches or 0),
        "unique_keywords": int(unique_keywords or 0),
        "source_breakdown": source_breakdown,
    }


def get_daily_usage(days: int = 7) -> List[Dict[str, object]]:
    n = max(1, min(days, 30))
    cutoff = int(time.time()) - (n * 86400)

    with _DB_LOCK:
        conn = _connect()
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(
                f"""
                SELECT {_day_expression()} as day, COUNT(*) as cnt
                FROM chat_turns
                WHERE created_at >= ?
                GROUP BY day
                ORDER BY day ASC
                """,
                (cutoff,),
            ).fetchall()
        finally:
            conn.close()

    data = {str(row["day"]): int(row["cnt"]) for row in rows}
    result = []
    for i in range(n - 1, -1, -1):
        day_ts = int(time.time()) - (i * 86400)
        day_str = time.strftime("%Y-%m-%d", time.gmtime(day_ts))
        result.append(
            {
                "day": day_str,
                "count": data.get(day_str, 0),
            }
        )

    return result


def get_daily_searches(days: int = 7) -> List[Dict[str, object]]:
    n = max(1, min(days, 30))
    cutoff = int(time.time()) - (n * 86400)

    with _DB_LOCK:
        conn = _connect()
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(
                f"""
                SELECT {_day_expression()} as day, COUNT(*) as cnt
                FROM top_search_events
                WHERE created_at >= ?
                GROUP BY day
                ORDER BY day ASC
                """,
                (cutoff,),
            ).fetchall()
        finally:
            conn.close()

    data = {str(row["day"]): int(row["cnt"]) for row in rows}
    result = []
    for i in range(n - 1, -1, -1):
        day_ts = int(time.time()) - (i * 86400)
        day_str = time.strftime("%Y-%m-%d", time.gmtime(day_ts))
        result.append(
            {
                "day": day_str,
                "count": data.get(day_str, 0),
            }
        )

    return result


def get_answer_sources() -> Dict[str, int]:
    with _DB_LOCK:
        conn = _connect()
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(
                """
                SELECT source, COUNT(*) as cnt
                FROM chat_turns
                GROUP BY source
                """
            ).fetchall()
        finally:
            conn.close()

    return {str(row["source"] or "unknown"): int(row["cnt"]) for row in rows}


def get_hourly_usage(days: int = 7) -> List[Dict[str, object]]:
    n = max(1, min(days, 30))
    cutoff = int(time.time()) - (n * 86400)

    with _DB_LOCK:
        conn = _connect()
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(
                f"""
                SELECT {_hour_expression()} as hour, COUNT(*) as cnt
                FROM chat_turns
                WHERE created_at >= ?
                GROUP BY hour
                ORDER BY hour ASC
                """,
                (cutoff,),
            ).fetchall()
        finally:
            conn.close()

    hourly = {str(row["hour"]).zfill(2): int(row["cnt"]) for row in rows}
    result = []
    for h in range(24):
        hour_str = str(h).zfill(2)
        result.append(
            {
                "hour": hour_str,
                "count": hourly.get(hour_str, 0),
            }
        )

    return result


def record_llm_usage(
    session_id: str,
    model: str,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    total_tokens: int = 0,
    status: str = "ok",
    http_status: int = 200,
) -> None:
    created_at = int(time.time())
    p_tok = max(0, int(prompt_tokens or 0))
    c_tok = max(0, int(completion_tokens or 0))
    t_tok = max(0, int(total_tokens or (p_tok + c_tok)))

    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO llm_usage_events(
                    session_id, model, prompt_tokens, completion_tokens,
                    total_tokens, status, http_status, created_at
                )
                VALUES(?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    (session_id or "").strip(),
                    (model or "").strip(),
                    p_tok,
                    c_tok,
                    t_tok,
                    (status or "ok").strip(),
                    int(http_status or 0),
                    created_at,
                ),
            )
            conn.commit()
        finally:
            conn.close()


def get_llm_usage_summary() -> Dict[str, object]:
    now_ts = int(time.time())
    utc_tm = time.gmtime(now_ts)
    today_start = now_ts - (utc_tm.tm_hour * 3600 + utc_tm.tm_min * 60 + utc_tm.tm_sec)

    with _DB_LOCK:
        conn = _connect()
        conn.row_factory = sqlite3.Row
        try:
            total_row = conn.execute(
                """
                SELECT
                    COUNT(*) AS requests_total,
                    COALESCE(SUM(prompt_tokens), 0) AS prompt_tokens_total,
                    COALESCE(SUM(completion_tokens), 0) AS completion_tokens_total,
                    COALESCE(SUM(total_tokens), 0) AS tokens_total,
                    COALESCE(SUM(CASE WHEN status IN ('rate_limited', 'quota_exceeded') THEN 1 ELSE 0 END), 0) AS rate_limited_total
                FROM llm_usage_events
                """
            ).fetchone()
            today_row = conn.execute(
                """
                SELECT
                    COUNT(*) AS requests_today,
                    COALESCE(SUM(prompt_tokens), 0) AS prompt_tokens_today,
                    COALESCE(SUM(completion_tokens), 0) AS completion_tokens_today,
                    COALESCE(SUM(total_tokens), 0) AS tokens_today,
                    COALESCE(SUM(CASE WHEN status IN ('rate_limited', 'quota_exceeded') THEN 1 ELSE 0 END), 0) AS rate_limited_today
                FROM llm_usage_events
                WHERE created_at >= ?
                """,
                (today_start,),
            ).fetchone()
            last_row = conn.execute(
                """
                SELECT status, http_status, created_at
                FROM llm_usage_events
                ORDER BY id DESC
                LIMIT 1
                """
            ).fetchone()
            last_limit_row = conn.execute(
                """
                SELECT status, http_status, created_at
                FROM llm_usage_events
                WHERE status IN ('rate_limited', 'quota_exceeded')
                ORDER BY id DESC
                LIMIT 1
                """
            ).fetchone()
        finally:
            conn.close()

    return {
        "requests_today": int(today_row["requests_today"] or 0),
        "prompt_tokens_today": int(today_row["prompt_tokens_today"] or 0),
        "completion_tokens_today": int(today_row["completion_tokens_today"] or 0),
        "tokens_today": int(today_row["tokens_today"] or 0),
        "rate_limited_today": int(today_row["rate_limited_today"] or 0),
        "requests_total": int(total_row["requests_total"] or 0),
        "prompt_tokens_total": int(total_row["prompt_tokens_total"] or 0),
        "completion_tokens_total": int(total_row["completion_tokens_total"] or 0),
        "tokens_total": int(total_row["tokens_total"] or 0),
        "rate_limited_total": int(total_row["rate_limited_total"] or 0),
        "last_status": str(last_row["status"]) if last_row else "none",
        "last_http_status": int(last_row["http_status"]) if last_row else None,
        "last_call_at": int(last_row["created_at"]) if last_row else None,
        "last_limit_at": int(last_limit_row["created_at"]) if last_limit_row else None,
    }
