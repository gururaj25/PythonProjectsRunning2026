from pathlib import Path


# ============================================================
# FOLDERS
# ============================================================

INPUT_FOLDER = Path(r"E:\GURURAJ\Projects\Python\Examples_Audio\Working_AudiTranscription\AudioFiles")
OUTPUT_FOLDER = Path(r"E:\GURURAJ\Projects\Python\Examples_Audio\Working_AudiTranscription\Transcriptions")

TERMINOLOGY_FILE = (
    Path(__file__).parent
    / "terminology"
    / "iskcon_terms.txt"
)


# ============================================================
# OLLAMA
# ============================================================

OLLAMA_URL = "http://localhost:11434/api/generate"

# Change to qwen3.5:9b, qwen2.5:14b, etc. if installed.
OLLAMA_MODEL = "mistral"

OLLAMA_TIMEOUT = 1800

OLLAMA_TEMPERATURE = 0.15


# ============================================================
# WHISPER
# ============================================================

# Primary quality model
WHISPER_MODEL_SIZE = "large-v3"

# Screening model for two-pass mode
FAST_MODEL_SIZE = "small"

DEVICE = "cpu"

COMPUTE_TYPE = "int8"

BEAM_SIZE = 5

LANGUAGE = None


# ============================================================
# TWO PASS MODE
# ============================================================

TWO_PASS_ENABLED = True

# If fast-pass confidence is below this,
# perform the large-v3 pass.
LANGUAGE_CONFIDENCE_THRESHOLD = 0.80

# If transcript is suspicious, run quality pass.
QUALITY_THRESHOLD = 75


# ============================================================
# VAD
# ============================================================

VAD_FILTER = True

VAD_MIN_SILENCE_MS = 500


# ============================================================
# TRANSCRIPTION QUALITY
# ============================================================

MIN_SEGMENT_DURATION = 0.20

MAX_SHORT_SEGMENT_RATIO = 0.30

REPETITION_THRESHOLD = 0.20

MIN_LANGUAGE_CONFIDENCE = 0.60


# ============================================================
# SUMMARY
# ============================================================

SUMMARY_ENABLED = True

SUMMARY_CHUNK_CHARS = 18000


# ============================================================
# OUTPUT
# ============================================================

SAVE_SRT = True

SAVE_JSON = True

SAVE_DOCX = True

SAVE_QUALITY_REPORT = True

SKIP_COMPLETED = True


# ============================================================
# SUPPORTED AUDIO
# ============================================================

SUPPORTED_EXTENSIONS = {
    ".mp3",
    ".wav",
    ".m4a",
    ".mp4",
    ".flac",
    ".aac",
    ".ogg",
    ".webm",
}