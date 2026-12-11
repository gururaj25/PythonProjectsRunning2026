#!/usr/bin/env python3
"""
install_full_project.py

Creates a complete, runnable Audio Intelligence project in the current directory
(or a directory passed via --root). Every file needed to launch the app is
written here. No dependency on any pre-existing project.

Run:
    python install_full_project.py
    python install_full_project.py --root "C:\\Projects\\trialExample\\AudioIntelligence"

The folder must be empty or contain only this script. A confirmation prompt
will appear if it is not empty, unless --force is passed.
"""
import argparse
import os
import subprocess
import sys
import zipfile
from pathlib import Path

TIMESTAMP = __import__("time").strftime("%Y%m%d_%H%M%S")

# =====================================================================
# Every file in the project, keyed by relative path.
# =====================================================================
FILES = {}

# ---------------------------------------------------------------------
# requirements.txt
# ---------------------------------------------------------------------
FILES["requirements.txt"] = """PySide6==6.7.2
PyYAML==6.0.1
requests==2.32.3
beautifulsoup4==4.12.3
lxml==5.2.2
tqdm==4.66.4
python-dateutil==2.9.0
faster-whisper==1.0.3
ffmpeg-python==0.2.0
pydub==0.25.1
python-docx==1.1.2
pytest==8.2.2
yt-dlp>=2025.1.1
"""

# ---------------------------------------------------------------------
# config.yaml
# ---------------------------------------------------------------------
FILES["config.yaml"] = """app:
  name: "Audio Intelligence"
  data_root: "C:/Projects/trialExample/AudioIntelligence/Data"
  language_default: "auto"

paths:
  audio_original: "{data_root}/AudioLibrary/Original"
  audio_processed: "{data_root}/AudioLibrary/Processed"
  transcripts: "{data_root}/Transcripts"
  translations: "{data_root}/Translations"
  subtitles: "{data_root}/Subtitles"
  reports: "{data_root}/Reports"
  discovery: "{data_root}/Discovery"
  database: "{data_root}/Database/audio_intel.db"
  logs: "{data_root}/Logs"
  models: "{data_root}/Models"
  youtube: "{data_root}/YouTubeLibrary"

discovery:
  user_agent: "AudioIntelBot/1.0 (+local research)"
  crawl_delay_sec: 1.0
  max_concurrency: 3
  max_depth: 3
  request_timeout_sec: 20
  respect_robots_txt: true
  same_domain_only: true
  follow_sitemaps: true
  max_pages: 500
  audio_extensions: [".mp3", ".wav", ".m4a", ".aac", ".ogg", ".opus", ".flac", ".wma"]

download:
  concurrency: 2
  chunk_size: 65536
  max_retries: 5
  backoff_base_sec: 2.0
  verify_sha256: true
  allow_resume: true

transcription:
  engine: "faster-whisper"
  model_size: "small"
  fast_model_size: "base"
  two_pass: true
  quality_threshold: 60
  language_confidence_threshold: 0.60
  device: "cpu"
  compute_type: "int8"
  beam_size: 5
  vad_filter: true
  download_model_root: "{data_root}/Models"
  allow_model_download: false
  condition_on_previous_text: false
  word_timestamps: false
  glossary_file: ""
  initial_prompt: ""

translation:
  provider: "ollama"
  ollama:
    endpoint: "http://127.0.0.1:11434"
    model: "qwen2.5:7b-instruct"
  openai:
    endpoint: "https://api.openai.com/v1"
    model: "gpt-4o-mini"
    api_key_env: "OPENAI_API_KEY"
  target_languages: ["English", "Hindi", "Kannada"]
  batch_paragraphs: 8
  glossary_file: ""

qa:
  min_transcript_chars: 80
  min_speech_ratio: 0.25
  min_segment_duration: 0.5
  quality_threshold: 60

proxy:
  http: ""
  https: ""

youtube:
  enabled: true
  output_dir: "{data_root}/YouTubeLibrary"
  default_mode: "audio"
  audio_format: "mp3"
  video_format: "mp4"
  preferred_resolution: "1080"
  max_concurrent_downloads: 2
  retry_attempts: 3
  skip_existing: true
  download_subtitles: false
  subtitle_languages: ["en"]

logging:
  level: "INFO"
  rotate_mb: 5
  keep_files: 5
"""

# ---------------------------------------------------------------------
# core/__init__.py
# ---------------------------------------------------------------------
FILES["core/__init__.py"] = ""

# ---------------------------------------------------------------------
# core/paths.py
# ---------------------------------------------------------------------
FILES["core/paths.py"] = '''from pathlib import Path
from typing import Any


def resolve(value: Any, ctx: dict) -> Any:
    if isinstance(value, str):
        try:
            return value.format(**ctx)
        except (KeyError, IndexError):
            return value
    if isinstance(value, dict):
        return {k: resolve(v, ctx) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve(v, ctx) for v in value]
    return value


def ensure_dirs(cfg: dict) -> None:
    root = Path(cfg["app"]["data_root"])
    ctx = {"data_root": str(root).replace("\\\\", "/")}
    paths = resolve(cfg["paths"], ctx)
    for key, p in paths.items():
        if key == "database":
            Path(p).parent.mkdir(parents=True, exist_ok=True)
            continue
        Path(p).mkdir(parents=True, exist_ok=True)
    cfg["paths"] = paths
'''

# ---------------------------------------------------------------------
# core/config.py
# ---------------------------------------------------------------------
FILES["core/config.py"] = '''import os
from pathlib import Path
import yaml

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.yaml"


def load_config() -> dict:
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    if os.environ.get("AI_HTTP_PROXY"):
        cfg.setdefault("proxy", {})["http"] = os.environ["AI_HTTP_PROXY"]
    if os.environ.get("AI_HTTPS_PROXY"):
        cfg.setdefault("proxy", {})["https"] = os.environ["AI_HTTPS_PROXY"]
    return cfg


def save_config(cfg: dict) -> None:
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f, sort_keys=False, allow_unicode=True)


def proxies_from(cfg: dict):
    p = cfg.get("proxy") or {}
    out = {}
    if p.get("http"):
        out["http"] = p["http"]
    if p.get("https"):
        out["https"] = p["https"]
    return out or None
'''

# ---------------------------------------------------------------------
# core/logging_setup.py
# ---------------------------------------------------------------------
FILES["core/logging_setup.py"] = '''import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


def setup_logging(cfg: dict) -> logging.Logger:
    log_dir = Path(cfg["paths"]["logs"])
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "app.log"
    level = getattr(logging, cfg.get("logging", {}).get("level", "INFO").upper(), logging.INFO)

    root = logging.getLogger("audio_intel")
    root.setLevel(level)
    if root.handlers:
        return root

    fmt = logging.Formatter("%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
    fh = RotatingFileHandler(
        log_path,
        maxBytes=cfg.get("logging", {}).get("rotate_mb", 5) * 1024 * 1024,
        backupCount=cfg.get("logging", {}).get("keep_files", 5),
        encoding="utf-8",
    )
    fh.setFormatter(fmt)
    root.addHandler(fh)
    ch = logging.StreamHandler()
    ch.setFormatter(fmt)
    root.addHandler(ch)
    return root
'''

# ---------------------------------------------------------------------
# core/util.py
# ---------------------------------------------------------------------
FILES["core/util.py"] = '''"""Pure helper functions (no I/O) so they are easy to unit-test."""
import re
from urllib.parse import urlparse, urlunparse, parse_qsl, urlencode, unquote

AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".opus", ".flac", ".wma"}

LANG_CODES = {
    "english": "en", "kannada": "kn", "hindi": "hi", "sanskrit": "sa", "telugu": "te",
    "tamil": "ta", "malayalam": "ml", "bengali": "bn", "marathi": "mr", "gujarati": "gu",
    "punjabi": "pa", "urdu": "ur", "nepali": "ne", "french": "fr", "german": "de",
    "spanish": "es", "japanese": "ja", "chinese": "zh",
}
CODE_TO_NAME = {v: k.capitalize() for k, v in LANG_CODES.items()}


def lang_code(name_or_code):
    if not name_or_code or str(name_or_code).lower() == "auto":
        return None
    v = str(name_or_code).strip().lower()
    return LANG_CODES.get(v, v)


def lang_name(code):
    return CODE_TO_NAME.get((code or "").lower(), code or "Unknown")


def normalize_url(url: str) -> str:
    p = urlparse(url.strip())
    netloc = p.netloc.lower()
    if netloc.endswith(":80") and p.scheme == "http":
        netloc = netloc[:-3]
    if netloc.endswith(":443") and p.scheme == "https":
        netloc = netloc[:-4]
    query = urlencode(sorted(parse_qsl(p.query, keep_blank_values=True)))
    return urlunparse((p.scheme.lower(), netloc, p.path or "/", "", query, ""))


def is_audio_path(url: str) -> bool:
    path = urlparse(url).path.lower()
    return any(path.endswith(e) for e in AUDIO_EXTS)


def guess_metadata(audio_url: str) -> dict:
    path = unquote(urlparse(audio_url).path)
    parts = [x for x in path.split("/") if x]
    stem = parts[-1].rsplit(".", 1)[0] if parts else ""
    title = re.sub(r"[_]+", " ", stem).strip()
    author = None
    for seg in parts[:-1]:
        m = re.search(r"(His|Her)[ _]+(Holiness|Grace)[ _]+(.+)", seg)
        if m:
            author = m.group(3).replace("_", " ").strip()
    date = None
    m = re.search(r"(\\d{2})-(\\d{2})-(\\d{2})(?!\\d)", stem)
    if m:
        d, mo, y = (int(x) for x in m.groups())
        if 1 <= d <= 31 and 1 <= mo <= 12:
            date = f"{2000 + y if y < 70 else 1900 + y:04d}-{mo:02d}-{d:02d}"
    return {"title": title or None, "author": author, "publication_date": date}


def ts_srt(sec: float) -> str:
    ms_total = int(round(sec * 1000))
    h, rem = divmod(ms_total, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def to_srt(segments) -> str:
    blocks = []
    for i, s in enumerate(segments, 1):
        blocks.append(f"{i}\\n{ts_srt(s['start'])} --> {ts_srt(s['end'])}\\n{s['text'].strip()}\\n")
    return "\\n".join(blocks)


def to_vtt(segments) -> str:
    blocks = ["WEBVTT\\n"]
    for s in segments:
        blocks.append(f"{ts_srt(s['start']).replace(',', '.')} --> "
                      f"{ts_srt(s['end']).replace(',', '.')}\\n{s['text'].strip()}\\n")
    return "\\n".join(blocks)


def group_paragraphs(segments, gap_sec=2.0, max_chars=700):
    paras, cur, cur_len, last_end = [], [], 0, None
    for s in segments:
        t = s["text"].strip()
        if not t:
            continue
        if cur and ((last_end is not None and s["start"] - last_end >= gap_sec)
                    or cur_len + len(t) > max_chars):
            paras.append(cur)
            cur, cur_len = [], 0
        cur.append(s)
        cur_len += len(t) + 1
        last_end = s["end"]
    if cur:
        paras.append(cur)
    return paras


def repetition_ratio(segments) -> float:
    texts = [s["text"].strip().lower() for s in segments if s["text"].strip()]
    if len(texts) < 2:
        return 0.0
    rep = sum(1 for a, b in zip(texts, texts[1:]) if a == b)
    return rep / (len(texts) - 1)


def plan_chunks(duration, target=1800, overlap=5.0, silences=None):
    if not duration or duration <= target * 1.25:
        return [(0.0, float(duration or 0.0))]
    silences = sorted(silences or [])
    cuts, pos = [], 0.0
    while duration - pos > target * 1.25:
        ideal = pos + target
        near = [s for s in silences if abs(s - ideal) <= target * 0.15]
        cut = min(near, key=lambda s: abs(s - ideal)) if near else ideal
        cuts.append(cut)
        pos = cut
    edges = [0.0] + cuts + [float(duration)]
    out = []
    for i in range(len(edges) - 1):
        a = max(0.0, edges[i] - (overlap if i else 0))
        out.append((a, edges[i + 1]))
    return out
'''

# ---------------------------------------------------------------------
# core/db.py
# ---------------------------------------------------------------------
FILES["core/db.py"] = '''import sqlite3
import json
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


SCHEMA = """
CREATE TABLE IF NOT EXISTS Websites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    homepage TEXT NOT NULL,
    domain TEXT,
    added_at TEXT NOT NULL,
    UNIQUE(homepage)
);

CREATE TABLE IF NOT EXISTS DiscoveredPages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT NOT NULL,
    status_code INTEGER,
    discovered_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS AudioFiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    audio_id TEXT NOT NULL UNIQUE,
    title TEXT,
    audio_url TEXT NOT NULL UNIQUE,
    source_page TEXT,
    website TEXT,
    author TEXT,
    publication_date TEXT,
    language TEXT,
    file_type TEXT,
    file_size INTEGER,
    duration REAL,
    content_type TEXT,
    discovery_status TEXT DEFAULT 'discovered',
    download_status TEXT DEFAULT 'pending',
    transcription_status TEXT DEFAULT 'pending',
    translation_status TEXT DEFAULT 'pending',
    local_path TEXT,
    sha256 TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_audio_status
    ON AudioFiles(download_status, transcription_status);
CREATE INDEX IF NOT EXISTS idx_audio_url ON AudioFiles(audio_url);

CREATE TABLE IF NOT EXISTS DownloadTasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    audio_id TEXT NOT NULL,
    status TEXT NOT NULL,
    bytes_downloaded INTEGER DEFAULT 0,
    bytes_total INTEGER,
    error TEXT,
    started_at TEXT,
    finished_at TEXT
);

CREATE TABLE IF NOT EXISTS TranscriptionTasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    audio_id TEXT NOT NULL,
    status TEXT NOT NULL,
    engine TEXT,
    detected_language TEXT,
    transcript_path TEXT,
    error TEXT,
    started_at TEXT,
    finished_at TEXT
);

CREATE TABLE IF NOT EXISTS TranslationTasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    audio_id TEXT NOT NULL,
    language TEXT NOT NULL,
    status TEXT NOT NULL,
    output_path TEXT,
    error TEXT,
    started_at TEXT,
    finished_at TEXT
);

CREATE TABLE IF NOT EXISTS Languages (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    enabled INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS Transcripts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    audio_id TEXT NOT NULL,
    language TEXT,
    content TEXT,
    segments_json TEXT,
    path_txt TEXT,
    path_docx TEXT,
    path_srt TEXT,
    path_vtt TEXT,
    path_json TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS Translations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    audio_id TEXT NOT NULL,
    language TEXT NOT NULL,
    content TEXT,
    path_txt TEXT,
    path_docx TEXT,
    path_srt TEXT,
    complete INTEGER DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ProcessingLogs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    audio_id TEXT,
    agent TEXT,
    level TEXT,
    message TEXT,
    ts TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ApplicationSettings (
    key TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE IF NOT EXISTS AgentStatus (
    agent TEXT PRIMARY KEY,
    status TEXT NOT NULL DEFAULT 'Idle',
    current_task TEXT,
    last_summary TEXT,
    last_error TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ReviewFlags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    audio_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    severity TEXT NOT NULL DEFAULT 'warning',
    detail TEXT,
    resolved INTEGER DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_review_unresolved
    ON ReviewFlags(resolved, id DESC);

CREATE VIRTUAL TABLE IF NOT EXISTS TranscriptsFTS USING fts5(
    audio_id UNINDEXED, language, content, tokenize='unicode61'
);
"""

DEFAULT_LANGUAGES = [
    ("en", "English"), ("kn", "Kannada"), ("hi", "Hindi"), ("sa", "Sanskrit"),
    ("te", "Telugu"), ("ta", "Tamil"), ("ml", "Malayalam"), ("bn", "Bengali"),
    ("mr", "Marathi"), ("gu", "Gujarati"), ("pa", "Punjabi"), ("ur", "Urdu"),
    ("fr", "French"), ("de", "German"), ("es", "Spanish"), ("ja", "Japanese"),
    ("zh", "Chinese"),
]
DEFAULT_AGENTS = ["discovery", "validation", "download", "preprocess",
                  "transcribe", "translate", "qa", "library", "youtube"]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    def __init__(self, path: str):
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._local = threading.local()
        self._init()

    def _conn(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(
                self.path, timeout=60, check_same_thread=False, isolation_level=None,
            )
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA busy_timeout=60000")
            conn.execute("PRAGMA synchronous=NORMAL")
            self._local.conn = conn
        return conn

    @contextmanager
    def connect(self, read_only=False):
        conn = self._conn()
        if read_only:
            yield conn
            return
        with self._lock:
            try:
                conn.execute("BEGIN IMMEDIATE")
                yield conn
                conn.execute("COMMIT")
            except Exception:
                try:
                    conn.execute("ROLLBACK")
                except Exception:
                    pass
                raise

    def _init(self):
        with self._lock:
            c = self._conn()
            c.executescript(SCHEMA)
            for code, name in DEFAULT_LANGUAGES:
                c.execute("INSERT OR IGNORE INTO Languages(code, name) VALUES (?,?)",
                          (code, name))
            for agent in DEFAULT_AGENTS:
                c.execute(
                    "INSERT OR IGNORE INTO AgentStatus(agent, status, updated_at) "
                    "VALUES(?,?,?)", (agent, "Idle", now_iso()))

    # ---- AudioFiles
    def upsert_audio(self, rec, connection=None):
        if connection is not None:
            return self._upsert(c, connection, rec)
        with self.connect() as c:
            return self._upsert(c, c, rec)

    @staticmethod
    def _upsert(_db_self, c, rec):
        existing = c.execute("SELECT id FROM AudioFiles WHERE audio_url=?",
                             (rec["audio_url"],)).fetchone()
        if existing:
            c.execute(
                """UPDATE AudioFiles SET
                       title=COALESCE(?,title),
                       source_page=COALESCE(?,source_page),
                       website=COALESCE(?,website),
                       author=COALESCE(?,author),
                       publication_date=COALESCE(?,publication_date),
                       language=COALESCE(?,language),
                       file_type=COALESCE(?,file_type),
                       file_size=COALESCE(?,file_size),
                       content_type=COALESCE(?,content_type),
                       updated_at=?
                   WHERE id=?""",
                (rec.get("title"), rec.get("source_page"), rec.get("website"),
                 rec.get("author"), rec.get("publication_date"), rec.get("language"),
                 rec.get("file_type"), rec.get("file_size"), rec.get("content_type"),
                 now_iso(), existing["id"]),
            )
            return existing["id"]
        cur = c.execute(
            """INSERT INTO AudioFiles(audio_id,title,audio_url,source_page,website,
                   author,publication_date,language,file_type,file_size,content_type,
                   created_at,updated_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (rec["audio_id"], rec.get("title"), rec["audio_url"],
             rec.get("source_page"), rec.get("website"), rec.get("author"),
             rec.get("publication_date"), rec.get("language"), rec.get("file_type"),
             rec.get("file_size"), rec.get("content_type"), now_iso(), now_iso()),
        )
        return cur.lastrowid

    def get_audio_by_status(self, download_status=None, transcription_status=None):
        q = "SELECT * FROM AudioFiles WHERE 1=1"
        args = []
        if download_status:
            q += " AND download_status=?"; args.append(download_status)
        if transcription_status:
            q += " AND transcription_status=?"; args.append(transcription_status)
        q += " ORDER BY id"
        with self.connect(read_only=True) as c:
            return c.execute(q, args).fetchall()

    def update_audio(self, audio_id, **fields):
        if not fields:
            return
        fields["updated_at"] = now_iso()
        cols = ", ".join(f"{k}=?" for k in fields)
        with self.connect() as c:
            c.execute(f"UPDATE AudioFiles SET {cols} WHERE audio_id=?",
                      list(fields.values()) + [audio_id])

    # ---- Transcripts / Translations
    def save_transcript(self, audio_id, language, content, segments=None, paths=None):
        paths = paths or {}
        with self.connect() as c:
            c.execute(
                """INSERT INTO Transcripts(audio_id,language,content,segments_json,
                       path_txt,path_docx,path_srt,path_vtt,path_json,created_at)
                   VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (audio_id, language, content, json.dumps(segments or []),
                 paths.get("txt"), paths.get("docx"), paths.get("srt"),
                 paths.get("vtt"), paths.get("json"), now_iso()),
            )
            c.execute("DELETE FROM TranscriptsFTS WHERE audio_id=?", (audio_id,))
            c.execute("INSERT INTO TranscriptsFTS(audio_id,language,content) VALUES(?,?,?)",
                      (audio_id, language, content))

    def save_translation(self, audio_id, language, content, paths=None, complete=True):
        paths = paths or {}
        with self.connect() as c:
            existing = c.execute(
                "SELECT id FROM Translations WHERE audio_id=? AND language=?",
                (audio_id, language)).fetchone()
            if existing:
                c.execute(
                    """UPDATE Translations SET content=?,path_txt=?,path_docx=?,
                           path_srt=?,complete=?,created_at=? WHERE id=?""",
                    (content, paths.get("txt"), paths.get("docx"), paths.get("srt"),
                     1 if complete else 0, now_iso(), existing["id"]))
            else:
                c.execute(
                    """INSERT INTO Translations(audio_id,language,content,
                           path_txt,path_docx,path_srt,complete,created_at)
                       VALUES(?,?,?,?,?,?,?,?)""",
                    (audio_id, language, content, paths.get("txt"),
                     paths.get("docx"), paths.get("srt"),
                     1 if complete else 0, now_iso()))

    def search_transcripts(self, query, limit=50):
        with self.connect(read_only=True) as c:
            return c.execute(
                "SELECT audio_id, language, "
                "snippet(TranscriptsFTS, 2, '[', ']', '...', 12) AS snip "
                "FROM TranscriptsFTS WHERE content MATCH ? LIMIT ?",
                (query, limit),
            ).fetchall()

    def log(self, audio_id, agent, level, message):
        with self.connect() as c:
            c.execute("INSERT INTO ProcessingLogs(audio_id,agent,level,message,ts) "
                      "VALUES(?,?,?,?,?)",
                      (audio_id, agent, level, message, now_iso()))

    # ---- agent status
    def set_agent_status(self, agent, status, current_task=None,
                        summary=None, last_summary=None, error=None, last_error=None):
        s = last_summary if last_summary is not None else summary
        err = last_error if last_error is not None else error
        with self.connect() as c:
            c.execute(
                """INSERT INTO AgentStatus(agent,status,current_task,
                       last_summary,last_error,updated_at)
                   VALUES(?,?,?,?,?,?)
                   ON CONFLICT(agent) DO UPDATE SET
                       status=excluded.status,
                       current_task=COALESCE(excluded.current_task, AgentStatus.current_task),
                       last_summary=COALESCE(excluded.last_summary, AgentStatus.last_summary),
                       last_error=COALESCE(excluded.last_error, AgentStatus.last_error),
                       updated_at=excluded.updated_at""",
                (agent, status, current_task, s, err, now_iso()))

    def agent_statuses(self):
        with self.connect(read_only=True) as c:
            return c.execute(
                "SELECT agent,status,current_task,last_summary,"
                "last_error,updated_at FROM AgentStatus ORDER BY agent"
            ).fetchall()

    # ---- review flags
    def add_flag(self, audio_id, kind, severity="warning", detail=None):
        with self.connect() as c:
            c.execute(
                "INSERT INTO ReviewFlags(audio_id,kind,severity,detail,resolved,created_at) "
                "VALUES(?,?,?,?,0,?)",
                (audio_id, kind, severity, detail, now_iso()))

    def clear_flags(self, audio_id):
        with self.connect() as c:
            c.execute("DELETE FROM ReviewFlags WHERE audio_id=?", (audio_id,))

    # ---- recovery / backup / stats
    def recover_interrupted(self):
        with self.connect() as c:
            n = c.execute("UPDATE AudioFiles SET download_status='pending' "
                          "WHERE download_status='running'").rowcount
            n += c.execute("UPDATE AudioFiles SET transcription_status='pending' "
                           "WHERE transcription_status='running'").rowcount
            c.execute("UPDATE DownloadTasks SET status='interrupted',finished_at=? "
                      "WHERE status='running'", (now_iso(),))
            c.execute("UPDATE AgentStatus SET status='Idle',current_task=NULL,"
                      "updated_at=? WHERE status='Running'", (now_iso(),))
        return n

    def backup(self, dest_path):
        Path(dest_path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as c:
            dest = sqlite3.connect(dest_path)
            try:
                c.backup(dest)
            finally:
                dest.close()
        return dest_path

    def stats(self):
        with self.connect(read_only=True) as c:
            def one(sql, args=()):
                r = c.execute(sql, args).fetchone()
                return r[0] if r else 0
            return {
                "websites": one("SELECT COUNT(*) FROM Websites"),
                "pages": one("SELECT COUNT(*) FROM DiscoveredPages"),
                "audio_discovered": one("SELECT COUNT(*) FROM AudioFiles"),
                "valid_urls": one("SELECT COUNT(*) FROM AudioFiles "
                                  "WHERE discovery_status!='inaccessible'"),
                "downloaded": one("SELECT COUNT(*) FROM AudioFiles "
                                  "WHERE download_status='done'"),
                "failed_downloads": one("SELECT COUNT(*) FROM AudioFiles "
                                        "WHERE download_status='failed'"),
                "transcribed": one("SELECT COUNT(*) FROM AudioFiles "
                                   "WHERE transcription_status='done'"),
                "translated": one("SELECT COUNT(*) FROM AudioFiles "
                                  "WHERE translation_status IN ('done','partial')"),
                "needs_review": one("SELECT COUNT(*) FROM ReviewFlags "
                                    "WHERE resolved=0"),
                "pending_tasks": one("SELECT COUNT(*) FROM AgentStatus "
                                     "WHERE status IN ('Running','Waiting')"),
                "total_duration_sec": float(one(
                    "SELECT COALESCE(SUM(duration),0) FROM AudioFiles")),
            }
'''

# ---------------------------------------------------------------------
# core/youtube_db.py
# ---------------------------------------------------------------------
FILES["core/youtube_db.py"] = '''"""YouTube tables — additive migration."""
from core.db import now_iso

SCHEMA = """
CREATE TABLE IF NOT EXISTS youtube_playlists (
    playlist_id TEXT PRIMARY KEY,
    title TEXT,
    channel_name TEXT,
    channel_url TEXT,
    video_count INTEGER,
    added_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS youtube_videos (
    video_id TEXT PRIMARY KEY,
    title TEXT,
    url TEXT NOT NULL,
    channel_name TEXT,
    channel_url TEXT,
    duration REAL,
    upload_date TEXT,
    playlist_id TEXT,
    playlist_pos INTEGER,
    thumbnail_url TEXT,
    available_subs TEXT,
    first_seen_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS youtube_downloads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id TEXT NOT NULL,
    mode TEXT NOT NULL,
    fmt TEXT,
    resolution TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    local_audio_path TEXT,
    local_video_path TEXT,
    local_meta_path TEXT,
    file_size INTEGER,
    sha256 TEXT,
    error TEXT,
    audio_id TEXT,
    started_at TEXT,
    finished_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_yt_dl_status ON youtube_downloads(status);
CREATE INDEX IF NOT EXISTS idx_yt_dl_audio ON youtube_downloads(audio_id);
"""


def ensure_youtube_schema(db):
    conn = db._conn()
    with db._lock:
        conn.executescript(SCHEMA)


def upsert_playlist(db, meta):
    with db.connect() as c:
        c.execute(
            """INSERT INTO youtube_playlists(playlist_id,title,channel_name,
                   channel_url,video_count,added_at)
               VALUES(?,?,?,?,?,?)
               ON CONFLICT(playlist_id) DO UPDATE SET
                   title=excluded.title,
                   channel_name=excluded.channel_name,
                   channel_url=excluded.channel_url,
                   video_count=excluded.video_count""",
            (meta["playlist_id"], meta.get("title"), meta.get("channel_name"),
             meta.get("channel_url"), meta.get("video_count"), now_iso()))


def upsert_video(db, v):
    import json
    with db.connect() as c:
        c.execute(
            """INSERT INTO youtube_videos(video_id,title,url,channel_name,
                   channel_url,duration,upload_date,playlist_id,playlist_pos,
                   thumbnail_url,available_subs,first_seen_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(video_id) DO UPDATE SET
                   title=excluded.title,
                   duration=excluded.duration,
                   playlist_id=COALESCE(excluded.playlist_id, youtube_videos.playlist_id),
                   playlist_pos=COALESCE(excluded.playlist_pos, youtube_videos.playlist_pos),
                   available_subs=excluded.available_subs""",
            (v["video_id"], v.get("title"), v["url"], v.get("channel_name"),
             v.get("channel_url"), v.get("duration"), v.get("upload_date"),
             v.get("playlist_id"), v.get("playlist_pos"),
             v.get("thumbnail_url"),
             json.dumps(v.get("available_subs") or []),
             now_iso()))


def video_downloaded(db, video_id):
    with db.connect(read_only=True) as c:
        r = c.execute(
            "SELECT 1 FROM youtube_downloads WHERE video_id=? AND status='done' LIMIT 1",
            (video_id,)).fetchone()
    return r is not None


def start_download(db, video_id, mode, fmt, resolution):
    with db.connect() as c:
        cur = c.execute(
            """INSERT INTO youtube_downloads(video_id,mode,fmt,resolution,
                   status,started_at) VALUES(?,?,?,?, 'running', ?)""",
            (video_id, mode, fmt, resolution, now_iso()))
        return cur.lastrowid


def finish_download(db, dl_id, **fields):
    fields["finished_at"] = now_iso()
    cols = ", ".join(f"{k}=?" for k in fields)
    with db.connect() as c:
        c.execute(f"UPDATE youtube_downloads SET {cols} WHERE id=?",
                  list(fields.values()) + [dl_id])
'''

# ---------------------------------------------------------------------
# agents/__init__.py
# ---------------------------------------------------------------------
FILES["agents/__init__.py"] = ""

# ---------------------------------------------------------------------
# agents/base.py
# ---------------------------------------------------------------------
FILES["agents/base.py"] = '''import logging


class BaseAgent:
    name = "base"

    def __init__(self, cfg, db, log=None):
        self.cfg = cfg
        self.db = db
        self.log = log or logging.getLogger(f"audio_intel.{self.name}")

    def run(self, *args, **kwargs):
        raise NotImplementedError
'''

# ---------------------------------------------------------------------
# agents/discovery.py
# ---------------------------------------------------------------------
FILES["agents/discovery.py"] = '''import csv
import hashlib
import json
import threading
import time
import urllib.robotparser
import xml.etree.ElementTree as ET
from collections import Counter, deque
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from .base import BaseAgent
from core.config import proxies_from
from core.db import now_iso
from core.util import AUDIO_EXTS, guess_metadata, is_audio_path, normalize_url

SKIP_EXTS = {".pdf", ".zip", ".rar", ".7z", ".jpg", ".jpeg", ".png", ".gif", ".webp",
             ".svg", ".mp4", ".mkv", ".avi", ".mov", ".webm", ".doc", ".docx",
             ".xls", ".xlsx", ".ppt", ".pptx", ".exe", ".msi", ".iso", ".css",
             ".js", ".ico", ".woff", ".woff2"}


def audio_id_for(url):
    return hashlib.sha1(normalize_url(url).encode("utf-8")).hexdigest()[:16]


class DiscoveryAgent(BaseAgent):
    name = "discovery"

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._stop = threading.Event()

    def stop(self):
        self._stop.set()

    def run(self, urls, progress=None):
        progress = progress or (lambda m: None)
        self._stop.clear()
        cfg = self.cfg["discovery"]
        session = requests.Session()
        session.headers["User-Agent"] = cfg["user_agent"]
        proxies = proxies_from(self.cfg)
        if proxies:
            session.proxies.update(proxies)

        out_dir = Path(self.cfg["paths"]["discovery"])
        out_dir.mkdir(parents=True, exist_ok=True)

        seeds = [normalize_url(u) for u in urls if u.strip()]
        allowed = {urlparse(u).netloc for u in seeds if urlparse(u).netloc}
        queue = deque((u, 0) for u in seeds)
        queued = set(seeds)
        seen, records, failed = set(), {}, []
        robots_cache = {}
        status_counts = Counter()

        def robots_for(url):
            if not cfg["respect_robots_txt"]:
                return None
            p = urlparse(url)
            key = f"{p.scheme}://{p.netloc}"
            if key in robots_cache:
                return robots_cache[key]
            rp = urllib.robotparser.RobotFileParser()
            try:
                r = session.get(f"{key}/robots.txt", timeout=8)
                rp.parse(r.text.splitlines() if r.status_code == 200 else [])
            except Exception:
                rp.parse([])
            robots_cache[key] = rp
            return rp

        def add_audio(url, source, text=None, size=None, ctype=None):
            url = normalize_url(url)
            if url in records:
                return
            meta = guess_metadata(url)
            records[url] = {
                "audio_id": audio_id_for(url), "audio_url": url,
                "source_page": source, "website": urlparse(source).netloc,
                "title": (text or "").strip() or meta["title"],
                "file_type": Path(urlparse(url).path).suffix.lstrip(".").lower(),
                "file_size": size, "author": meta["author"],
                "publication_date": meta["publication_date"],
                "language": None, "content_type": ctype,
            }
            progress(f"[audio] {url}")

        def enqueue(href, depth):
            href = normalize_url(href)
            if href in queued or href in seen:
                return
            if urlparse(href).scheme not in ("http", "https"):
                return
            if Path(urlparse(href).path).suffix.lower() in SKIP_EXTS:
                return
            if cfg["same_domain_only"] and urlparse(href).netloc not in allowed:
                return
            queued.add(href)
            queue.append((href, depth))

        hit_limit = False
        while queue:
            if self._stop.is_set():
                progress("[crawl] stopped by user")
                break
            if len(seen) >= cfg["max_pages"]:
                hit_limit = True
                break
            url, depth = queue.popleft()
            if url in seen or depth > cfg["max_depth"]:
                continue
            seen.add(url)

            rp = robots_for(url)
            if rp and not rp.can_fetch(cfg["user_agent"], url):
                failed.append({"url": url, "reason": "robots.txt disallow"})
                continue

            progress(f"[crawl] depth={depth} {url}")
            time.sleep(cfg["crawl_delay_sec"])
            try:
                r = session.get(url, timeout=cfg["request_timeout_sec"],
                                stream=True, allow_redirects=True)
            except Exception as e:
                failed.append({"url": url, "reason": f"request error: {e}"})
                continue
            status_counts[r.status_code] += 1
            ctype = r.headers.get("content-type", "").lower()
            try:
                if r.status_code >= 400:
                    failed.append({"url": url, "reason": f"HTTP {r.status_code}"})
                    continue
                if ctype.startswith("audio/"):
                    add_audio(r.url, url,
                              size=int(r.headers.get("content-length", 0) or 0) or None,
                              ctype=ctype)
                    continue
                if not ("html" in ctype or "xml" in ctype):
                    continue
                body = r.text
            finally:
                r.close()

            try:
                with self.db.connect() as c:
                    c.execute("INSERT INTO DiscoveredPages(url,status_code,discovered_at) "
                              "VALUES(?,?,?)", (url, r.status_code, now_iso()))
            except Exception:
                pass

            try:
                soup = BeautifulSoup(body, "lxml")
            except Exception as e:
                failed.append({"url": url, "reason": f"parse error: {e}"})
                continue

            for tag in soup.find_all(["audio", "source"]):
                src = tag.get("src")
                if src and is_audio_path(urljoin(url, src)):
                    add_audio(urljoin(url, src), url)
            for a in soup.find_all("a", href=True):
                href = urljoin(url, a["href"])
                if is_audio_path(href):
                    add_audio(href, url, text=a.get_text(" ", strip=True))
                elif depth < cfg["max_depth"]:
                    enqueue(href, depth + 1)

        self._persist(list(records.values()))
        rows = [dict(r) for r in self.db.get_audio_by_status()]
        report = self._write_outputs(rows, failed, out_dir, {
            "pages_crawled": len(seen),
            "queue_remaining": len(queue),
            "stopped_by_max_pages": hit_limit,
            "max_pages": cfg["max_pages"],
            "max_depth": cfg["max_depth"],
            "new_audio_urls": len(records),
            "http_status_counts": dict(status_counts),
            "seeds": seeds,
        })
        return {"pages_crawled": len(seen), "audio_urls": len(rows),
                "new_this_run": len(records), "failed": len(failed),
                "coverage_complete": (not hit_limit and not queue),
                "output_dir": str(out_dir), "report": report}

    def _persist(self, records):
        with self.db.connect() as c:
            for r in records:
                c.execute("INSERT OR IGNORE INTO Websites(homepage,domain,added_at) "
                          "VALUES(?,?,?)", (r["website"], r["website"], now_iso()))
                self.db.upsert_audio(r, connection=c)

    def _write_outputs(self, rows, failed, out_dir, info):
        def atomic(path, writer):
            tmp = path.with_suffix(path.suffix + ".tmp")
            writer(tmp); tmp.replace(path)

        atomic(out_dir / "audio_links.txt", lambda p: p.write_text(
            "".join(r["audio_url"] + "\\n" for r in rows), encoding="utf-8"))

        def w_csv(p):
            with open(p, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f)
                w.writerow(["ID", "Title", "Audio_URL", "Source_Page", "Website",
                            "Author", "Publication_Date", "Language", "File_Type",
                            "File_Size", "Duration", "Discovery_Status",
                            "Download_Status", "Transcription_Status"])
                for r in rows:
                    w.writerow([r["audio_id"], r.get("title") or "", r["audio_url"],
                                r.get("source_page") or "", r.get("website") or "",
                                r.get("author") or "", r.get("publication_date") or "",
                                r.get("language") or "", r.get("file_type") or "",
                                r.get("file_size") or "", r.get("duration") or "",
                                r.get("discovery_status"), r.get("download_status"),
                                r.get("transcription_status")])
        atomic(out_dir / "audio_links.csv", w_csv)

        atomic(out_dir / "audio_links.json", lambda p: p.write_text(
            json.dumps(rows, indent=2, ensure_ascii=False, default=str), encoding="utf-8"))

        def w_failed(p):
            with open(p, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f); w.writerow(["URL", "Reason"])
                for x in failed:
                    w.writerow([x["url"], x["reason"]])
        atomic(out_dir / "failed_links.csv", w_failed)

        reasons = Counter(x["reason"].split(":")[0] for x in failed)
        coverage = ("INCOMPLETE: crawl stopped with pages still queued. "
                    "Raise max_pages/max_depth and re-run; results merge."
                    if info["stopped_by_max_pages"] or info["queue_remaining"]
                    else "Crawl exhausted its queue within the configured limits.")
        lines = [f"Discovery run: {now_iso()}",
                 f"Seeds: {', '.join(info['seeds'])}",
                 f"Pages crawled: {info['pages_crawled']}",
                 f"New this run: {info['new_audio_urls']}",
                 f"Total in library: {len(rows)}",
                 f"Failed: {len(failed)}",
                 "Reasons: " + (", ".join(f"{k} x{v}" for k, v in reasons.items()) or "none"),
                 f"Coverage: {coverage}"]
        rep = out_dir / "discovery_report.txt"
        rep.write_text("\\n".join(lines) + "\\n", encoding="utf-8")
        return str(rep)
'''

# ---------------------------------------------------------------------
# agents/validation.py
# ---------------------------------------------------------------------
FILES["agents/validation.py"] = '''from pathlib import Path
from urllib.parse import urlparse

import requests

from .base import BaseAgent
from core.config import proxies_from


def sniff_audio(header: bytes) -> bool:
    if not header or len(header) < 4:
        return False
    h = header
    if h[:3] == b"ID3":
        return True
    if h[0] == 0xFF and (h[1] & 0xE0) == 0xE0:
        return True
    if h[:4] == b"RIFF" and len(h) >= 12 and h[8:12] == b"WAVE":
        return True
    if h[:4] == b"OggS":
        return True
    if h[:4] == b"fLaC":
        return True
    if len(h) >= 8 and h[4:8] == b"ftyp":
        return True
    if h[:4] == b"\\x30\\x26\\xB2\\x75":
        return True
    if h[0] == 0xFF and (h[1] & 0xF6) == 0xF0:
        return True
    return False


AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".opus", ".flac", ".wma"}


class ValidationAgent(BaseAgent):
    name = "validation"

    def run(self, progress=None, limit=None):
        progress = progress or (lambda m: None)
        session = requests.Session()
        session.headers["User-Agent"] = self.cfg["discovery"]["user_agent"]
        proxies = proxies_from(self.cfg)
        if proxies:
            session.proxies.update(proxies)

        rows = [r for r in self.db.get_audio_by_status()
                if r["download_status"] != "done"
                and r["discovery_status"] not in ("valid", "inaccessible")]
        if limit:
            rows = rows[:limit]

        progress(f"[validate] checking {len(rows)} URL(s)")
        ok = bad = 0
        for i, row in enumerate(rows, 1):
            url = row["audio_url"]
            try:
                r = session.head(url, timeout=15, allow_redirects=True)
                if r.status_code >= 400 or not r.headers.get("content-type"):
                    r = session.get(url, timeout=15, stream=True, allow_redirects=True)
                ctype = (r.headers.get("content-type") or "").lower().split(";")[0]
                size = int(r.headers.get("content-length", 0) or 0) or None
                if r.status_code < 400 and (ctype.startswith("audio/")
                        or Path(urlparse(url).path).suffix.lower() in AUDIO_EXTS):
                    self.db.update_audio(row["audio_id"], discovery_status="valid",
                                         file_size=size or row["file_size"],
                                         content_type=ctype)
                    ok += 1
                    progress(f"[{i}/{len(rows)}] OK  {row['title'] or row['audio_id']}")
                else:
                    self.db.update_audio(row["audio_id"], discovery_status="inaccessible")
                    progress(f"[{i}/{len(rows)}] BAD HTTP {r.status_code}")
                    bad += 1
            except Exception as e:
                self.db.update_audio(row["audio_id"], discovery_status="inaccessible")
                progress(f"[{i}/{len(rows)}] ERR {e}")
                bad += 1

        progress(f"[validate] done: {ok} valid, {bad} inaccessible")
        return {"ok": ok, "bad": bad}
'''

# ---------------------------------------------------------------------
# agents/downloader.py
# ---------------------------------------------------------------------
FILES["agents/downloader.py"] = '''import hashlib
import shutil
import threading
import time
from pathlib import Path

import requests

from .base import BaseAgent
from .validation import sniff_audio
from core.config import proxies_from


def human_size(n):
    if n is None:
        return "?"
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f}{unit}"
        n /= 1024
    return f"{n:.1f}TB"


class StopRequested(Exception):
    pass


class NotAudioError(Exception):
    pass


class DownloadAgent(BaseAgent):
    name = "download"

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._stop = threading.Event()

    def stop(self):
        self._stop.set()

    def run(self, urls_file=None, force=False, progress=None, progress_file=None):
        progress = progress or (lambda m: None)
        progress_file = progress_file or (lambda e: None)
        self._stop.clear()

        cfg = self.cfg["download"]
        session = requests.Session()
        session.headers["User-Agent"] = self.cfg["discovery"]["user_agent"]
        proxies = proxies_from(self.cfg)
        if proxies:
            session.proxies.update(proxies)

        targets = []
        if urls_file:
            with open(urls_file, encoding="utf-8") as f:
                targets = [ln.strip() for ln in f if ln.strip()]

        rows = self.db.get_audio_by_status()
        if targets:
            wanted = set(targets)
            rows = [r for r in rows if r["audio_url"] in wanted]
        else:
            rows = [r for r in rows
                    if r["download_status"] in ("pending", "failed", "running")]
        if not force:
            rows = [r for r in rows if r["download_status"] != "done"]

        total = len(rows)
        progress(f"[download] queued {total} file(s)")
        success = failed = skipped = 0

        for idx, row in enumerate(rows, 1):
            if self._stop.is_set():
                skipped += (total - idx + 1)
                progress(f"[download] stopped at {idx}/{total}")
                break
            label = row["title"] or row["audio_id"]
            progress(f"[{idx}/{total}] start: {label}")
            progress_file({"state": "start", "idx": idx, "total": total,
                           "label": label, "received": 0, "size": 0, "pct": 0})

            dest_dir = Path(self.cfg["paths"]["audio_original"]) / self._safe(
                row["website"] or "site")
            dest_dir.mkdir(parents=True, exist_ok=True)
            ext = "." + (row["file_type"] or "mp3")
            name = self._safe(row["title"] or row["audio_id"]) + "_" + row["audio_id"] + ext
            dest = dest_dir / name

            self.db.update_audio(row["audio_id"], download_status="running")
            try:
                self._download_one(session, row, dest, cfg, progress, progress_file,
                                   label, idx, total)
                size = dest.stat().st_size
                self.db.update_audio(row["audio_id"], local_path=str(dest),
                                     download_status="done", file_size=size,
                                     sha256=self._sha256(dest))
                progress(f"[{idx}/{total}] OK: {label} ({human_size(size)})")
                progress_file({"state": "ok", "idx": idx, "total": total,
                               "label": label, "received": size, "size": size, "pct": 100})
                success += 1
            except StopRequested:
                self.db.update_audio(row["audio_id"], download_status="pending")
                progress(f"[{idx}/{total}] STOP: {label} (partial kept)")
                progress_file({"state": "stopped", "idx": idx, "total": total,
                               "label": label, "received": 0, "size": 0, "pct": 0})
                skipped += (total - idx + 1)
                break
            except Exception as e:
                self.db.update_audio(row["audio_id"], download_status="failed")
                progress(f"[{idx}/{total}] FAIL: {label} -> {e}")
                progress_file({"state": "fail", "idx": idx, "total": total,
                               "label": label, "received": 0, "size": 0, "pct": 0})
                failed += 1

        summary = {"success": success, "failed": failed,
                   "skipped_after_stop": skipped, "stopped": self._stop.is_set(),
                   "total": total}
        progress(f"[download] done: {success} ok, {failed} failed, {skipped} skipped")
        progress_file({"state": "summary", "summary": summary})
        return summary

    def _download_one(self, session, row, dest, cfg, progress, progress_file,
                      label, idx, total):
        url = row["audio_url"]
        tmp = dest.with_suffix(dest.suffix + ".part")
        headers = {}
        start_bytes = 0
        if tmp.exists() and cfg["allow_resume"]:
            start_bytes = tmp.stat().st_size
            headers["Range"] = f"bytes={start_bytes}-"

        last_report = 0.0
        for attempt in range(1, cfg["max_retries"] + 1):
            if self._stop.is_set():
                raise StopRequested()
            try:
                with session.get(url, stream=True, timeout=60, headers=headers) as r:
                    if r.status_code == 416:
                        tmp.unlink(missing_ok=True)
                        raise RuntimeError("HTTP 416 (stale partial, retrying)")
                    if r.status_code not in (200, 206):
                        raise RuntimeError(f"HTTP {r.status_code}")
                    ctype = r.headers.get("content-type", "").lower()
                    if ctype.startswith(("text/html", "application/json", "text/plain")):
                        raise NotAudioError(f"got {ctype}, not audio")

                    total_bytes = int(r.headers.get("content-length", 0) or 0)
                    if r.status_code == 206:
                        total_bytes += start_bytes
                    mode = "ab" if r.status_code == 206 else "wb"
                    if mode == "wb":
                        start_bytes = 0
                    received = start_bytes

                    with open(tmp, mode) as f:
                        for chunk in r.iter_content(cfg["chunk_size"]):
                            if self._stop.is_set():
                                raise StopRequested()
                            if not chunk:
                                continue
                            f.write(chunk)
                            received += len(chunk)
                            now = time.time()
                            if now - last_report > 0.5:
                                last_report = now
                                pct = (received * 100 // total_bytes) if total_bytes else 0
                                progress_file({"state": "running", "idx": idx, "total": total,
                                               "label": label, "received": received,
                                               "size": total_bytes, "pct": pct})

                got = tmp.stat().st_size
                if total_bytes and got != total_bytes:
                    raise RuntimeError(f"incomplete: {got}/{total_bytes} bytes")
                with open(tmp, "rb") as fh:
                    if not sniff_audio(fh.read(16)):
                        tmp.unlink(missing_ok=True)
                        raise NotAudioError("not a recognised audio container")
                tmp.replace(dest)
                return
            except (StopRequested, NotAudioError):
                raise
            except Exception:
                if attempt == cfg["max_retries"]:
                    raise
                wait = cfg["backoff_base_sec"] * (2 ** (attempt - 1))
                end = time.time() + wait
                while time.time() < end:
                    if self._stop.is_set():
                        raise StopRequested()
                    time.sleep(0.2)

    @staticmethod
    def _sha256(path):
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()

    @staticmethod
    def _safe(s):
        return "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in s)[:80]
'''

# ---------------------------------------------------------------------
# agents/preprocess.py
# ---------------------------------------------------------------------
FILES["agents/preprocess.py"] = '''import shutil
import subprocess
from pathlib import Path

from .base import BaseAgent


class PreprocessAgent(BaseAgent):
    name = "preprocess"

    def run(self, progress=None):
        progress = progress or (lambda m: None)
        if not shutil.which("ffmpeg"):
            progress("[preprocess] FFmpeg not on PATH; skipped")
            return {"converted": 0, "skipped": "ffmpeg-missing"}
        converted = 0
        for row in self.db.get_audio_by_status(download_status="done"):
            src = Path(row["local_path"] or "")
            if not src.exists() or src.stat().st_size == 0:
                continue
            dst = Path(self.cfg["paths"]["audio_processed"]) / (row["audio_id"] + ".wav")
            if dst.exists():
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            try:
                subprocess.run(["ffmpeg", "-y", "-i", str(src), "-ac", "1",
                                "-ar", "16000", str(dst)],
                               check=True, capture_output=True, timeout=3600)
                converted += 1
                progress(f"[preprocess] {row['audio_id']}")
            except Exception as e:
                self.db.log(row["audio_id"], self.name, "ERROR", f"ffmpeg: {e}")
        return {"converted": converted}
'''

# ---------------------------------------------------------------------
# agents/transcribe.py
# ---------------------------------------------------------------------
FILES["agents/transcribe.py"] = '''import inspect
import json
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from .base import BaseAgent
from core.util import group_paragraphs, lang_code, lang_name, to_srt, to_vtt

LANG_FOLDERS = {"English", "Kannada", "Hindi", "Sanskrit", "Telugu", "Tamil"}

PROFILES = {
    "fast":     {"model_size": "small", "beam_size": 1},
    "balanced": {"model_size": "medium", "beam_size": 5},
    "accurate": {"model_size": "large-v3", "beam_size": 5},
}


def mmss(sec):
    sec = int(sec)
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    return f"{h:d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


class WorkerCrash(Exception):
    pass


class SubprocessWhisperEngine:
    name = "faster-whisper-subprocess"

    def __init__(self, cfg, models_dir, log):
        self.cfg, self.models_dir, self.log = cfg, models_dir, log

    def _resolved(self):
        t = dict(self.cfg)
        if t.get("profile") in PROFILES:
            t.update(PROFILES[t["profile"]])
        return t

    def transcribe(self, path, language=None, initial_prompt=None, start_at=0.0):
        t = self._resolved()
        worker = Path(__file__).resolve().parent.parent / "scripts" / "transcribe_worker.py"
        if not worker.exists():
            raise RuntimeError(f"transcribe_worker.py not found at {worker}")

        seg_file = tempfile.NamedTemporaryFile(
            mode="w", suffix=".jsonl", delete=False, encoding="utf-8")
        seg_path = Path(seg_file.name)
        seg_file.close()

        job = {
            "mode": "transcribe",
            "audio_path": str(path),
            "language": language,
            "initial_prompt": initial_prompt,
            "start_at": start_at,
            "model_size": t["model_size"],
            "device": t["device"],
            "compute_type": t["compute_type"],
            "beam_size": t["beam_size"],
            "vad_filter": t["vad_filter"],
            "word_timestamps": t.get("word_timestamps", False),
            "condition_on_previous_text": t.get("condition_on_previous_text", False),
            "multilingual": t.get("multilingual", False),
            "models_root": self.models_dir,
            "download_allowed": t.get("allow_model_download", False),
            "segments_out_path": str(seg_path),
        }

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json",
                                          delete=False, encoding="utf-8") as jf:
            json.dump(job, jf); job_path = jf.name

        try:
            proc = subprocess.run([sys.executable, str(worker), job_path],
                                  capture_output=True, text=True)
        finally:
            Path(job_path).unlink(missing_ok=True)

        rc = proc.returncode
        if rc != 0:
            seg_path.unlink(missing_ok=True)
            if rc == -1073741819 or (rc & 0xFFFFFFFF) == 0xC0000005:
                raise WorkerCrash(f"access violation (exit={rc}). "
                                  f"stderr: {(proc.stderr or '')[-500:]}")
            try:
                parsed = json.loads((proc.stdout or "").strip().splitlines()[-1])
                if not parsed.get("ok"):
                    raise RuntimeError(f"worker error: {parsed.get('error')}\\n"
                                       f"{parsed.get('trace', '')}")
            except (json.JSONDecodeError, IndexError):
                pass
            raise RuntimeError(f"worker exit={rc}\\n"
                               f"stderr: {(proc.stderr or '')[-500:]}")

        try:
            parsed = json.loads((proc.stdout or "").strip().splitlines()[-1])
        except (json.JSONDecodeError, IndexError) as e:
            raise RuntimeError(f"worker non-JSON output: {e}")
        if not parsed.get("ok"):
            raise RuntimeError(f"worker error: {parsed.get('error')}")
        info = parsed["info"]

        def gen():
            with open(seg_path, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        yield json.loads(line)
        return gen(), info


class TranscribeAgent(BaseAgent):
    name = "transcribe"

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._stop = threading.Event()
        self.engine = None

    def stop(self):
        self._stop.set()

    def _engine(self):
        if self.engine is None:
            self.engine = SubprocessWhisperEngine(
                self.cfg["transcription"], self.cfg["paths"].get("models"), self.log)
        return self.engine

    def _prompt(self):
        tcfg = self.cfg["transcription"]
        gp = tcfg.get("glossary_file")
        words = []
        if gp and Path(gp).exists():
            words = [w.strip() for w in Path(gp).read_text(encoding="utf-8").splitlines()
                     if w.strip() and not w.startswith("#")]
        return (tcfg.get("initial_prompt") or "") + (
            " " + ", ".join(words) if words else "")

    def run(self, audio_id=None, progress=None, progress_file=None,
            language=None, force=False):
        progress = progress or (lambda m: None)
        progress_file = progress_file or (lambda e: None)
        self._stop.clear()
        lang = lang_code(language if language is not None
                         else self.cfg["transcription"].get("language", "auto"))

        rows = self.db.get_audio_by_status(download_status="done")
        if audio_id:
            rows = [r for r in rows if r["audio_id"] == audio_id]
        elif not force:
            rows = [r for r in rows if r["transcription_status"] in
                    ("pending", "failed", "running")]

        done = failed = 0
        for idx, row in enumerate(rows, 1):
            if self._stop.is_set():
                progress("[transcribe] stopped after current file")
                break
            src = Path(row["local_path"] or "")
            if not src.exists():
                self.db.log(row["audio_id"], self.name, "WARNING", "audio file missing")
                continue
            label = row["title"] or row["audio_id"]
            progress(f"[transcribe {idx}/{len(rows)}] {label}")
            try:
                self.db.update_audio(row["audio_id"], transcription_status="running")
                self.db.clear_flags(row["audio_id"])
                result = self._transcribe_one(row, src, lang, progress,
                                              progress_file, idx, len(rows))
                if result is None:
                    self.db.update_audio(row["audio_id"], transcription_status="pending")
                    break
                done += 1
            except WorkerCrash as e:
                self.db.update_audio(row["audio_id"], transcription_status="failed")
                self.db.add_flag(row["audio_id"], "worker_crash", "error", str(e)[:300])
                progress(f"    CRASH (isolated): {e}")
                failed += 1
            except Exception as e:
                self.db.update_audio(row["audio_id"], transcription_status="failed")
                progress(f"    FAILED: {e}")
                failed += 1
                if "not on disk" in str(e) or "not found" in str(e):
                    return {"done": done, "failed": failed, "error": str(e)}

        return {"done": done, "failed": failed}

    def _transcribe_one(self, row, src, lang, progress, progress_file, idx, total):
        aid = row["audio_id"]
        part = Path(self.cfg["paths"]["transcripts"]) / ".partial" / f"{aid}.jsonl"
        part.parent.mkdir(parents=True, exist_ok=True)
        segments, resume_at = [], 0.0
        if part.exists():
            for ln in part.read_text(encoding="utf-8").splitlines():
                try:
                    segments.append(json.loads(ln))
                except json.JSONDecodeError:
                    break
            resume_at = segments[-1]["end"] if segments else 0.0

        gen, info = self._engine().transcribe(
            src, language=lang, initial_prompt=self._prompt(), start_at=resume_at)
        total_dur = info.get("duration") or row["duration"] or 0

        with open(part, "a", encoding="utf-8") as pf:
            for n, s in enumerate(gen, 1):
                if self._stop.is_set():
                    pf.flush(); return None
                if s["start"] < resume_at - 0.5:
                    continue
                segments.append(s)
                pf.write(json.dumps(s, ensure_ascii=False) + "\\n")
                if n % 20 == 0:
                    pf.flush()
                    pct = int(s["end"] * 100 / total_dur) if total_dur else 0
                    progress_file({"state": "running", "idx": idx, "total": total,
                                   "pct": pct, "label": row["title"] or aid,
                                   "received": int(s["end"]), "size": int(total_dur)})

        segments = self._mark_uncertain(segments)
        detected = info["language"]
        paths = self._write_artifacts(row, detected, segments, info)
        text = "\\n\\n".join(" ".join(x["text"].strip() for x in p)
                            for p in group_paragraphs(segments))
        self.db.save_transcript(aid, detected, text, segments, paths)
        self.db.update_audio(aid, transcription_status="done", language=detected,
                             duration=info.get("duration") or row["duration"])
        part.unlink(missing_ok=True)

        if info["language_probability"] < 0.6:
            self.db.add_flag(aid, "language_uncertain", "warning",
                             f"confidence {info['language_probability']}")
        if detected == "sa":
            self.db.add_flag(aid, "sanskrit_low_accuracy", "warning",
                             "verify verses manually")
        return {"segments": len(segments), "language": detected}

    @staticmethod
    def _mark_uncertain(segments):
        out = []
        for s in segments:
            s = dict(s)
            s["low_confidence"] = s.get("avg_logprob", 0) < -1.0
            if s.get("no_speech_prob", 0) > 0.8 and s.get("avg_logprob", 0) < -1.0:
                s["text"] = "[inaudible]"
                s["low_confidence"] = True
            out.append(s)
        return out

    def _folder(self, lang):
        name = lang_name(lang)
        return Path(self.cfg["paths"]["transcripts"]) / (name if name in LANG_FOLDERS else "Other")

    def _write_artifacts(self, row, lang, segments, info):
        aid = row["audio_id"]
        base = self._folder(lang); base.mkdir(parents=True, exist_ok=True)
        paras = group_paragraphs(segments)
        plain = "\\n\\n".join(" ".join(x["text"].strip() for x in p) for p in paras)
        stamped = "\\n\\n".join(f"[{mmss(p[0]['start'])}] "
                                + " ".join(x["text"].strip() for x in p) for p in paras)
        files = {"txt": base / f"{aid}.txt", "json": base / f"{aid}.json",
                 "srt": base / f"{aid}.srt", "vtt": base / f"{aid}.vtt",
                 "docx": base / f"{aid}.docx"}
        files["txt"].write_text(plain, encoding="utf-8")
        (base / f"{aid}.timestamped.txt").write_text(stamped, encoding="utf-8")
        files["json"].write_text(json.dumps({
            "audio_id": aid, "title": row["title"],
            "source_url": row["audio_url"], "language": lang,
            "language_probability": info["language_probability"],
            "duration": info.get("duration"),
            "segments": segments,
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        files["srt"].write_text(to_srt(segments), encoding="utf-8")
        files["vtt"].write_text(to_vtt(segments), encoding="utf-8")
        try:
            from docx import Document
            doc = Document()
            doc.add_heading(row["title"] or aid, level=1)
            doc.add_paragraph(f"Audio ID: {aid} Language: {lang_name(lang)}")
            for p in paras:
                para = doc.add_paragraph()
                para.add_run(f"[{mmss(p[0]['start'])}] ").bold = True
                para.add_run(" ".join(x["text"].strip() for x in p))
            doc.save(files["docx"])
        except Exception:
            files["docx"] = None
        return {k: (str(v) if v else None) for k, v in files.items()}
'''

# ---------------------------------------------------------------------
# agents/translate.py
# ---------------------------------------------------------------------
FILES["agents/translate.py"] = '''import os
import re
import time
from pathlib import Path

import requests

from .base import BaseAgent
from core.db import now_iso
from core.util import group_paragraphs, lang_code, lang_name, to_srt, to_vtt

SYSTEM_PROMPT = (
    "You are a faithful translator of spoken lectures. Translate from {src} to {dst}.\\n"
    "The input is numbered paragraphs like [1] text. Return the SAME number of paragraphs, "
    "each starting with its number in square brackets, in the same order.\\n"
    "Rules: translate fully; keep Sanskrit verses and proper names in their original form; "
    "keep speaker labels; do not add commentary; if a passage is [inaudible], keep it.\\n"
    "{glossary}"
)
_PARA = re.compile(r"^\\s*\\[(\\d+)\\]\\s*", re.M)


def parse_numbered(text, expected):
    marks = list(_PARA.finditer(text))
    if [int(m.group(1)) for m in marks] != list(range(1, expected + 1)):
        return None
    out = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        out.append(text[m.end():end].strip())
    return out


class TranslateAgent(BaseAgent):
    name = "translate"

    def run(self, languages=None, progress=None, force=False, audio_id=None):
        progress = progress or (lambda m: None)
        cfg = self.cfg["translation"]
        langs = languages or cfg.get("target_languages") or []
        if cfg["provider"] == "none" or not langs:
            return {"done": 0, "skipped": True}
        rows = [r for r in self.db.get_audio_by_status(download_status="done")
                if r["transcription_status"] == "done"
                and (not audio_id or r["audio_id"] == audio_id)]
        done = partial = failed = 0
        for idx, row in enumerate(rows, 1):
            segs = self._load_segments(row["audio_id"])
            if not segs:
                continue
            src = row["language"] or "auto"
            all_ok = True
            for lang in langs:
                if lang_code(lang) == lang_code(src):
                    continue
                if not force and self._has_complete(row["audio_id"], lang):
                    continue
                progress(f"[translate {idx}/{len(rows)}] "
                         f"{row['title'] or row['audio_id']} -> {lang}")
                task = self._task(row["audio_id"], lang)
                try:
                    ok = self._translate_one(row, segs, src, lang)
                    self._task_end(task, "done" if ok else "partial", None)
                    done += ok; partial += (not ok); all_ok &= ok
                except Exception as e:
                    msg = self._scrub(str(e))
                    self._task_end(task, "failed", msg)
                    progress(f"    FAILED: {msg}")
                    failed += 1; all_ok = False
                    if "missing env var" in msg or "Connection" in msg:
                        return {"done": done, "partial": partial,
                                "failed": failed, "error": msg}
            self.db.update_audio(row["audio_id"],
                                 translation_status="done" if all_ok else "partial")
        return {"done": done, "partial": partial, "failed": failed}

    def _translate_one(self, row, segs, src, lang):
        paras = group_paragraphs(segs)
        sources = [" ".join(x["text"].strip() for x in p) for p in paras]
        batch = int(self.cfg["translation"].get("batch_paragraphs", 8))
        out, complete = [], True
        for i in range(0, len(sources), batch):
            chunk = sources[i:i + batch]
            tr = self._translate_batch(chunk, src, lang)
            if tr is None:
                tr = []
                for t in chunk:
                    one = self._translate_batch([t], src, lang)
                    if one is None:
                        tr.append(f"[UNTRANSLATED] {t}"); complete = False
                    else:
                        tr.append(one[0])
            out.extend(tr)
        if any(o.startswith("[UNTRANSLATED]") for o in out):
            complete = False
            self.db.add_flag(row["audio_id"], "translation_incomplete", "warning",
                             f"{lang}: some paragraphs could not be translated")
        paths = self._write(row, lang, paras, out)
        self.db.save_translation(row["audio_id"], lang, "\\n\\n".join(out),
                                 paths, complete=complete)
        return complete

    def _translate_batch(self, paragraphs, src, dst):
        numbered = "\\n".join(f"[{i}] {t}" for i, t in enumerate(paragraphs, 1))
        for attempt in range(3):
            try:
                reply = self._call_llm(numbered, src, dst)
            except requests.RequestException:
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt * 2); continue
            parsed = parse_numbered(reply, len(paragraphs))
            if parsed and all(p for p in parsed):
                return parsed
        return None

    def _glossary(self):
        gp = self.cfg["translation"].get("glossary_file")
        if not gp or not Path(gp).exists():
            return ""
        lines = [ln.strip() for ln in Path(gp).read_text(encoding="utf-8").splitlines()
                 if ln.strip() and not ln.startswith("#")]
        return "Glossary:\\n" + "\\n".join(lines) if lines else ""

    def _call_llm(self, text, src, dst):
        cfg = self.cfg["translation"]
        system = SYSTEM_PROMPT.format(
            src=lang_name(lang_code(src)) if src != "auto" else "the source language",
            dst=dst, glossary=self._glossary())
        if cfg["provider"] == "ollama":
            return self._call_ollama(text, system)
        if cfg["provider"] == "openai-compatible":
            return self._call_openai(text, system)
        raise RuntimeError(f"unknown provider {cfg['provider']}")

    def _call_ollama(self, text, system):
        c = self.cfg["translation"]["ollama"]
        r = requests.post(c["endpoint"].rstrip("/") + "/api/chat", timeout=900, json={
            "model": c["model"], "stream": False,
            "options": {"temperature": 0.2, "num_ctx": 8192},
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": text}]})
        r.raise_for_status()
        return r.json()["message"]["content"].strip()

    def _call_openai(self, text, system):
        c = self.cfg["translation"]["openai"]
        key = os.environ.get(c["api_key_env"])
        if not key:
            raise RuntimeError(f"missing env var {c['api_key_env']}")
        r = requests.post(c["endpoint"].rstrip("/") + "/chat/completions", timeout=600,
                          headers={"Authorization": f"Bearer {key}"},
                          json={"model": c["model"], "temperature": 0.2,
                                "messages": [{"role": "system", "content": system},
                                             {"role": "user", "content": text}]})
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"].strip()

    def _scrub(self, msg):
        key = os.environ.get(self.cfg["translation"]["openai"]["api_key_env"], "")
        return msg.replace(key, "***") if key else msg

    def _load_segments(self, audio_id):
        with self.db.connect(read_only=True) as c:
            r = c.execute("SELECT segments_json FROM Transcripts WHERE audio_id=?",
                          (audio_id,)).fetchone()
        return json.loads(r["segments_json"]) if r and r["segments_json"] else []

    def _has_complete(self, audio_id, lang):
        with self.db.connect(read_only=True) as c:
            r = c.execute("SELECT complete FROM Translations WHERE audio_id=? AND language=?",
                          (audio_id, lang)).fetchone()
        return bool(r and r["complete"])

    def _task(self, audio_id, lang):
        with self.db.connect() as c:
            return c.execute("INSERT INTO TranslationTasks(audio_id,language,status,started_at) "
                             "VALUES(?,?,?,?)", (audio_id, lang, "running", now_iso())).lastrowid

    def _task_end(self, tid, status, err):
        with self.db.connect() as c:
            c.execute("UPDATE TranslationTasks SET status=?,error=?,finished_at=? WHERE id=?",
                      (status, err, now_iso(), tid))

    def _write(self, row, lang, paras, translated):
        import json  # noqa: F401  (already imported via methods)
        aid = row["audio_id"]
        base = Path(self.cfg["paths"]["translations"]) / lang
        base.mkdir(parents=True, exist_ok=True)
        from agents.transcribe import mmss
        body = "\\n\\n".join(f"[{mmss(p[0]['start'])}] {t}"
                            for p, t in zip(paras, translated))
        txt = base / f"{aid}.txt"; txt.write_text(body, encoding="utf-8")
        cues = [{"start": p[0]["start"], "end": p[-1]["end"], "text": t}
                for p, t in zip(paras, translated)]
        (base / f"{aid}.srt").write_text(to_srt(cues), encoding="utf-8")
        (base / f"{aid}.vtt").write_text(to_vtt(cues), encoding="utf-8")
        docx_path = base / f"{aid}.docx"
        try:
            from docx import Document
            d = Document()
            d.add_heading(f"{row['title'] or aid} — {lang} translation", level=1)
            d.add_paragraph("Machine translation of the original transcript.")
            for p, t in zip(paras, translated):
                par = d.add_paragraph()
                par.add_run(f"[{mmss(p[0]['start'])}] ").bold = True
                par.add_run(t)
            d.save(docx_path)
        except Exception:
            docx_path = None
        return {"txt": str(txt), "srt": str(base / f"{aid}.srt"),
                "docx": str(docx_path) if docx_path else None}
'''

# ---------------------------------------------------------------------
# agents/qa.py
# ---------------------------------------------------------------------
FILES["agents/qa.py"] = '''import re
from pathlib import Path

from .base import BaseAgent
from core.util import repetition_ratio


class QAAgent(BaseAgent):
    name = "qa"

    def run(self):
        issues = 0
        report = []
        for row in self.db.get_audio_by_status(download_status="done"):
            if row["transcription_status"] != "done":
                continue
            with self.db.connect(read_only=True) as c:
                t = c.execute("SELECT content, segments_json FROM Transcripts "
                              "WHERE audio_id=? ORDER BY id DESC LIMIT 1",
                              (row["audio_id"],)).fetchone()
            text = (t["content"] if t else "") or ""
            segs = __import__("json").loads(t["segments_json"] or "[]") if t else []
            probs = []
            if len(text) < self.cfg["qa"]["min_transcript_chars"]:
                probs.append("transcript suspiciously short")
            if "\\ufffd" in text:
                probs.append("unicode replacement character present")
            paras = [p.strip() for p in text.splitlines() if p.strip()]
            if len(paras) != len(set(paras)):
                probs.append("duplicate paragraphs")
            if segs and repetition_ratio(segs) > 0.4:
                probs.append("high adjacent-segment repetition")
            if probs:
                issues += 1
                report.append(f"{row['audio_id']}: " + "; ".join(probs))
                for p in probs:
                    self.db.add_flag(row["audio_id"], "qa", "warning", p)
        rp = Path(self.cfg["paths"]["reports"]) / "qa_report.txt"
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text("\\n".join(report) or "No QA issues detected.", encoding="utf-8")
        return {"issues": issues, "report": str(rp)}
'''

# ---------------------------------------------------------------------
# agents/library.py
# ---------------------------------------------------------------------
FILES["agents/library.py"] = '''import json
from pathlib import Path

from .base import BaseAgent


class LibraryAgent(BaseAgent):
    name = "library"

    def run(self):
        rows = self.db.get_audio_by_status()
        manifest = []
        with self.db.connect(read_only=True) as c:
            for row in rows:
                t = c.execute(
                    "SELECT path_txt,path_docx,path_srt,path_vtt,path_json,language "
                    "FROM Transcripts WHERE audio_id=? ORDER BY id DESC LIMIT 1",
                    (row["audio_id"],)).fetchone()
                trs = c.execute(
                    "SELECT language,path_txt,path_docx FROM Translations "
                    "WHERE audio_id=?", (row["audio_id"],)).fetchall()
                manifest.append({
                    "audio_id": row["audio_id"], "title": row["title"],
                    "audio_url": row["audio_url"], "local_audio": row["local_path"],
                    "language": t["language"] if t else None,
                    "transcript": dict(t) if t else None,
                    "translations": [dict(x) for x in trs],
                })
        out = Path(self.cfg["paths"]["reports"]) / "library_manifest.json"
        out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False),
                       encoding="utf-8")
        return {"entries": len(manifest), "manifest": str(out)}
'''

# ---------------------------------------------------------------------
# agents/youtube.py
# ---------------------------------------------------------------------
FILES["agents/youtube.py"] = '''"""YouTube discovery + download agent."""
import hashlib
import threading
from pathlib import Path

from .base import BaseAgent
from core import youtube_db as ydb

AUDIO_FMT_MAP = {
    "best": "bestaudio/best",
    "mp3": "bestaudio/best",
    "m4a": "bestaudio[ext=m4a]/bestaudio/best",
    "wav": "bestaudio/best",
}


class YouTubeAgent(BaseAgent):
    name = "youtube"

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._stop = threading.Event()

    def stop(self):
        self._stop.set()

    def discover(self, urls, progress=None):
        import yt_dlp
        progress = progress or (lambda m: None)
        self._stop.clear()
        out = []
        for url in urls:
            if self._stop.is_set():
                break
            progress(f"[youtube] extracting {url}")
            try:
                with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True,
                                        "extract_flat": True,
                                        "skip_download": True,
                                        "ignoreerrors": True}) as ydl:
                    info = ydl.sanitize_info(ydl.extract_info(url, download=False))
            except Exception as e:
                progress(f"[youtube] failed: {url} -> {e}")
                continue
            if not info:
                continue
            entries = info.get("entries") or []
            if entries:
                pl_id = info.get("id") or "unknown"
                ydb.upsert_playlist(self.db, {
                    "playlist_id": pl_id, "title": info.get("title"),
                    "channel_name": info.get("uploader"),
                    "channel_url": info.get("uploader_url"),
                    "video_count": len(entries),
                })
                for pos, e in enumerate(entries, 1):
                    if not e or not e.get("id"):
                        continue
                    vid = e["id"]
                    rec = {
                        "video_id": vid, "title": e.get("title"),
                        "url": f"https://www.youtube.com/watch?v={vid}",
                        "channel_name": e.get("uploader"),
                        "channel_url": e.get("uploader_url"),
                        "duration": e.get("duration"),
                        "playlist_id": pl_id, "playlist_pos": pos,
                        "thumbnail_url": e.get("thumbnail"),
                    }
                    ydb.upsert_video(self.db, rec); out.append(rec)
                progress(f"[youtube] playlist '{info.get('title')}' -> {len(entries)} entries")
            else:
                vid = info.get("id")
                if not vid:
                    continue
                rec = {
                    "video_id": vid, "title": info.get("title"),
                    "url": info.get("webpage_url") or url,
                    "channel_name": info.get("uploader"),
                    "channel_url": info.get("uploader_url"),
                    "duration": info.get("duration"),
                    "upload_date": info.get("upload_date"),
                    "thumbnail_url": info.get("thumbnail"),
                    "available_subs": list((info.get("subtitles") or {}).keys()),
                }
                ydb.upsert_video(self.db, rec); out.append(rec)
                progress(f"[youtube] video '{info.get('title')}'")
        return {"videos": len(out), "items": out}

    def download(self, video_ids, mode="audio", fmt="best", resolution="1080",
                 progress=None, progress_file=None):
        import yt_dlp
        progress = progress or (lambda m: None)
        progress_file = progress_file or (lambda e: None)
        self._stop.clear()

        cfg = self.cfg.get("youtube", {})
        root = Path(cfg.get("output_dir") or
                    (Path(self.cfg["paths"]["data_root"]) / "YouTubeLibrary"))
        root.mkdir(parents=True, exist_ok=True)

        done = failed = 0
        total = len(video_ids)
        for idx, vid in enumerate(video_ids, 1):
            if self._stop.is_set():
                break
            if cfg.get("skip_existing", True) and ydb.video_downloaded(self.db, vid):
                progress(f"[{idx}/{total}] skip: {vid}")
                continue

            with self.db.connect(read_only=True) as c:
                row = c.execute("SELECT title,playlist_id FROM youtube_videos "
                                "WHERE video_id=?", (vid,)).fetchone()
            title = (row["title"] if row else vid) or vid
            playlist_id = row["playlist_id"] if row else None
            safe = self._safe(title)[:80]

            if playlist_id:
                base = root / "Playlists" / self._safe(playlist_id)
            else:
                base = root / "Individual"
            sub = "Audio" if mode == "audio" else "Video"
            out_dir = base / sub; out_dir.mkdir(parents=True, exist_ok=True)
            meta_dir = base / "Metadata"; meta_dir.mkdir(parents=True, exist_ok=True)
            dl_id = ydb.start_download(self.db, vid, mode, fmt, resolution)

            if mode == "audio":
                ydl_format = AUDIO_FMT_MAP.get(fmt, "bestaudio/best")
                postprocessors = [{"key": "FFmpegExtractAudio",
                                   "preferredcodec": fmt,
                                   "preferredquality": "192"}] if fmt in ("mp3", "m4a", "wav") else []
            else:
                if resolution == "best":
                    ydl_format = "bestvideo+bestaudio/best"
                else:
                    h = resolution.rstrip("p")
                    ydl_format = f"bestvideo[height<={h}]+bestaudio/best[height<={h}]"
                postprocessors = []

            def hook(d, _title=title, _idx=idx, _total=total):
                if self._stop.is_set():
                    raise yt_dlp.utils.DownloadCancelled("stop")
                if d.get("status") == "downloading":
                    pct = 0
                    if d.get("total_bytes"):
                        pct = int(d["downloaded_bytes"] * 100 / d["total_bytes"])
                    elif d.get("total_bytes_estimate"):
                        pct = int(d["downloaded_bytes"] * 100 / d["total_bytes_estimate"])
                    progress_file({"state": "running", "idx": _idx, "total": _total,
                                   "pct": pct, "label": _title,
                                   "received": d.get("downloaded_bytes", 0),
                                   "size": d.get("total_bytes") or
                                           d.get("total_bytes_estimate") or 0})

            opts = {
                "format": ydl_format,
                "outtmpl": str(out_dir / f"{safe} [%(id)s].%(ext)s"),
                "progress_hooks": [hook],
                "quiet": True, "no_warnings": True,
                "retries": int(cfg.get("retry_attempts", 3)),
                "postprocessors": postprocessors,
                "writeinfojson": True,
                "embedmetadata": bool(cfg.get("embed_metadata", True)),
                "writesubtitles": bool(cfg.get("download_subtitles", False)),
                "writeautomaticsub": bool(cfg.get("download_subtitles", False)),
                "subtitleslangs": cfg.get("subtitle_languages", []),
                "subtitlesformat": "srt/vtt/best",
                "paths": {"home": str(out_dir), "temp": str(out_dir / ".tmp")},
            }

            try:
                progress(f"[{idx}/{total}] downloading {title}")
                with yt_dlp.YoutubeDL(opts) as ydl:
                    ydl.download([f"https://www.youtube.com/watch?v={vid}"])
                cands = [p for p in out_dir.glob(f"{safe} [{vid}].*")
                         if p.suffix.lower() in (".mp3", ".m4a", ".wav", ".mp4", ".webm", ".mkv")]
                if not cands:
                    raise RuntimeError("no output file found")
                produced = cands[0]
                meta_files = list(meta_dir.glob(f"{vid}.info.json"))
                audio_id = self._register_audio(vid, title, produced) if (
                    mode == "audio" or produced.suffix.lower() in (".mp3", ".m4a", ".wav")) else None
                ydb.finish_download(
                    self.db, dl_id, status="done",
                    local_audio_path=str(produced) if mode == "audio" else None,
                    local_video_path=str(produced) if mode == "video" else None,
                    local_meta_path=str(meta_files[0]) if meta_files else None,
                    file_size=produced.stat().st_size,
                    sha256=self._sha256(produced), audio_id=audio_id,
                )
                progress(f"[{idx}/{total}] OK {title}")
                done += 1
            except Exception as e:
                ydb.finish_download(self.db, dl_id, status="failed", error=str(e)[:500])
                progress(f"[{idx}/{total}] FAIL {title}: {e}")
                failed += 1
        return {"done": done, "failed": failed, "total": total}

    def _register_audio(self, vid, title, path):
        audio_id = f"yt_{vid}"
        try:
            self.db.upsert_audio({
                "audio_id": audio_id, "title": title,
                "audio_url": f"https://www.youtube.com/watch?v={vid}",
                "source_page": f"https://www.youtube.com/watch?v={vid}",
                "website": "youtube.com",
                "file_type": path.suffix.lstrip(".").lower(),
                "file_size": path.stat().st_size,
                "content_type": "audio/youtube",
            })
            self.db.update_audio(audio_id, local_path=str(path),
                                 download_status="done", sha256=self._sha256(path))
        except Exception as e:
            self.log.warning(f"register_audio failed: {e}")
            return None
        return audio_id

    @staticmethod
    def _safe(s):
        return "".join(ch if ch.isalnum() or ch in "-_ " else "_" for ch in s).strip()[:120]

    @staticmethod
    def _sha256(path):
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
'''

# ---------------------------------------------------------------------
# core/orchestrator.py
# ---------------------------------------------------------------------
FILES["core/orchestrator.py"] = '''import logging
from agents.discovery import DiscoveryAgent
from agents.validation import ValidationAgent
from agents.downloader import DownloadAgent
from agents.preprocess import PreprocessAgent
from agents.transcribe import TranscribeAgent
from agents.translate import TranslateAgent
from agents.qa import QAAgent
from agents.library import LibraryAgent
from agents.youtube import YouTubeAgent


AGENTS = {
    "discovery": DiscoveryAgent,
    "validation": ValidationAgent,
    "download": DownloadAgent,
    "preprocess": PreprocessAgent,
    "transcribe": TranscribeAgent,
    "translate": TranslateAgent,
    "qa": QAAgent,
    "library": LibraryAgent,
    "youtube": YouTubeAgent,
}


class Orchestrator:
    def __init__(self, cfg, db, log):
        self.cfg = cfg
        self.db = db
        self.log = log
        self._instances = {}

    def _tracked(self, name, fn, *a, **k):
        self.db.set_agent_status(name, "Running",
                                 current_task=k.get("audio_id") or "batch")
        try:
            res = fn(*a, **k)
        except BaseException as e:
            self.db.set_agent_status(name, "Failed", last_error=str(e)[:500])
            raise
        err = isinstance(res, dict) and res.get("error")
        needs = isinstance(res, dict) and (res.get("needs_review") or res.get("partial"))
        status = ("Failed" if err else ("Needs Review" if needs else "Completed"))
        self.db.set_agent_status(name, status,
                                 last_summary=str(res)[:500] if res else None,
                                 last_error=str(err)[:500] if err else None)
        return res

    def stop(self, name):
        ag = self.agent(name)
        if hasattr(ag, "stop"):
            ag.stop()
        self.db.set_agent_status(name, "Paused")

    def stop_download(self):
        self.stop("download")

    def stop_transcribe(self):
        self.stop("transcribe")

    def stop_youtube(self):
        self.stop("youtube")

    def agent(self, name):
        if name not in self._instances:
            cls = AGENTS[name]
            self._instances[name] = cls(self.cfg, self.db, self.log.getChild(name))
        return self._instances[name]

    def run_discover(self, urls, progress=None):
        return self._tracked("discovery", self.agent("discovery").run, urls,
                             progress=progress)

    def run_validate(self, progress=None):
        return self._tracked("validation", self.agent("validation").run,
                             progress=progress)

    def run_download(self, urls_file=None, force=False, progress=None,
                     progress_file=None):
        return self._tracked("download", self.agent("download").run,
                             urls_file=urls_file, force=force,
                             progress=progress, progress_file=progress_file)

    def run_preprocess(self, progress=None):
        return self._tracked("preprocess", self.agent("preprocess").run,
                             progress=progress)

    def run_transcribe(self, audio_id=None, progress=None, progress_file=None,
                       language=None, force=False):
        return self._tracked("transcribe", self.agent("transcribe").run,
                             audio_id=audio_id, progress=progress,
                             progress_file=progress_file,
                             language=language, force=force)

    def run_translate(self, languages=None, progress=None, force=False, audio_id=None):
        return self._tracked("translate", self.agent("translate").run,
                             languages=languages, progress=progress,
                             force=force, audio_id=audio_id)

    def run_qa(self):
        return self._tracked("qa", self.agent("qa").run)

    def run_library(self):
        return self._tracked("library", self.agent("library").run)

    def run_youtube_discover(self, urls, progress=None):
        return self._tracked("youtube", self.agent("youtube").discover, urls,
                             progress=progress)

    def run_youtube_download(self, video_ids, mode="audio", fmt="best",
                             resolution="1080", progress=None, progress_file=None):
        return self._tracked("youtube", self.agent("youtube").download, video_ids,
                             mode=mode, fmt=fmt, resolution=resolution,
                             progress=progress, progress_file=progress_file)

    def run_pipeline(self, urls=None, progress=None, progress_file=None):
        out = {}
        if urls:
            out["discovery"] = self.run_discover(urls, progress=progress)
        out["validation"] = self.run_validate(progress=progress)
        out["download"] = self.run_download(progress=progress,
                                            progress_file=progress_file)
        out["preprocess"] = self.run_preprocess(progress=progress)
        out["transcribe"] = self.run_transcribe(progress=progress,
                                                progress_file=progress_file)
        out["translate"] = self.run_translate(progress=progress)
        out["qa"] = self.run_qa()
        out["library"] = self.run_library()
        return out

    def resume_all(self, progress=None, progress_file=None):
        self.db.recover_interrupted()
        return {
            "preprocess": self.run_preprocess(progress=progress),
            "download": self.run_download(progress=progress,
                                          progress_file=progress_file),
            "transcribe": self.run_transcribe(progress=progress,
                                              progress_file=progress_file),
            "translate": self.run_translate(progress=progress),
            "qa": self.run_qa(),
            "library": self.run_library(),
        }
'''

# ---------------------------------------------------------------------
# gui/__init__.py
# ---------------------------------------------------------------------
FILES["gui/__init__.py"] = ""

# ---------------------------------------------------------------------
# gui/youtube_tab.py
# ---------------------------------------------------------------------
FILES["gui/youtube_tab.py"] = '''from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTextEdit, QPushButton,
    QComboBox, QTableWidget, QTableWidgetItem, QHeaderView,
    QProgressBar, QMessageBox,
)


class YouTubeTab(QWidget):
    def __init__(self, window):
        super().__init__()
        self.win = window
        self._discovered = []
        self._build()

    def _build(self):
        v = QVBoxLayout(self)
        v.addWidget(QLabel("YouTube URLs (one per line — video, playlist, or channel):"))
        self.url_in = QTextEdit()
        self.url_in.setPlaceholderText(
            "https://www.youtube.com/playlist?list=...\\n"
            "https://www.youtube.com/watch?v=...")
        v.addWidget(self.url_in, 1)

        row = QHBoxLayout()
        self.btn_discover = QPushButton("Discover")
        self.btn_discover.clicked.connect(self._discover)
        self.btn_clear = QPushButton("Clear")
        self.btn_clear.clicked.connect(self.url_in.clear)
        row.addWidget(self.btn_discover); row.addWidget(self.btn_clear)
        row.addStretch(1); v.addLayout(row)

        v.addWidget(QLabel("Discovered videos:"))
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["", "Title", "Video ID", "Duration", "Status"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        v.addWidget(self.table, 2)

        sel = QHBoxLayout()
        self.btn_all = QPushButton("Select All")
        self.btn_none = QPushButton("Select None")
        self.btn_all.clicked.connect(lambda: self._set_all(True))
        self.btn_none.clicked.connect(lambda: self._set_all(False))
        sel.addWidget(self.btn_all); sel.addWidget(self.btn_none)
        sel.addStretch(1); v.addLayout(sel)

        fmt_row = QHBoxLayout()
        fmt_row.addWidget(QLabel("Mode:"))
        self.mode = QComboBox(); self.mode.addItems(["audio", "video"])
        fmt_row.addWidget(self.mode)
        fmt_row.addWidget(QLabel("Format:"))
        self.fmt = QComboBox(); self.fmt.addItems(["best", "mp3", "m4a", "wav"])
        fmt_row.addWidget(self.fmt)
        fmt_row.addWidget(QLabel("Resolution:"))
        self.res = QComboBox(); self.res.addItems(["best", "2160", "1440", "1080", "720", "480", "360"])
        fmt_row.addWidget(self.res)
        fmt_row.addStretch(1); v.addLayout(fmt_row)

        self.bar = QProgressBar(); self.bar.setRange(0, 100)
        v.addWidget(self.bar)
        self.status = QLabel("(idle)"); v.addWidget(self.status)

        act = QHBoxLayout()
        self.btn_dl = QPushButton("Download Selected")
        self.btn_dl.clicked.connect(self._download)
        act.addWidget(self.btn_dl); act.addStretch(1); v.addLayout(act)

        self.log = QTextEdit(); self.log.setReadOnly(True); v.addWidget(self.log, 1)

    def _discover(self):
        urls = [l.strip() for l in self.url_in.toPlainText().splitlines() if l.strip()]
        if not urls:
            QMessageBox.warning(self, "Input", "Enter at least one URL"); return
        self.log.clear(); self.table.setRowCount(0); self._discovered = []
        self.win._run_bg("youtube", self.win.orch.run_youtube_discover, urls,
                         on_ok=self._after_discover, log_widget=self.log)

    def _after_discover(self, result):
        items = result.get("items", []) if isinstance(result, dict) else []
        self._discovered = items
        self.table.setRowCount(len(items))
        for i, it in enumerate(items):
            cb = QTableWidgetItem()
            cb.setFlags(cb.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            cb.setCheckState(Qt.CheckState.Checked)
            self.table.setItem(i, 0, cb)
            self.table.setItem(i, 1, QTableWidgetItem(it.get("title") or ""))
            self.table.setItem(i, 2, QTableWidgetItem(it.get("video_id") or ""))
            dur = it.get("duration")
            self.table.setItem(i, 3, QTableWidgetItem(
                f"{int(dur)//60}:{int(dur)%60:02d}" if dur else ""))
            self.table.setItem(i, 4, QTableWidgetItem("new"))
        self.log.append(f"discovered {len(items)} video(s)")

    def _set_all(self, state):
        for r in range(self.table.rowCount()):
            it = self.table.item(r, 0)
            if it:
                it.setCheckState(Qt.CheckState.Checked if state else Qt.CheckState.Unchecked)

    def _download(self):
        selected = []
        for r in range(self.table.rowCount()):
            it = self.table.item(r, 0)
            if it and it.checkState() == Qt.CheckState.Checked:
                vid = self.table.item(r, 2).text()
                if vid:
                    selected.append(vid)
        if not selected:
            QMessageBox.warning(self, "Select", "No videos selected"); return
        self.bar.setValue(0); self.status.setText(f"downloading {len(selected)}…")
        self.win._run_bg("youtube", self.win.orch.run_youtube_download, selected,
                         mode=self.mode.currentText(), fmt=self.fmt.currentText(),
                         resolution=self.res.currentText(),
                         on_ok=self._after_download, log_widget=self.log,
                         progress_file_slot=self._on_progress)

    def _on_progress(self, evt):
        if evt.get("state") == "running":
            self.bar.setValue(evt.get("pct", 0))
            self.status.setText(
                f"[{evt.get('idx', 0)}/{evt.get('total', 0)}] "
                f"{evt.get('pct', 0)}% — {evt.get('label', '')}")

    def _after_download(self, r):
        self.status.setText(f"done: {r}")
        self.bar.setValue(100)
'''

# ---------------------------------------------------------------------
# gui/main_window.py
# ---------------------------------------------------------------------
FILES["gui/main_window.py"] = '''import functools
import traceback

from PySide6.QtCore import QThread, Signal, QTimer
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTabWidget,
    QLabel, QLineEdit, QPushButton, QTextEdit, QFileDialog, QListWidget,
    QMessageBox, QGroupBox, QGridLayout, QProgressBar, QComboBox,
    QTableWidget, QTableWidgetItem, QHeaderView,
)

from gui.youtube_tab import YouTubeTab


def safe_slot(method):
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        try:
            return method(self, *args, **kwargs)
        except Exception as e:
            try:
                self.log.error(f"slot {method.__name__} crashed: {e}\\n"
                               + traceback.format_exc())
            except Exception:
                pass
            try:
                QMessageBox.critical(self, "Error",
                                     f"{method.__name__} failed:\\n{e}")
            except Exception:
                pass
            return None
    return wrapper


class Worker(QThread):
    finished_ok = Signal(object)
    failed = Signal(str)
    progress = Signal(str)
    progress_file = Signal(dict)

    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self.fn = fn; self.args = args; self.kwargs = kwargs

    def run(self):
        try:
            import inspect
            sig = inspect.signature(self.fn)
            kwargs = dict(self.kwargs)
            if "progress" in sig.parameters and "progress" not in kwargs:
                kwargs["progress"] = self.progress.emit
            if "progress_file" in sig.parameters and "progress_file" not in kwargs:
                kwargs["progress_file"] = self.progress_file.emit
            result = self.fn(*self.args, **kwargs)
            self.finished_ok.emit(result)
        except Exception as e:
            self.failed.emit(f"{e}\\n{traceback.format_exc()}")


class MainWindow(QMainWindow):
    def __init__(self, cfg, db, orch, log):
        super().__init__()
        self.cfg = cfg; self.db = db; self.orch = orch; self.log = log
        self.setWindowTitle("Audio Intelligence")
        self.resize(1200, 780)

        self._workers = {"discovery": None, "download": None, "transcribe": None,
                         "translate": None, "utility": None, "youtube": None}

        tabs = QTabWidget()
        tabs.addTab(self._dashboard_tab(), "Dashboard")
        tabs.addTab(self._discovery_tab(), "Website Discovery")
        tabs.addTab(self._download_tab(), "Download")
        tabs.addTab(self._transcribe_tab(), "Transcribe")
        tabs.addTab(self._translate_tab(), "Translate")
        tabs.addTab(self._search_tab(), "Search")
        tabs.addTab(self._monitor_tab(), "Agent Monitor")
        tabs.addTab(YouTubeTab(self), "YouTube")
        self.setCentralWidget(tabs)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_monitor)
        self._timer.start(3000)
        self.refresh_dashboard()

    # ---- Dashboard
    def _dashboard_tab(self):
        w = QWidget(); v = QVBoxLayout(w)
        box = QGroupBox("Library statistics"); grid = QGridLayout(box)
        self.dash_labels = {}
        keys = ["websites", "pages", "audio_discovered", "downloaded",
                "valid_urls", "failed_downloads", "transcribed",
                "translated", "needs_review", "pending_tasks"]
        for i, k in enumerate(keys):
            lbl = QLabel("0")
            grid.addWidget(QLabel(k.replace("_", " ").title() + ":"), i, 0)
            grid.addWidget(lbl, i, 1)
            self.dash_labels[k] = lbl
        hrs = QLabel("0")
        grid.addWidget(QLabel("Total Audio Hours:"), len(keys), 0)
        grid.addWidget(hrs, len(keys), 1)
        self.dash_labels["total_audio_hours"] = hrs
        v.addWidget(box)
        btn = QPushButton("Refresh"); btn.clicked.connect(self.refresh_dashboard)
        v.addWidget(btn); v.addStretch(1)
        return w

    @safe_slot
    def refresh_dashboard(self):
        try:
            s = self.db.stats()
            for k, lbl in self.dash_labels.items():
                if k == "total_audio_hours":
                    lbl.setText(f"{s.get('total_duration_sec', 0) / 3600:.1f}")
                else:
                    lbl.setText(str(s.get(k, 0)))
        except Exception as e:
            self.log.debug(f"dashboard refresh skipped: {e}")

    # ---- Discovery
    def _discovery_tab(self):
        w = QWidget(); v = QVBoxLayout(w)
        v.addWidget(QLabel("Enter website URLs (one per line):"))
        self.disc_input = QTextEdit()
        self.disc_input.setPlaceholderText("https://example.com/audio-archive")
        v.addWidget(self.disc_input, 1)
        h = QHBoxLayout()
        self.disc_btn = QPushButton("Start Discovery")
        self.disc_btn.clicked.connect(self._start_discovery)
        open_btn = QPushButton("Open Discovery Folder")
        open_btn.clicked.connect(self._open_discovery_folder)
        h.addWidget(self.disc_btn); h.addWidget(open_btn); h.addStretch(1)
        v.addLayout(h)
        self.disc_log = QTextEdit(); self.disc_log.setReadOnly(True)
        v.addWidget(QLabel("Log:")); v.addWidget(self.disc_log, 1)
        return w

    @safe_slot
    def _start_discovery(self):
        if self._is_busy("discovery"):
            QMessageBox.warning(self, "Busy", "Discovery is running"); return
        urls = [l.strip() for l in self.disc_input.toPlainText().splitlines() if l.strip()]
        if not urls:
            QMessageBox.warning(self, "Input", "Enter at least one URL"); return
        self.disc_log.clear()
        self._run_bg("discovery", self.orch.run_discover, urls,
                     on_ok=self._after_discovery, log_widget=self.disc_log)

    @safe_slot
    def _after_discovery(self, result):
        self.disc_log.append(f"=== Discovery complete: {result} ===")
        self.refresh_dashboard()
        QMessageBox.information(self, "Discovery complete",
                                f"URLs: {result.get('audio_urls', 0)}\\n"
                                f"Pages: {result.get('pages_crawled', 0)}")

    @safe_slot
    def _open_discovery_folder(self):
        import os
        try:
            os.startfile(self.cfg["paths"]["discovery"])
        except Exception as e:
            QMessageBox.warning(self, "Open", str(e))

    # ---- Download
    def _download_tab(self):
        w = QWidget(); v = QVBoxLayout(w)
        row = QHBoxLayout()
        self.dl_file_edit = QLineEdit()
        self.dl_file_edit.setPlaceholderText("Optional audio_links.txt path")
        browse = QPushButton("Browse"); browse.clicked.connect(self._pick_urls_file)
        row.addWidget(self.dl_file_edit, 1); row.addWidget(browse)
        v.addLayout(row)
        self.dl_status = QLabel("(idle)"); v.addWidget(self.dl_status)
        self.dl_bar = QProgressBar(); self.dl_bar.setRange(0, 100); v.addWidget(self.dl_bar)
        h = QHBoxLayout()
        self.dl_btn = QPushButton("Download"); self.dl_btn.clicked.connect(self._start_download)
        self.dl_stop = QPushButton("Stop"); self.dl_stop.setEnabled(False)
        self.dl_stop.clicked.connect(self._stop_download)
        h.addWidget(self.dl_btn); h.addWidget(self.dl_stop); h.addStretch(1)
        v.addLayout(h)
        self.dl_log = QTextEdit(); self.dl_log.setReadOnly(True)
        v.addWidget(self.dl_log, 1)
        return w

    @safe_slot
    def _pick_urls_file(self):
        p, _ = QFileDialog.getOpenFileName(self, "audio_links.txt",
                                            self.cfg["paths"]["discovery"], "TXT (*.txt)")
        if p:
            self.dl_file_edit.setText(p)

    @safe_slot
    def _start_download(self):
        if self._is_busy("download"):
            QMessageBox.warning(self, "Busy", "Download is running"); return
        self.dl_log.clear(); self.dl_bar.setValue(0); self.dl_status.setText("(starting…)")
        self.dl_btn.setEnabled(False); self.dl_stop.setEnabled(True)
        self._run_bg("download", self.orch.run_download,
                     urls_file=self.dl_file_edit.text().strip() or None,
                     on_ok=self._after_download, on_fail=self._download_failed,
                     log_widget=self.dl_log,
                     progress_file_slot=self._on_download_progress)

    @safe_slot
    def _stop_download(self):
        self.dl_log.append("[download] stop requested")
        self.dl_stop.setEnabled(False)
        self.orch.stop_download()

    @safe_slot
    def _on_download_progress(self, evt):
        s = evt.get("state")
        if s == "running":
            self.dl_bar.setValue(evt.get("pct", 0))
            self.dl_status.setText(
                f"{evt.get('label', '')} — {evt.get('pct', 0)}%")
        elif s == "ok":
            self.dl_bar.setValue(100); self.dl_status.setText(f"done: {evt.get('label', '')}")
        elif s == "fail":
            self.dl_status.setText(f"FAILED: {evt.get('label', '')}")

    @safe_slot
    def _after_download(self, r):
        self.dl_log.append(f"=== Download complete: {r} ===")
        self.dl_btn.setEnabled(True); self.dl_stop.setEnabled(False)
        self.refresh_dashboard()

    @safe_slot
    def _download_failed(self, msg):
        self.dl_log.append(f"[ERROR] {msg}")
        self.dl_btn.setEnabled(True); self.dl_stop.setEnabled(False)

    # ---- Transcribe
    def _transcribe_tab(self):
        w = QWidget(); v = QVBoxLayout(w)
        v.addWidget(QLabel("Transcribe downloaded audio (isolated worker process)"))
        row = QHBoxLayout()
        row.addWidget(QLabel("Language:"))
        self.tr_lang = QComboBox()
        self.tr_lang.addItems(["auto", "English", "Kannada", "Hindi", "Sanskrit",
                               "Telugu", "Tamil", "Malayalam", "Bengali",
                               "Marathi", "Gujarati"])
        row.addWidget(self.tr_lang); row.addStretch(1)
        v.addLayout(row)
        self.tr_status = QLabel("(idle)"); v.addWidget(self.tr_status)
        self.tr_bar = QProgressBar(); self.tr_bar.setRange(0, 100); v.addWidget(self.tr_bar)
        h = QHBoxLayout()
        self.tr_btn = QPushButton("Start Transcription")
        self.tr_btn.clicked.connect(self._start_transcribe)
        self.tr_stop = QPushButton("Stop after current")
        self.tr_stop.setEnabled(False); self.tr_stop.clicked.connect(self._stop_transcribe)
        h.addWidget(self.tr_btn); h.addWidget(self.tr_stop); h.addStretch(1)
        v.addLayout(h)
        self.tr_log = QTextEdit(); self.tr_log.setReadOnly(True)
        v.addWidget(self.tr_log, 1)
        return w

    @safe_slot
    def _start_transcribe(self):
        if self._is_busy("transcribe"):
            QMessageBox.warning(self, "Busy", "Transcription running"); return
        self.tr_log.clear(); self.tr_bar.setValue(0); self.tr_status.setText("(starting…)")
        self.tr_btn.setEnabled(False); self.tr_stop.setEnabled(True)
        self._run_bg("transcribe", self.orch.run_transcribe,
                     language=self.tr_lang.currentText(),
                     on_ok=self._after_transcribe,
                     on_fail=self._transcribe_failed,
                     log_widget=self.tr_log,
                     progress_file_slot=self._on_transcribe_progress)

    @safe_slot
    def _stop_transcribe(self):
        self.tr_log.append("[transcribe] stop requested")
        self.tr_stop.setEnabled(False)
        self.orch.stop_transcribe()

    @safe_slot
    def _on_transcribe_progress(self, evt):
        if evt.get("state") == "running":
            self.tr_bar.setValue(evt.get("pct", 0))
            self.tr_status.setText(
                f"[{evt.get('idx', 0)}/{evt.get('total', 0)}] {evt.get('pct', 0)}% "
                f"— {evt.get('label', '')}")

    @safe_slot
    def _after_transcribe(self, r):
        self.tr_log.append(f"=== Transcription complete: {r} ===")
        self.tr_btn.setEnabled(True); self.tr_stop.setEnabled(False)
        self.refresh_dashboard()

    @safe_slot
    def _transcribe_failed(self, msg):
        self.tr_log.append(f"[ERROR] {msg}")
        self.tr_btn.setEnabled(True); self.tr_stop.setEnabled(False)

    # ---- Translate
    def _translate_tab(self):
        w = QWidget(); v = QVBoxLayout(w)
        v.addWidget(QLabel("Select target languages:"))
        self.lang_list = QListWidget()
        self.lang_list.setSelectionMode(QListWidget.MultiSelection)
        for name in ["English", "Hindi", "Kannada", "Sanskrit", "Telugu",
                     "Tamil", "Malayalam", "Bengali", "Marathi", "Gujarati"]:
            self.lang_list.addItem(name)
        v.addWidget(self.lang_list, 1)
        btn = QPushButton("Start Translation"); btn.clicked.connect(self._start_translate)
        v.addWidget(btn)
        self.tl_log = QTextEdit(); self.tl_log.setReadOnly(True)
        v.addWidget(self.tl_log, 1)
        return w

    @safe_slot
    def _start_translate(self):
        if self._is_busy("translate"):
            QMessageBox.warning(self, "Busy", "Translation running"); return
        langs = [x.text() for x in self.lang_list.selectedItems()]
        if not langs:
            QMessageBox.warning(self, "Languages", "Select at least one"); return
        self.tl_log.clear()
        self._run_bg("translate", self.orch.run_translate, languages=langs,
                     on_ok=lambda r: self.tl_log.append(f"=== Translation: {r} ==="),
                     log_widget=self.tl_log)

    # ---- Search
    def _search_tab(self):
        w = QWidget(); v = QVBoxLayout(w)
        row = QHBoxLayout()
        self.q_edit = QLineEdit()
        self.q_edit.setPlaceholderText("Search transcripts (FTS5)")
        btn = QPushButton("Search"); btn.clicked.connect(self._do_search)
        row.addWidget(self.q_edit, 1); row.addWidget(btn)
        v.addLayout(row)
        self.q_out = QTextEdit(); self.q_out.setReadOnly(True)
        v.addWidget(self.q_out, 1)
        return w

    @safe_slot
    def _do_search(self):
        q = self.q_edit.text().strip()
        if not q:
            return
        try:
            rows = self.db.search_transcripts(q, limit=100)
            self.q_out.clear()
            if not rows:
                self.q_out.setPlainText("(no matches)"); return
            for r in rows:
                self.q_out.append(f"[{r['audio_id']}] ({r['language']}) - {r['snip']}")
        except Exception as e:
            self.q_out.setPlainText(f"Search error: {e}")

    # ---- Monitor
    def _monitor_tab(self):
        w = QWidget(); v = QVBoxLayout(w)
        self.mon_table = QTableWidget(0, 5)
        self.mon_table.setHorizontalHeaderLabels(
            ["Agent", "Status", "Task", "Last result", "Last error"])
        self.mon_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        v.addWidget(self.mon_table, 1)
        v.addWidget(QLabel("Review flags:"))
        self.mon_flags = QTextEdit(); self.mon_flags.setReadOnly(True)
        v.addWidget(self.mon_flags, 1)
        return w

    @safe_slot
    def _refresh_monitor(self):
        try:
            rows = self.db.agent_statuses()
            self.mon_table.setRowCount(len(rows))
            for i, r in enumerate(rows):
                for j, k in enumerate(("agent", "status", "current_task",
                                        "last_summary", "last_error")):
                    self.mon_table.setItem(i, j, QTableWidgetItem(str(r[k] or "")))
            with self.db.connect(read_only=True) as c:
                fl = c.execute("SELECT f.audio_id, a.title, f.kind, f.severity, f.detail "
                               "FROM ReviewFlags f LEFT JOIN AudioFiles a "
                               "USING(audio_id) WHERE f.resolved=0 "
                               "ORDER BY f.id DESC LIMIT 200").fetchall()
            self.mon_flags.setPlainText("\\n".join(
                f"[{r['severity']}] {r['title'] or r['audio_id']}: "
                f"{r['kind']} - {r['detail']}" for r in fl))
        except Exception as e:
            self.log.debug(f"monitor refresh skipped: {e}")

    # ---- Worker plumbing
    def _is_busy(self, tab):
        w = self._workers.get(tab)
        return bool(w and w.isRunning())

    @safe_slot
    def _run_bg(self, tab, fn, *args, on_ok=None, on_fail=None,
                log_widget=None, progress_file_slot=None, **kwargs):
        if self._is_busy(tab):
            QMessageBox.warning(self, "Busy", f"{tab} is running"); return
        if log_widget:
            log_widget.append(f"running {fn.__name__}...")
        w = Worker(fn, *args, **kwargs)
        if on_ok:
            w.finished_ok.connect(on_ok)
        if on_fail:
            w.failed.connect(on_fail)
        if log_widget:
            w.progress.connect(log_widget.append)
            w.failed.connect(lambda m: log_widget.append(f"[ERROR] {m}"))
            w.finished_ok.connect(lambda r: log_widget.append(f"done: {r}"))
        if progress_file_slot:
            w.progress_file.connect(progress_file_slot)
        w.failed.connect(lambda m: self.log.error(f"worker error [{tab}]: {m}"))
        self._workers[tab] = w
        w.start()
'''

# ---------------------------------------------------------------------
# scripts/transcribe_worker.py
# ---------------------------------------------------------------------
FILES["scripts/transcribe_worker.py"] = '''"""Child process that runs Faster-Whisper in isolation."""
import json
import sys
import traceback
from pathlib import Path


def main():
    if len(sys.argv) < 2:
        print(json.dumps({"ok": False, "error": "missing job path"}))
        sys.exit(2)
    real_stdout = sys.stdout
    sys.stdout = sys.stderr
    job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    mode = job.get("mode", "transcribe")
    try:
        from faster_whisper import WhisperModel
        import ctranslate2  # noqa: F401
        model = WhisperModel(
            job["model_size"], device=job.get("device", "cpu"),
            compute_type=job.get("compute_type", "int8"),
            download_root=job.get("models_root"),
            local_files_only=not job.get("download_allowed", True),
        )
        if mode == "download":
            real_stdout.write(json.dumps({"ok": True}) + "\\n")
            real_stdout.flush(); sys.exit(0)

        import inspect
        params = set(inspect.signature(model.transcribe).parameters)
        kw = dict(beam_size=job.get("beam_size", 5),
                  vad_filter=job.get("vad_filter", True),
                  language=job.get("language"),
                  task="transcribe",
                  condition_on_previous_text=job.get("condition_on_previous_text", False),
                  temperature=[0.0, 0.2, 0.4], no_speech_threshold=0.6,
                  initial_prompt=job.get("initial_prompt") or None)
        if job.get("vad_filter"):
            kw["vad_parameters"] = {"min_silence_duration_ms": 500}
        if job.get("word_timestamps"):
            kw["word_timestamps"] = True
        start_at = job.get("start_at", 0.0) or 0.0
        if start_at and "clip_timestamps" in params:
            kw["clip_timestamps"] = [start_at]
        if job.get("language") is None and job.get("multilingual") and "multilingual" in params:
            kw["multilingual"] = True
        kw = {k: v for k, v in kw.items() if k in params}

        seg_iter, info = model.transcribe(job["audio_path"], **kw)
        with open(job["segments_out_path"], "w", encoding="utf-8") as f:
            for s in seg_iter:
                f.write(json.dumps({"start": round(s.start, 2),
                                    "end": round(s.end, 2),
                                    "text": s.text,
                                    "avg_logprob": round(getattr(s, "avg_logprob", 0.0), 3),
                                    "no_speech_prob": round(getattr(s, "no_speech_prob", 0.0), 3),
                                    }, ensure_ascii=False) + "\\n")

        real_stdout.write(json.dumps({
            "ok": True,
            "info": {"language": info.language,
                     "language_probability": round(info.language_probability, 3),
                     "duration": getattr(info, "duration", None)},
        }) + "\\n")
        real_stdout.flush(); sys.exit(0)
    except Exception as e:
        real_stdout.write(json.dumps({"ok": False, "error": str(e),
                                      "trace": traceback.format_exc()}) + "\\n")
        real_stdout.flush(); sys.exit(1)


if __name__ == "__main__":
    main()
'''

# ---------------------------------------------------------------------
# main.py
# ---------------------------------------------------------------------
FILES["main.py"] = '''try:
    import ctranslate2  # noqa: F401
except ImportError:
    pass

import os
import argparse
import sys
import json
import logging
import traceback
import subprocess
import tempfile
from pathlib import Path

from core.config import load_config
from core.paths import ensure_dirs
from core.db import Database
from core.logging_setup import setup_logging
from core.orchestrator import Orchestrator
from core.youtube_db import ensure_youtube_schema


def _install_excepthook(log):
    def hook(exc_type, exc_value, exc_tb):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb); return
        text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        try:
            log.critical("Uncaught:\\n%s", text)
        except Exception:
            pass
        try:
            if log.handlers:
                cf = Path(log.handlers[0].baseFilename).parent / "last_crash.log"
            else:
                cf = Path.cwd() / "last_crash.log"
            cf.write_text(text, encoding="utf-8")
        except Exception:
            pass
    sys.excepthook = hook


def _install_qt_message_handler(cfg, log):
    try:
        from PySide6.QtCore import qInstallMessageHandler
    except Exception:
        return
    qlog = Path(cfg["paths"]["logs"]) / "qt_fatal.log"
    qlog.parent.mkdir(parents=True, exist_ok=True)
    def handler(mode, ctx, msg):
        try:
            log.error(f"[Qt mode={mode}] {msg}")
        except Exception:
            pass
        try:
            with open(qlog, "a", encoding="utf-8") as f:
                f.write(f"[Qt mode={mode}] {msg}\\n")
        except Exception:
            pass
    qInstallMessageHandler(handler)


def _install_qt_plugin_path():
    try:
        import PySide6
    except ImportError:
        return
    d = os.path.dirname(PySide6.__file__)
    p = os.path.join(d, "plugins", "platforms")
    if os.path.isdir(p):
        os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = p
        os.environ["QT_PLUGIN_PATH"] = os.path.join(d, "plugins")


def build():
    cfg = load_config()
    ensure_dirs(cfg)
    log = setup_logging(cfg)
    db = Database(cfg["paths"]["database"])
    db.recover_interrupted()
    ensure_youtube_schema(db)
    orch = Orchestrator(cfg, db, log)
    return cfg, db, orch, log


def cli(cmd, args, log):
    cfg, db, orch, _ = build()
    try:
        if cmd == "discover":
            print(orch.run_discover(args.urls or []))
        elif cmd == "validate":
            print(orch.run_validate())
        elif cmd == "preprocess":
            print(orch.run_preprocess())
        elif cmd == "backup":
            import time as _t
            print(db.backup(str(Path(cfg["paths"]["database"]).parent /
                                f"backup_{_t.strftime('%Y%m%d_%H%M%S')}.db")))
        elif cmd == "download-model":
            tcfg = cfg["transcription"]
            with tempfile.NamedTemporaryFile(mode="w", suffix=".json",
                                              delete=False, encoding="utf-8") as jf:
                json.dump({"mode": "download",
                           "model_size": tcfg["model_size"],
                           "device": tcfg["device"],
                           "compute_type": tcfg["compute_type"],
                           "models_root": cfg["paths"].get("models"),
                           "download_allowed": True}, jf)
                job = jf.name
            worker = Path(__file__).resolve().parent / "scripts" / "transcribe_worker.py"
            try:
                r = subprocess.run([sys.executable, str(worker), job],
                                   capture_output=True, text=True)
                print("model ready" if r.returncode == 0
                      else f"download failed:\\n{r.stderr}")
            finally:
                Path(job).unlink(missing_ok=True)
        elif cmd == "download":
            print(orch.run_download(urls_file=args.file, force=args.force))
        elif cmd == "transcribe":
            print(orch.run_transcribe(audio_id=args.audio_id,
                                      language=args.language, force=args.force))
        elif cmd == "translate":
            print(orch.run_translate(languages=args.languages))
        elif cmd == "qa":
            print(orch.run_qa())
        elif cmd == "library":
            print(orch.run_library())
        elif cmd == "resume":
            print(orch.resume_all())
        elif cmd == "pipeline":
            print(orch.run_pipeline(urls=args.urls))
        elif cmd == "stats":
            print(db.stats())
        elif cmd == "search":
            for r in db.search_transcripts(args.query):
                print(dict(r))
        elif cmd == "youtube-discover":
            print(orch.run_youtube_discover(args.urls))
        elif cmd == "youtube-download":
            print(orch.run_youtube_download(args.video_ids, mode=args.mode,
                                            fmt=args.fmt, resolution=args.resolution))
        else:
            print(f"Unknown command: {cmd}")
    except Exception:
        log.exception(f"CLI '{cmd}' failed"); raise


def gui():
    _install_qt_plugin_path()
    from PySide6.QtWidgets import QApplication
    from gui.main_window import MainWindow
    cfg, db, orch, log = build()
    _install_excepthook(log)
    _install_qt_message_handler(cfg, log)
    app = QApplication(sys.argv)
    win = MainWindow(cfg, db, orch, log)
    win.show()
    sys.exit(app.exec())


def main():
    p = argparse.ArgumentParser("audio-intelligence")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("gui")

    d = sub.add_parser("discover"); d.add_argument("urls", nargs="+")
    dl = sub.add_parser("download"); dl.add_argument("--file", default=None); dl.add_argument("--force", action="store_true")
    t = sub.add_parser("transcribe"); t.add_argument("--audio-id", default=None); t.add_argument("--language", default=None); t.add_argument("--force", action="store_true")
    tl = sub.add_parser("translate"); tl.add_argument("--languages", nargs="*", default=None)
    for c in ("validate", "preprocess", "backup", "download-model", "qa",
              "library", "resume", "stats"):
        sub.add_parser(c)
    s = sub.add_parser("search"); s.add_argument("query")
    pp = sub.add_parser("pipeline"); pp.add_argument("--urls", nargs="*", default=None)

    y1 = sub.add_parser("youtube-discover"); y1.add_argument("urls", nargs="+")
    y2 = sub.add_parser("youtube-download"); y2.add_argument("video_ids", nargs="+")
    y2.add_argument("--mode", default="audio"); y2.add_argument("--fmt", default="best")
    y2.add_argument("--resolution", default="1080")

    args = p.parse_args()
    if not args.cmd or args.cmd == "gui":
        gui()
    else:
        _, _, _, pre_log = build()
        cli(args.cmd, args, pre_log)


if __name__ == "__main__":
    main()
'''

# ---------------------------------------------------------------------
# scripts — BAT and PS1 launchers
# ---------------------------------------------------------------------
FILES["scripts/AudioIntelligence.bat"] = '''@echo off
cd /d "%~dp0\\.."
set PYTHONUNBUFFERED=1
set PYTHONFAULTHANDLER=1
set HF_HUB_DISABLE_SYMLINKS_WARNING=1
python main.py gui
if errorlevel 1 (
    echo.
    echo === Exit code %errorlevel% ===
    echo See Data\\Logs\\app.log
    pause
)
'''

FILES["scripts/01_Setup.bat"] = '''@echo off
cd /d "%~dp0\\.."
where python >nul 2>nul || (echo Python not found & pause & exit /b 1)

echo === Bosch Artifactory Setup ===
echo External PyPI (pypi.org) is not reachable on this corporate network.
echo Please enter your Bosch credentials for Artifactory:
set /p "ART_USER=Bosch Username (e.g. anu9rng): "
set /p "ART_PASS=Bosch Password / API Token: "

echo Upgrading pip using Bosch Artifactory...
python -m pip install --index-url "https://%ART_USER%:%ART_PASS%@rb-artifactory.bosch.com/artifactory/api/pypi/python-virtual/simple" --upgrade pip

echo Installing requirements using Bosch Artifactory...
python -m pip install --index-url "https://%ART_USER%:%ART_PASS%@rb-artifactory.bosch.com/artifactory/api/pypi/python-virtual/simple" -r requirements.txt || (echo pip failed & pause & exit /b 1)

echo Done. Run: scripts\\AudioIntelligence.bat
pause
'''

FILES["scripts/02_Discover_Audio.bat"] = '''@echo off
cd /d "%~dp0\\.."
python main.py discover %*
pause
'''

FILES["scripts/03_Download_Audio.bat"] = '''@echo off
cd /d "%~dp0\\.."
python main.py download
pause
'''

FILES["scripts/04_Transcribe_Audio.bat"] = '''@echo off
cd /d "%~dp0\\.."
python main.py transcribe
pause
'''

FILES["scripts/05_Translate_Transcripts.bat"] = '''@echo off
cd /d "%~dp0\\.."
python main.py translate --languages English Hindi Kannada
pause
'''

FILES["scripts/06_Resume_All_Tasks.bat"] = '''@echo off
cd /d "%~dp0\\.."
python main.py resume
pause
'''

FILES["scripts/07_System_Diagnostics.ps1"] = '''$ErrorActionPreference = "Continue"
Write-Host "=== Diagnostics ===" -ForegroundColor Cyan
Write-Host "`nPython:"
try { python --version } catch { Write-Host "  MISSING" -ForegroundColor Red }
Write-Host "`nFFmpeg:"
try { (Get-Command ffmpeg -ErrorAction Stop).Source } catch { Write-Host "  Not on PATH" }
$root = Split-Path -Parent $PSScriptRoot
Write-Host "`nProject files:"
@("main.py","config.yaml","requirements.txt") | ForEach-Object {
    $p = Join-Path $root $_
    if (Test-Path $p) { Write-Host "  OK  $_" -ForegroundColor Green }
    else { Write-Host "  MISSING  $_" -ForegroundColor Red }
}
Write-Host "`nDatabase:"
$db = Join-Path $root "Data\\Database\\audio_intel.db"
if (Test-Path $db) { Write-Host "  $db" } else { Write-Host "  Not created yet" }
Write-Host "`nLogs:"
$ld = Join-Path $root "Data\\Logs"
if (Test-Path $ld) {
    Get-ChildItem $ld -File | Sort-Object LastWriteTime -Descending |
        Select-Object -First 5 | ForEach-Object { Write-Host "  $($_.Name)  $($_.LastWriteTime)" }
    $crash = Join-Path $ld "last_crash.log"
    if (Test-Path $crash) {
        Write-Host "`nLast crash:" -ForegroundColor Red
        Get-Content $crash -Tail 20 | ForEach-Object { Write-Host "  $_" }
    }
}
Write-Host "`nDisk:"
Get-PSDrive -PSProvider FileSystem | Where-Object { $_.Used -ne $null } |
    ForEach-Object { Write-Host ("  {0}: {1:N1} GB free" -f $_.Name, ($_.Free/1GB)) }
'''

FILES["scripts/08_YouTube_Downloads.bat"] = '''@echo off
cd /d "%~dp0\\.."
echo Paste a YouTube playlist or video URL:
set /p URL=
python main.py youtube-discover "%URL%"
pause
'''

FILES["scripts/09_YouTube_Playlist_Discovery.bat"] = '''@echo off
cd /d "%~dp0\\.."
echo Discover only (no download). Paste URL:
set /p URL=
python main.py youtube-discover "%URL%"
pause
'''

# ---------------------------------------------------------------------
# tests/test_core.py
# ---------------------------------------------------------------------
FILES["tests/__init__.py"] = ""
FILES["tests/test_core.py"] = '''import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.db import Database
from core.util import (normalize_url, is_audio_path, lang_code, lang_name,
                      to_srt, repetition_ratio)


def make_db():
    tmp = tempfile.mkdtemp()
    return Database(os.path.join(tmp, "test.db"))


def test_upsert_dedup():
    db = make_db()
    rec = {"audio_id": "abc", "audio_url": "https://x/a.mp3", "title": "a",
           "source_page": "https://x/", "website": "x", "file_type": "mp3"}
    id1 = db.upsert_audio(rec)
    id2 = db.upsert_audio(rec)
    assert id1 == id2


def test_search_fts():
    db = make_db()
    db.upsert_audio({"audio_id": "a1", "audio_url": "https://x/a1.mp3",
                     "title": "a1", "source_page": "https://x/",
                     "website": "x", "file_type": "mp3"})
    db.save_transcript("a1", "en", "The quick brown fox jumps over the lazy dog")
    hits = db.search_transcripts("brown")
    assert len(hits) == 1
    assert hits[0]["audio_id"] == "a1"


def test_stats():
    db = make_db()
    s = db.stats()
    assert s["audio_discovered"] == 0
    assert s["transcribed"] == 0


def test_normalize_url():
    a = normalize_url("https://X.com/path?b=2&a=1")
    b = normalize_url("https://x.com/path?a=1&b=2")
    assert a == b
    assert normalize_url("http://example.com:80/x") == "http://example.com/x"


def test_is_audio_path():
    assert is_audio_path("https://x/a.mp3")
    assert is_audio_path("https://x/a.flac")
    assert not is_audio_path("https://x/a.html")


def test_lang_code():
    assert lang_code("Kannada") == "kn"
    assert lang_code("kn") == "kn"
    assert lang_code("auto") is None
    assert lang_name("kn") == "Kannada"


def test_srt():
    out = to_srt([{"start": 0.0, "end": 1.5, "text": "hello"}])
    assert "00:00:00,000 --> 00:00:01,500" in out
    assert "hello" in out


def test_repetition():
    segs = [{"text": "a"}, {"text": "a"}, {"text": "b"}]
    assert repetition_ratio(segs) > 0
'''

# ---------------------------------------------------------------------
# README.md and .gitignore
# ---------------------------------------------------------------------
FILES["README.md"] = """# Audio Intelligence

Multi-agent website audio discovery, YouTube downloading, transcription,
translation, and searchable library.

## First-time setup

    pip install -r requirements.txt
    python main.py download-model
    scripts\\AudioIntelligence.bat

`python main.py download-model` fetches the faster-whisper `small` model (~500 MB).
Without it, transcribe will refuse to run until the model is present or
`transcription.allow_model_download: true` is set in config.yaml.

## CLI

    python main.py discover <url> [...]
    python main.py download
    python main.py transcribe [--language Kannada]
    python main.py translate --languages English Hindi Kannada
    python main.py youtube-discover <url>
    python main.py youtube-download <videoId> [--mode audio --fmt mp3]
    python main.py search <query>
    python main.py stats
    python main.py backup
    python main.py resume

## Layout

    Data/
      Discovery/             website crawl outputs (audio_links.*)
      AudioLibrary/Original/ downloaded website audio
      YouTubeLibrary/        YouTube audio/video/metadata
      Transcripts/<Language> transcripts per language
      Translations/<Language> translated transcripts
      Database/audio_intel.db
      Logs/app.log, last_crash.log

## Transcription isolation

Whisper runs in `scripts/transcribe_worker.py` as a child process. If
CTranslate2 crashes (Windows access violation), only the child dies; the GUI
survives and the file is marked failed for retry.

## Known limitations

- Translation requires Ollama running locally or an OpenAI-compatible endpoint.
- Speaker diarization is not implemented.
- Long-audio (>1hr) chunking relies on Whisper's internal streaming; explicit
  sentence-boundary splitting for very long files is not yet wired.
- The YouTube tab discovers playlists and downloads video/audio, but does not
  yet have a queue-resume button or subtitle-only mode panel.
"""

FILES[".gitignore"] = """__pycache__/
*.pyc
*.pyo
Data/
.venv/
venv/
.pytest_cache/
*.bak.*
"""


# =====================================================================
# Installer
# =====================================================================

def write_file(root: Path, rel: str, content: str) -> bool:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    return True


def verify(root: Path, rel: str) -> bool:
    p = root / rel
    r = subprocess.run([sys.executable, "-m", "py_compile", str(p)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print(f"  COMPILE ERROR {rel}:\n{r.stderr}")
        return False
    return True


def build_zip(root: Path) -> Path:
    zp = root.parent / f"AudioIntelligence_full_{TIMESTAMP}.zip"
    skip_dirs = {"__pycache__", ".git", ".venv", "venv", ".pytest_cache",
                 "Data", "AudioLibrary", "YouTubeLibrary", "Models"}
    skip_suffixes = {".pyc", ".pyo", ".db", ".db-wal", ".db-shm", ".part", ".tmp"}
    n = 0
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as zf:
        for dp, dns, fns in os.walk(root):
            dns[:] = [d for d in dns if d not in skip_dirs]
            for name in fns:
                if ".bak." in name:
                    continue
                if any(name.endswith(s) for s in skip_suffixes):
                    continue
                full = Path(dp) / name
                zf.write(full, full.relative_to(root.parent))
                n += 1
    print(f"  ZIP: {zp}  ({n} files)")
    return zp


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--no-zip", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    print(f"Target: {root}")

    if root.exists():
        entries = [p for p in root.iterdir()
                   if p.name not in ("install_full_project.py",)]
        if entries and not args.force:
            print(f"Directory not empty ({len(entries)} entries). "
                  f"Use --force to overwrite.")
            sys.exit(1)
    root.mkdir(parents=True, exist_ok=True)

    if args.dry_run:
        print(f"Would write {len(FILES)} files")
        for rel in FILES:
            print(f"  {rel}")
        return

    print(f"\nWriting {len(FILES)} files…")
    failures = []
    for rel, content in FILES.items():
        write_file(root, rel, content)
        if rel.endswith(".py"):
            if verify(root, rel):
                print(f"  OK  {rel}")
            else:
                failures.append(rel)
        else:
            print(f"  OK  {rel}")

    # Empty data folders so first-run works
    for d in ("Data/Discovery", "Data/Database", "Data/Logs",
              "Data/AudioLibrary/Original", "Data/AudioLibrary/Processed",
              "Data/Transcripts", "Data/Translations", "Data/Subtitles",
              "Data/Reports", "Data/Models", "Data/YouTubeLibrary"):
        (root / d).mkdir(parents=True, exist_ok=True)

    print("\n" + "=" * 60)
    if failures:
        print(f"FAILED to compile {len(failures)} file(s): {failures}")
        print("Fix them, then re-run without --force to retry only the rest.")
        sys.exit(1)

    print("SUCCESS — project created.")
    print("\nNext steps:")
    print(f"  cd /d {root}")
    print("  pip install -r requirements.txt")
    print("  python main.py download-model")
    print("  scripts\\AudioIntelligence.bat")
    print("\nCLI checks:")
    print("  python -c \"import yt_dlp; print('yt-dlp', yt_dlp.version.__version__)\"")
    print("  python -m pytest tests\\test_core.py -q")

    if not args.no_zip:
        print("\nBuilding ZIP…")
        try:
            build_zip(root)
        except Exception as e:
            print(f"ZIP failed: {e}")


if __name__ == "__main__":
    main()