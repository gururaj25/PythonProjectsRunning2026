try:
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
            log.critical("Uncaught:\n%s", text)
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
                f.write(f"[Qt mode={mode}] {msg}\n")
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
                      else f"download failed:\n{r.stderr}")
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
