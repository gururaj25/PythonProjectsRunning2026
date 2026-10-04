import tempfile
from pathlib import Path

import streamlit as st

import config
from audio_transcriber import (
    process_file,
    LANGUAGE_NAMES,
)


# ============================================================
# PAGE
# ============================================================

st.set_page_config(
    page_title="Multilingual Audio Transcriber",
    page_icon="🎙️",
    layout="wide",
)


st.title(
    "🎙️ Multilingual Audio Transcription & AI Knowledge Pack"
)

st.caption(
    "Faster-Whisper + Ollama | "
    "English • Kannada • Hindi • Tamil • Telugu • Sanskrit"
)


# ============================================================
# SIDEBAR
# ============================================================

st.sidebar.header(
    "Configuration"
)

model_mode = st.sidebar.selectbox(
    "Transcription Mode",
    [
        "Two-Pass Automatic",
        "large-v3",
        "medium",
        "small",
        "base",
    ],
    index=0,
)

summary_enabled = st.sidebar.checkbox(
    "Generate AI Summary",
    value=True
)

two_pass = (
    model_mode
    == "Two-Pass Automatic"
)


# ============================================================
# FILE UPLOAD
# ============================================================

uploaded_file = st.file_uploader(
    "Upload audio/video file",
    type=[
        "mp3",
        "wav",
        "m4a",
        "mp4",
        "flac",
        "aac",
        "ogg",
        "webm",
    ]
)


# ============================================================
# PROCESS
# ============================================================

if uploaded_file:

    st.success(
        f"Selected: {uploaded_file.name}"
    )

    if st.button(
        "🚀 Start Processing",
        type="primary"
    ):

        temp_dir = Path(
            tempfile.mkdtemp()
        )

        input_file = (
            temp_dir
            / uploaded_file.name
        )

        with open(
            input_file,
            "wb"
        ) as f:

            f.write(
                uploaded_file.getbuffer()
            )

        progress = st.progress(
            0
        )

        status = st.empty()

        if (
            model_mode
            not in [
                "Two-Pass Automatic"
            ]
        ):

            config.WHISPER_MODEL_SIZE = (
                model_mode
            )

        status.info(
            "Starting transcription..."
        )

        result = process_file(
            input_file,
            output_root=config.OUTPUT_FOLDER,
            two_pass=two_pass,
            summary_enabled=summary_enabled,
        )

        progress.progress(
            100
        )

        # ====================================================
        # RESULT
        # ====================================================

        if result["status"] == "completed":

            st.success(
                "Processing completed successfully."
            )

            metadata = result[
                "metadata"
            ]

            quality = result[
                "quality"
            ]

            # ------------------------------------------------
            # METRICS
            # ------------------------------------------------

            col1, col2, col3, col4 = st.columns(4)

            with col1:

                st.metric(
                    "Language",
                    LANGUAGE_NAMES.get(
                        metadata.get(
                            "language"
                        ),
                        metadata.get(
                            "language"
                        )
                    )
                )

            with col2:

                st.metric(
                    "Confidence",
                    f"{metadata.get('language_probability', 0):.2%}"
                )

            with col3:

                st.metric(
                    "Quality",
                    f"{quality['score']}%"
                )

            with col4:

                st.metric(
                    "Segments",
                    quality[
                        "segment_count"
                    ]
                )

            # ------------------------------------------------
            # QUALITY
            # ------------------------------------------------

            st.subheader(
                "Quality Assessment"
            )

            st.progress(
                quality["score"]
                / 100
            )

            st.write(
                f"**Grade:** "
                f"{quality['grade']}"
            )

            st.write(
                f"**Recommendation:** "
                f"{quality['recommendation']}"
            )

            if quality["reasons"]:

                for reason in quality[
                    "reasons"
                ]:

                    st.warning(
                        reason
                    )

            # ------------------------------------------------
            # TRANSCRIPT
            # ------------------------------------------------

            st.subheader(
                "Transcript"
            )

            st.text_area(
                "Full transcription",
                result["transcription"],
                height=500
            )

            # ------------------------------------------------
            # SUMMARY
            # ------------------------------------------------

            if result.get("summary"):

                st.subheader(
                    "AI Summary"
                )

                st.markdown(
                    result["summary"]
                )

            # ------------------------------------------------
            # METADATA
            # ------------------------------------------------

            with st.expander(
                "Metadata"
            ):

                st.json(
                    metadata
                )

            # ------------------------------------------------
            # OUTPUT FILES
            # ------------------------------------------------

            output_dir = result[
                "output_dir"
            ]

            st.subheader(
                "Generated Files"
            )

            for file in sorted(
                output_dir.iterdir()
            ):

                if file.is_file():

                    with open(
                        file,
                        "rb"
                    ) as f:

                        st.download_button(
                            label=(
                                f"⬇️ {file.name}"
                            ),

                            data=f.read(),

                            file_name=file.name,

                            key=str(file),
                        )

        else:

            st.error(
                result.get(
                    "error",
                    "Processing failed"
                )
            )