
import sys
import time
from pathlib import Path

import av
from faster_whisper import WhisperModel


# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_DIR = Path(__file__).resolve().parent
AUDIO_DIR = PROJECT_DIR / "AudioFiles"
OUTPUT_DIR = PROJECT_DIR / "Transcriptions"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Find first MP3 recursively
mp3_files = sorted(AUDIO_DIR.rglob("*.mp3"))

if not mp3_files:
    raise FileNotFoundError(
        f"No MP3 files found under: {AUDIO_DIR}"
    )

AUDIO_PATH = mp3_files[0]

OUTPUT_PATH = OUTPUT_DIR / "_V3.4_SMOKE_TEST.txt"


# ============================================================
# HEADER
# ============================================================

print("=" * 70)
print("AUDIO TRANSCRIPTION V3.4 - FINAL REAL MP3 TEST")
print("=" * 70)
print()
print("Python:", sys.executable)
print("Audio:", AUDIO_PATH)
print("Output:", OUTPUT_PATH)
print()


# ============================================================
# TEST 1 - DIRECT PyAV COMPATIBILITY
# ============================================================

print("=" * 70)
print("TEST 1 - DIRECT PyAV REAL MP3 TEST")
print("=" * 70)
print()
print("Testing:")
print("av.open(file, mode='r', metadata_errors='ignore')")
print()

decode_start = time.time()

container = None

try:

    container = av.open(
        str(AUDIO_PATH),
        mode="r",
        metadata_errors="ignore",
    )

    print("SUCCESS: av.open accepted metadata_errors='ignore'")
    print()

    audio_streams = [
        stream
        for stream in container.streams
        if stream.type == "audio"
    ]

    if not audio_streams:
        raise RuntimeError(
            "No audio stream found"
        )

    stream = audio_streams[0]

    print("Audio stream information")
    print("-" * 40)

    print(
        "Codec:",
        stream.codec_context.name
    )

    print(
        "Sample rate:",
        stream.codec_context.sample_rate
    )

    # PyAV 18 uses .layout rather than .ch_layout
    try:
        channel_layout = stream.codec_context.layout
    except AttributeError:
        channel_layout = "Unknown"

    print(
        "Channels:",
        channel_layout
    )

    print()

    # --------------------------------------------------------
    # REAL FRAME DECODE
    # --------------------------------------------------------

    frame_count = 0

    print("Decoding real MP3 audio frames...")

    for frame in container.decode(audio=0):

        frame_count += 1

        if frame_count >= 10:
            break

    if frame_count == 0:
        raise RuntimeError(
            "PyAV opened the MP3 but decoded zero audio frames."
        )

    print(
        "Decoded frames:",
        frame_count
    )

    print()
    print("PYAV REAL MP3 TEST PASSED")

    print(
        "PyAV elapsed:",
        round(
            time.time() - decode_start,
            2
        ),
        "seconds",
    )

    print()

finally:

    if container is not None:
        container.close()


# ============================================================
# TEST 2 - FASTER-WHISPER SMALL MODEL
# ============================================================

print("=" * 70)
print("TEST 2 - FASTER-WHISPER SMALL MODEL")
print("=" * 70)
print()

model_start = time.time()

model = WhisperModel(
    "small",
    device="cpu",
    compute_type="int8",
)

model_load_time = time.time() - model_start

print(
    "Faster-Whisper model loaded successfully"
)

print(
    "Model load time:",
    round(model_load_time, 2),
    "seconds",
)

print()


# ============================================================
# TEST 3 - FIRST 60 SECONDS
# ============================================================

print("=" * 70)
print("TEST 3 - REAL MP3 TRANSCRIPTION")
print("=" * 70)
print()
print("Processing FIRST 60 SECONDS.")
print("The complete lecture will NOT be processed.")
print()

transcription_start = time.time()

segments, info = model.transcribe(
    str(AUDIO_PATH),
    beam_size=5,
    vad_filter=True,
    condition_on_previous_text=True,
    clip_timestamps=[0, 60],
)

results = []

for segment in segments:

    text = segment.text.strip()

    if text:

        results.append(
            {
                "start": round(
                    segment.start,
                    2
                ),
                "end": round(
                    segment.end,
                    2
                ),
                "text": text,
            }
        )


transcription_time = (
    time.time() - transcription_start
)


print(
    "Detected language:",
    info.language
)

print(
    "Language probability:",
    round(
        info.language_probability,
        4
    ),
)

print(
    "Segments:",
    len(results)
)

print(
    "Transcription time:",
    round(
        transcription_time,
        2
    ),
    "seconds",
)

print()


if not results:

    raise RuntimeError(
        "Faster-Whisper returned no transcription text."
    )


# ============================================================
# SAVE RESULT
# ============================================================

lines = []

lines.append(
    "Audio Transcription V3.4 Smoke Test"
)

lines.append(
    "=" * 60
)

lines.append(
    f"Audio: {AUDIO_PATH}"
)

lines.append(
    f"Detected language: {info.language}"
)

lines.append(
    "Language probability: "
    f"{info.language_probability:.4f}"
)

lines.append(
    f"Segments: {len(results)}"
)

lines.append(
    f"Model load time: "
    f"{model_load_time:.2f} seconds"
)

lines.append(
    f"Transcription time: "
    f"{transcription_time:.2f} seconds"
)

lines.append("")

lines.append(
    "FIRST 60 SECONDS"
)

lines.append(
    "-" * 60
)

lines.append("")


for item in results:

    lines.append(
        f"[{item['start']:.2f} - "
        f"{item['end']:.2f}] "
        f"{item['text']}"
    )


OUTPUT_PATH.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8",
)


# ============================================================
# SUCCESS
# ============================================================

print("=" * 70)
print("REAL MP3 TRANSCRIPTION SUCCESS")
print("=" * 70)
print()

print(
    "Audio:",
    AUDIO_PATH
)

print(
    "Output:",
    OUTPUT_PATH
)

print(
    "Detected language:",
    info.language
)

print(
    "Language probability:",
    round(
        info.language_probability,
        4
    ),
)

print(
    "Segments:",
    len(results)
)

print(
    "Transcription time:",
    round(
        transcription_time,
        2
    ),
    "seconds"
)

print()

print(
    "Smoke test completed successfully."
)

print("=" * 70)

