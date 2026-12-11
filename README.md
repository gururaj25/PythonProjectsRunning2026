# Audio Intelligence

Multi-agent website audio discovery, YouTube downloading, transcription,
translation, and searchable library.

## First-time setup

    pip install -r requirements.txt
    python main.py download-model
    scripts\AudioIntelligence.bat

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
