import os
import json
import time
import logging
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Optional

import requests

from tqdm import tqdm
from faster_whisper import WhisperModel

from docx import Document
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT

import config


# ============================================================
# LOGGING
# ============================================================

config.OUTPUT_FOLDER.mkdir(
    parents=True,
    exist_ok=True
)

LOG_FILE = (
    config.OUTPUT_FOLDER
    / "transcription_pipeline.log"
)

logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

console = logging.StreamHandler()

console.setLevel(logging.INFO)

logging.getLogger().addHandler(console)

logger = logging.getLogger(__name__)


# ============================================================
# LANGUAGE NAMES
# ============================================================

LANGUAGE_NAMES = {
    "en": "English",
    "kn": "Kannada",
    "hi": "Hindi",
    "ta": "Tamil",
    "te": "Telugu",
    "ml": "Malayalam",
    "sa": "Sanskrit",
    "mr": "Marathi",
    "gu": "Gujarati",
    "bn": "Bengali",
    "pa": "Punjabi",
    "or": "Odia",
    "ur": "Urdu",
}


def language_name(code):

    if not code:
        return "Unknown"

    return LANGUAGE_NAMES.get(
        code.lower(),
        code
    )


# ============================================================
# MODEL MANAGER
# ============================================================

class ModelManager:

    def __init__(self):

        self.models = {}

    def get_model(self, model_size):

        if model_size in self.models:

            return self.models[model_size]

        logger.info(
            "Loading Faster-Whisper model: %s",
            model_size
        )

        model = WhisperModel(
            model_size,
            device=config.DEVICE,
            compute_type=config.COMPUTE_TYPE,
        )

        self.models[model_size] = model

        logger.info(
            "Model loaded: %s | device=%s | compute=%s",
            model_size,
            config.DEVICE,
            config.COMPUTE_TYPE,
        )

        return model


MODEL_MANAGER = ModelManager()


# ============================================================
# HELPERS
# ============================================================

def format_timestamp(seconds):

    milliseconds = int(
        (seconds % 1) * 1000
    )

    total_seconds = int(seconds)

    hours = total_seconds // 3600

    minutes = (
        total_seconds % 3600
    ) // 60

    secs = total_seconds % 60

    return (
        f"{hours:02d}:"
        f"{minutes:02d}:"
        f"{secs:02d},"
        f"{milliseconds:03d}"
    )


def safe_filename(name):

    invalid_chars = '<>:"/\\|?*'

    for char in invalid_chars:

        name = name.replace(
            char,
            "_"
        )

    return name.strip()


def save_txt(path, content):

    with open(
        path,
        "w",
        encoding="utf-8"
    ) as f:

        f.write(content)


def save_json(path, data):

    with open(
        path,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            data,
            f,
            ensure_ascii=False,
            indent=2
        )


def save_docx(
    path,
    title,
    content
):

    doc = Document()

    heading = doc.add_heading(
        title,
        level=1
    )

    heading.alignment = (
        WD_PARAGRAPH_ALIGNMENT.CENTER
    )

    for paragraph in content.split("\n"):

        doc.add_paragraph(
            paragraph
        )

    doc.save(path)


def save_srt(path, segments):

    with open(
        path,
        "w",
        encoding="utf-8"
    ) as f:

        for index, segment in enumerate(
            segments,
            start=1
        ):

            f.write(
                f"{index}\n"
            )

            f.write(
                f"{format_timestamp(segment['start'])}"
                " --> "
                f"{format_timestamp(segment['end'])}\n"
            )

            f.write(
                segment["text"].strip()
            )

            f.write("\n\n")


# ============================================================
# FIND FILES
# ============================================================

def find_audio_files(
    input_folder=None
):

    input_folder = (
        input_folder
        or config.INPUT_FOLDER
    )

    files_found = []

    for root, dirs, files in os.walk(
        input_folder
    ):

        for filename in files:

            extension = (
                Path(filename)
                .suffix
                .lower()
            )

            if extension in config.SUPPORTED_EXTENSIONS:

                files_found.append(
                    Path(root)
                    / filename
                )

    return sorted(files_found)


# ============================================================
# TRANSCRIPTION
# ============================================================

def transcribe_audio(
    audio_path,
    model_size=None,
    language=None,
    progress_callback=None
):

    model_size = (
        model_size
        or config.WHISPER_MODEL_SIZE
    )

    logger.info(
        "Transcription started | file=%s | model=%s",
        audio_path,
        model_size
    )

    start_time = time.time()

    model = MODEL_MANAGER.get_model(
        model_size
    )

    kwargs = {

        "beam_size":
            config.BEAM_SIZE,

        "vad_filter":
            config.VAD_FILTER,

        "word_timestamps":
            False,

        "condition_on_previous_text":
            True,
    }

    if language:

        kwargs["language"] = language

    if config.VAD_FILTER:

        kwargs["vad_parameters"] = {

            "min_silence_duration_ms":
                config.VAD_MIN_SILENCE_MS
        }

    segments_generator, info = (
        model.transcribe(
            str(audio_path),
            **kwargs
        )
    )

    segments = []

    text_parts = []

    count = 0

    for segment in segments_generator:

        text = segment.text.strip()

        if not text:

            continue

        data = {

            "id":
                len(segments),

            "start":
                round(
                    segment.start,
                    3
                ),

            "end":
                round(
                    segment.end,
                    3
                ),

            "duration":
                round(
                    segment.end
                    - segment.start,
                    3
                ),

            "text":
                text,
        }

        segments.append(data)

        text_parts.append(text)

        count += 1

        if progress_callback:

            progress_callback(
                count
            )

    transcription = (
        " ".join(text_parts)
        .strip()
    )

    processing_seconds = (
        time.time()
        - start_time
    )

    metadata = {

        "language":
            info.language,

        "language_name":
            language_name(
                info.language
            ),

        "language_probability":
            getattr(
                info,
                "language_probability",
                None
            ),

        "duration_seconds":
            getattr(
                info,
                "duration",
                None
            ),

        "duration_after_vad_seconds":
            getattr(
                info,
                "duration_after_vad",
                None
            ),

        "processing_seconds":
            round(
                processing_seconds,
                2
            ),

        "model":
            model_size,

        "device":
            config.DEVICE,

        "compute_type":
            config.COMPUTE_TYPE,

        "beam_size":
            config.BEAM_SIZE,

        "segment_count":
            len(segments),

        "word_count":
            len(
                transcription.split()
            ),

        "character_count":
            len(transcription),
    }

    logger.info(
        "Transcription complete | "
        "language=%s | confidence=%.3f | segments=%d",
        info.language,
        getattr(
            info,
            "language_probability",
            0
        ),
        len(segments)
    )

    return (
        transcription,
        segments,
        metadata
    )


# ============================================================
# QUALITY ANALYSIS
# ============================================================

def calculate_quality(
    transcription,
    segments,
    metadata
):

    score = 100

    reasons = []

    confidence = (
        metadata.get(
            "language_probability"
        )
        or 0
    )

    # --------------------------------------------------------
    # Language confidence
    # --------------------------------------------------------

    if confidence < 0.60:

        score -= 20

        reasons.append(
            "Low language detection confidence"
        )

    elif confidence < 0.80:

        score -= 10

        reasons.append(
            "Moderate language detection confidence"
        )


    # --------------------------------------------------------
    # Empty transcript
    # --------------------------------------------------------

    if not transcription:

        return {

            "score": 0,

            "grade": "FAILED",

            "reasons": [
                "Empty transcription"
            ],

            "recommendation":
                "RETRANSCRIBE",
        }


    # --------------------------------------------------------
    # Segment analysis
    # --------------------------------------------------------

    segment_count = len(
        segments
    )

    if segment_count == 0:

        score -= 50

        reasons.append(
            "No segments detected"
        )

    else:

        short_segments = sum(
            1
            for s in segments
            if s["duration"]
            < config.MIN_SEGMENT_DURATION
        )

        short_ratio = (
            short_segments
            / segment_count
        )

        if short_ratio > 0.30:

            score -= 15

            reasons.append(
                "High ratio of very short segments"
            )


    # --------------------------------------------------------
    # Repetition analysis
    # --------------------------------------------------------

    words = re.findall(
        r"\S+",
        transcription.lower()
    )

    if len(words) >= 20:

        counts = Counter(words)

        repeated = sum(
            count - 1
            for count in counts.values()
            if count > 1
        )

        repetition_ratio = (
            repeated
            / len(words)
        )

        if repetition_ratio > 0.40:

            score -= 20

            reasons.append(
                "High word repetition"
            )

        elif repetition_ratio > 0.25:

            score -= 10

            reasons.append(
                "Moderate word repetition"
            )


    # --------------------------------------------------------
    # Very short transcript
    # --------------------------------------------------------

    duration = (
        metadata.get(
            "duration_seconds"
        )
        or 0
    )

    word_count = len(words)

    if duration > 600 and word_count < 50:

        score -= 25

        reasons.append(
            "Transcript unusually short for audio duration"
        )


    # --------------------------------------------------------
    # Final score
    # --------------------------------------------------------

    score = max(
        0,
        min(
            100,
            int(score)
        )
    )

    if score >= 90:

        grade = "EXCELLENT"

    elif score >= 80:

        grade = "GOOD"

    elif score >= 70:

        grade = "ACCEPTABLE"

    elif score >= 50:

        grade = "SUSPICIOUS"

    else:

        grade = "POOR"


    if score >= config.QUALITY_THRESHOLD:

        recommendation = (
            "GOOD — no retranscription required"
        )

    else:

        recommendation = (
            "REVIEW / RETRANSCRIPTION RECOMMENDED"
        )


    return {

        "score":
            score,

        "grade":
            grade,

        "language_confidence":
            round(
                confidence,
                4
            ),

        "segment_count":
            segment_count,

        "word_count":
            word_count,

        "character_count":
            len(transcription),

        "reasons":
            reasons,

        "recommendation":
            recommendation,
    }


# ============================================================
# TWO PASS TRANSCRIPTION
# ============================================================

def two_pass_transcription(
    audio_path,
    progress_callback=None
):

    # --------------------------------------------------------
    # PASS 1
    # --------------------------------------------------------

    logger.info(
        "PASS 1 — fast multilingual screening"
    )

    fast_text, fast_segments, fast_metadata = (
        transcribe_audio(
            audio_path,
            model_size=config.FAST_MODEL_SIZE,
            language=config.LANGUAGE,
            progress_callback=progress_callback
        )
    )

    fast_quality = calculate_quality(
        fast_text,
        fast_segments,
        fast_metadata
    )

    confidence = (
        fast_metadata.get(
            "language_probability"
        )
        or 0
    )

    should_run_quality = (

        confidence
        < config.LANGUAGE_CONFIDENCE_THRESHOLD

        or

        fast_quality["score"]
        < config.QUALITY_THRESHOLD
    )

    # --------------------------------------------------------
    # PASS 2
    # --------------------------------------------------------

    if should_run_quality:

        logger.info(
            "PASS 1 requires quality transcription"
        )

        logger.info(
            "PASS 2 — large-v3"
        )

        final_text, final_segments, final_metadata = (
            transcribe_audio(
                audio_path,
                model_size=config.WHISPER_MODEL_SIZE,
                language=None,
                progress_callback=progress_callback
            )
        )

        final_quality = calculate_quality(
            final_text,
            final_segments,
            final_metadata
        )

        final_metadata["two_pass"] = True

        final_metadata["fast_pass"] = {
            "model":
                config.FAST_MODEL_SIZE,

            "language":
                fast_metadata.get(
                    "language"
                ),

            "language_probability":
                fast_metadata.get(
                    "language_probability"
                ),

            "quality_score":
                fast_quality["score"],
        }

        return (
            final_text,
            final_segments,
            final_metadata,
            final_quality
        )


    # --------------------------------------------------------
    # Fast pass sufficient
    # --------------------------------------------------------

    logger.info(
        "PASS 1 quality sufficient — "
        "large-v3 not required"
    )

    fast_metadata["two_pass"] = True

    fast_metadata["quality_pass_skipped"] = True

    return (
        fast_text,
        fast_segments,
        fast_metadata,
        fast_quality
    )


# ============================================================
# TEXT CHUNKING
# ============================================================

def chunk_text(
    text,
    max_chars=None
):

    max_chars = (
        max_chars
        or config.SUMMARY_CHUNK_CHARS
    )

    words = text.split()

    chunks = []

    current = []

    current_length = 0

    for word in words:

        length = len(word) + 1

        if (
            current
            and
            current_length + length
            > max_chars
        ):

            chunks.append(
                " ".join(current)
            )

            current = []

            current_length = 0

        current.append(word)

        current_length += length

    if current:

        chunks.append(
            " ".join(current)
        )

    return chunks


# ============================================================
# TERMINOLOGY
# ============================================================

def load_terminology():

    if not config.TERMINOLOGY_FILE.exists():

        return []

    terms = []

    with open(
        config.TERMINOLOGY_FILE,
        "r",
        encoding="utf-8"
    ) as f:

        for line in f:

            line = line.strip()

            if (
                line
                and
                not line.startswith("#")
            ):

                terms.append(line)

    return terms


ISKCON_TERMS = load_terminology()


def terminology_instruction():

    if not ISKCON_TERMS:

        return ""

    terms = "\n".join(
        f"- {term}"
        for term in ISKCON_TERMS
    )

    return f"""

IMPORTANT TERMINOLOGY PRESERVATION

The following terms are important.

Do not casually translate,
replace or normalize them:

{terms}

If the transcript contains an obvious
variant/spelling of one of these terms,
preserve the canonical terminology
where the meaning is clear.

If uncertain, preserve the original
transcribed form and explicitly indicate
uncertainty rather than inventing a correction.
"""


# ============================================================
# OLLAMA
# ============================================================

SUMMARY_PROMPT = """
You are an expert multilingual transcription analyst
specializing in Indian spiritual lectures.

The source may contain:

English
Kannada
Hindi
Tamil
Telugu
Sanskrit
Malayalam
mixed Indian languages.

Your task is to understand and organize
the speaker's actual content.

STRICT RULES:

1. Never invent information.

2. Never fabricate quotations.

3. Never fabricate Sanskrit verses.

4. Preserve names of people.

5. Preserve places.

6. Preserve scripture names.

7. Preserve Sanskrit terminology.

8. Preserve mantras.

9. Preserve philosophical concepts.

10. If something is unclear in the transcript,
say that it is unclear.

11. Do not convert uncertain words into
confident statements.

12. Distinguish speaker statements from
your own organizational interpretation.

13. Do not add external information.

14. Output in English.

15. Where useful, preserve the original
Indian-language/Sanskrit term in brackets.

16. Do not "correct" Sanskrit quotations
unless the transcript itself clearly provides
the correct wording.

17. Do not remove devotional or philosophical
context.

Create:

# Detailed Summary

# Key Points

# Important Teachings

# Names and Personalities

# Scriptures / Books Mentioned

# Sanskrit Verses / Mantras

# Stories and Examples

# Technical / Philosophical Concepts

# Actionable Insights

# Topic Timeline

# Speaker's Main Message

# Conclusion
"""


def call_ollama(prompt):

    payload = {

        "model":
            config.OLLAMA_MODEL,

        "prompt":
            prompt,

        "stream":
            False,

        "options": {

            "temperature":
                config.OLLAMA_TEMPERATURE
        }
    }

    try:

        response = requests.post(
            config.OLLAMA_URL,
            json=payload,
            timeout=config.OLLAMA_TIMEOUT
        )

        response.raise_for_status()

        data = response.json()

        return data.get(
            "response",
            ""
        ).strip()

    except Exception as exc:

        logger.exception(
            "Ollama request failed"
        )

        return (
            "SUMMARY GENERATION FAILED\n\n"
            f"{exc}"
        )


# ============================================================
# SUMMARY
# ============================================================

def summarize_transcription(
    text,
    progress_callback=None
):

    chunks = chunk_text(text)

    logger.info(
        "Summary chunks: %d",
        len(chunks)
    )

    summaries = []

    terminology = terminology_instruction()

    for index, chunk in enumerate(
        chunks,
        start=1
    ):

        if progress_callback:

            progress_callback(
                index,
                len(chunks)
            )

        prompt = (
            SUMMARY_PROMPT
            + terminology
            + "\n\n"
            + f"TRANSCRIPTION CHUNK "
              f"{index} OF {len(chunks)}:\n\n"
            + chunk
        )

        summary = call_ollama(
            prompt
        )

        summaries.append(
            summary
        )

    if len(summaries) == 1:

        return summaries[0]

    combined = "\n\n".join(
        f"--- CHUNK {i + 1} ---\n{s}"
        for i, s
        in enumerate(summaries)
    )

    final_prompt = f"""
You are consolidating multiple summaries
from one long multilingual lecture.

Create one coherent final knowledge report.

STRICT RULES:

- Do not invent information.
- Remove duplication.
- Preserve all important teachings.
- Preserve Sanskrit terminology.
- Preserve verses only when they occurred
  in the source summaries.
- Preserve names.
- Preserve scripture references.
- Preserve uncertainty.
- Do not introduce external facts.

{terminology_instruction()}

Use:

# Detailed Summary

# Key Points

# Important Teachings

# Names and Personalities

# Scriptures / Books

# Sanskrit Verses / Mantras

# Stories and Examples

# Technical / Philosophical Concepts

# Actionable Insights

# Topic Timeline

# Main Message

# Final Conclusion


SOURCE SUMMARIES:

{combined}
"""

    return call_ollama(
        final_prompt
    )


# ============================================================
# QUALITY REPORT
# ============================================================

def quality_report_text(
    audio_path,
    metadata,
    quality
):

    duration = (
        metadata.get(
            "duration_seconds"
        )
        or 0
    )

    hours = int(
        duration // 3600
    )

    minutes = int(
        (duration % 3600)
        // 60
    )

    seconds = int(
        duration % 60
    )

    bar_length = 20

    filled = int(
        quality["score"]
        / 100
        * bar_length
    )

    bar = (
        "█" * filled
        +
        "░" *
        (bar_length - filled)
    )

    return f"""
TRANSCRIPTION QUALITY REPORT
============================

FILE:
{audio_path.name}

Language:
{language_name(metadata.get("language"))}

Language code:
{metadata.get("language")}

Language confidence:
{metadata.get("language_probability", 0):.3f}

Duration:
{hours:02d}:{minutes:02d}:{seconds:02d}

Model:
{metadata.get("model")}

Device:
{metadata.get("device")}

Compute type:
{metadata.get("compute_type")}

Processing time:
{metadata.get("processing_seconds")} seconds

Segments:
{quality["segment_count"]}

Words:
{quality["word_count"]}

Characters:
{quality["character_count"]}


QUALITY
-------

{bar} {quality["score"]}%


Grade:
{quality["grade"]}


Recommendation:
{quality["recommendation"]}


Quality observations:
"""

    + "\n".join(
        f"- {reason}"
        for reason in quality["reasons"]
    )


# ============================================================
# PROCESS ONE FILE
# ============================================================

def process_file(
    audio_path,
    output_root=None,
    two_pass=None,
    summary_enabled=None,
    progress_callback=None
):

    output_root = (
        output_root
        or config.OUTPUT_FOLDER
    )

    two_pass = (
        config.TWO_PASS_ENABLED
        if two_pass is None
        else two_pass
    )

    summary_enabled = (
        config.SUMMARY_ENABLED
        if summary_enabled is None
        else summary_enabled
    )

    base_name = safe_filename(
        audio_path.stem
    )

    output_dir = (
        output_root
        / base_name
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    transcript_file = (
        output_dir
        / f"{base_name}_transcription.txt"
    )

    if (
        config.SKIP_COMPLETED
        and transcript_file.exists()
    ):

        logger.info(
            "Skipping completed: %s",
            audio_path
        )

        return {
            "status":
                "skipped",

            "output_dir":
                output_dir
        }

    try:

        logger.info(
            "=================================================="
        )

        logger.info(
            "PROCESSING: %s",
            audio_path
        )

        # ----------------------------------------------------
        # TRANSCRIPTION
        # ----------------------------------------------------

        if two_pass:

            (
                transcription,
                segments,
                metadata,
                quality
            ) = two_pass_transcription(
                audio_path,
                progress_callback
            )

        else:

            (
                transcription,
                segments,
                metadata
            ) = transcribe_audio(
                audio_path,
                model_size=config.WHISPER_MODEL_SIZE,
                language=config.LANGUAGE,
                progress_callback=progress_callback
            )

            quality = calculate_quality(
                transcription,
                segments,
                metadata
            )

        # ----------------------------------------------------
        # Source metadata
        # ----------------------------------------------------

        metadata.update({

            "source_file":
                str(audio_path),

            "source_filename":
                audio_path.name,

            "processed_at":
                datetime.now().isoformat(),

            "output_folder":
                str(output_dir),

            "transcription_characters":
                len(transcription),

            "transcription_words":
                len(
                    transcription.split()
                ),

            "two_pass_enabled":
                two_pass,

            "quality_score":
                quality["score"],

            "quality_grade":
                quality["grade"],
        })

        # ----------------------------------------------------
        # TXT
        # ----------------------------------------------------

        save_txt(
            transcript_file,
            transcription
        )

        # ----------------------------------------------------
        # DOCX
        # ----------------------------------------------------

        if config.SAVE_DOCX:

            save_docx(
                output_dir
                / f"{base_name}_transcription.docx",

                "Transcription",

                transcription
            )

        # ----------------------------------------------------
        # SRT
        # ----------------------------------------------------

        if config.SAVE_SRT:

            save_srt(
                output_dir
                / f"{base_name}.srt",

                segments
            )

        # ----------------------------------------------------
        # JSON
        # ----------------------------------------------------

        if config.SAVE_JSON:

            save_json(
                output_dir
                / f"{base_name}_metadata.json",

                metadata
            )

            save_json(
                output_dir
                / f"{base_name}_transcript.json",

                {
                    "metadata":
                        metadata,

                    "quality":
                        quality,

                    "segments":
                        segments,

                    "transcription":
                        transcription,
                }
            )

        # ----------------------------------------------------
        # QUALITY
        # ----------------------------------------------------

        if config.SAVE_QUALITY_REPORT:

            report = quality_report_text(
                audio_path,
                metadata,
                quality
            )

            save_txt(
                output_dir
                / f"{base_name}_quality.txt",

                report
            )

        # ----------------------------------------------------
        # SUMMARY
        # ----------------------------------------------------

        summary = ""

        if summary_enabled:

            logger.info(
                "Generating AI summary..."
            )

            summary = summarize_transcription(
                transcription
            )

            save_txt(
                output_dir
                / f"{base_name}_summary.txt",

                summary
            )

            if config.SAVE_DOCX:

                save_docx(
                    output_dir
                    / f"{base_name}_summary.docx",

                    "AI Summary",

                    summary
                )

        logger.info(
            "Completed successfully: %s",
            audio_path
        )

        return {

            "status":
                "completed",

            "output_dir":
                output_dir,

            "transcription":
                transcription,

            "segments":
                segments,

            "metadata":
                metadata,

            "quality":
                quality,

            "summary":
                summary,
        }

    except Exception as exc:

        logger.exception(
            "ERROR processing %s",
            audio_path
        )

        error_file = (
            output_dir
            / f"{base_name}_ERROR.txt"
        )

        save_txt(
            error_file,
            str(exc)
        )

        return {

            "status":
                "error",

            "output_dir":
                output_dir,

            "error":
                str(exc)
        }


# ============================================================
# BATCH PROCESSING
# ============================================================

def process_all():

    logger.info(
        "Starting multilingual transcription pipeline"
    )

    audio_files = find_audio_files()

    logger.info(
        "Found %d audio/video files",
        len(audio_files)
    )

    if not audio_files:

        logger.warning(
            "No supported files found"
        )

        return

    results = []

    for audio_path in tqdm(
        audio_files,
        desc="Processing files"
    ):

        result = process_file(
            audio_path
        )

        results.append(
            result
        )

    logger.info(
        "ALL FILES PROCESSED"
    )

    return results


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":

    process_all()