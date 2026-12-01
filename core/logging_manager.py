# -*- coding: utf-8 -*-
"""Logs centrais do motor e rotacao incremental sem perda de registros.

Regra 34: todo log novo do motor fica em ``logs/``. Os tres projetos concluidos
mais recentes permanecem descompactados; projetos mais antigos recebem um ZIP
verificado e uma copia descompactada em ``logs/archive/unpacked/``. A remocao
futura dessa copia e uma decisao manual/mensal, nunca da rotacao automatica.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import sys
import threading
import time
import uuid
import zipfile
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime
from pathlib import Path
from typing import Any, TextIO

from config import BASE_DIR

LOG_DIR = BASE_DIR / "logs"
PROJECT_LOG_DIR = LOG_DIR / "projects"
ARCHIVE_LOG_DIR = LOG_DIR / "archive"
ARCHIVE_UNPACKED_DIR = ARCHIVE_LOG_DIR / "unpacked"
LEGACY_LOG_DIR = LOG_DIR / "legacy"
TELEMETRY_DIR = LOG_DIR / "telemetry"
LOCK_DIR = LOG_DIR / ".locks"
ROTATION_STATE_FILE = LOG_DIR / "rotation_state.json"
FLOW_EVENTS_FILE = LOG_DIR / "flow_accounts.jsonl"
FLOW_LOG_FILE = LOG_DIR / "flow_accounts.log"
TELEMETRY_SCHEMA = "VIDEOMAKER_TELEMETRY_V1"

KEEP_UNCOMPACTED_PROJECTS = 3
ROTATE_EVERY_PROJECTS = 3
_LOG_LOCK = threading.RLock()
_CURRENT_RUN_ID: ContextVar[str] = ContextVar("videomaker_current_run_id", default="")
_EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
_URL_RE = re.compile(r"https?://\S+", re.I)
_TOKEN_RE = re.compile(r"(?i)\b(token|secret|password|api[_-]?key|authorization)\b\s*[:=]\s*\S+")
_WINDOWS_PATH_RE = re.compile(r"\b[A-Za-z]:\\[^\s|]+")
_SENSITIVE_KEY_RE = re.compile(
    r"prompt|narration|email|e-mail|token|secret|password|credential|api[_-]?key|"
    r"authorization|cookie|url|uri|signed|project_dir|output_path|wav_path|file_path|path",
    re.I,
)


def _safe_slug(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_.-]+", "_", str(value or "motor")).strip("._-")
    return slug[:80] or "motor"


def _now() -> datetime:
    return datetime.now().astimezone()


def _timestamp() -> str:
    return _now().strftime("%Y%m%d_%H%M%S_%f")


def _pid_is_alive(pid: int) -> bool:
    if int(pid or 0) <= 0:
        return False
    if os.name != "nt":
        try:
            os.kill(int(pid), 0)
            return True
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        except Exception:
            return False
    try:
        import ctypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
        kernel32.OpenProcess.restype = ctypes.c_void_p
        kernel32.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        process_query_limited_information = 0x1000
        handle = kernel32.OpenProcess(process_query_limited_information, False, int(pid))
        if not handle:
            return False
        try:
            exit_code = ctypes.c_ulong()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                return False
            return int(exit_code.value) == 259  # STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    except Exception:
        return False


@contextmanager
def _interprocess_lock(path: Path):
    """Lock simples de arquivo para serializar rotacao/estado entre processos."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as handle:
        if os.name == "nt":
            import msvcrt

            handle.seek(0, os.SEEK_END)
            if handle.tell() == 0:
                handle.write(b"\0")
                handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _append_jsonl(path: Path, line: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_name = hashlib.sha256(str(path.resolve()).encode("utf-8")).hexdigest()[:20] + ".lock"
    with _interprocess_lock(LOCK_DIR / lock_name):
        with path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")


def _sanitize_text(value: Any) -> str:
    text = str(value)
    text = _EMAIL_RE.sub("[REDACTED_EMAIL]", text)
    text = _URL_RE.sub("[REDACTED_URL]", text)
    text = _TOKEN_RE.sub("[REDACTED_SECRET]", text)
    text = _WINDOWS_PATH_RE.sub("[REDACTED_PATH]", text)
    return text[:500]


def _sanitize_mapping(values: dict[str, Any] | None) -> dict[str, Any]:
    sanitized: dict[str, Any] = {}
    for key, value in dict(values or {}).items():
        key_text = str(key)
        lowered = key_text.lower()
        if _SENSITIVE_KEY_RE.search(lowered) and not lowered.endswith(("_chars", "_count", "_bytes", "_seconds", "_ms")):
            continue
        if isinstance(value, dict):
            sanitized[key_text] = _sanitize_mapping(value)
        elif isinstance(value, (list, tuple)):
            sanitized[key_text] = [_sanitize_text(item) for item in value]
        elif isinstance(value, str):
            sanitized[key_text] = _sanitize_text(value)
        elif value is None or isinstance(value, (bool, int, float)):
            sanitized[key_text] = value
        else:
            sanitized[key_text] = _sanitize_text(value)
    return sanitized


def _directory_has_active_run(directory: Path) -> bool:
    for marker in directory.glob(".active_run_*.marker"):
        try:
            data = json.loads(marker.read_text(encoding="utf-8"))
            if _pid_is_alive(int(data.get("pid") or 0)):
                return True
        except Exception:
            # Marcador invalido é tratado de forma conservadora: não arquiva.
            return True
        marker.unlink(missing_ok=True)
    return False


def ensure_log_dirs() -> None:
    for directory in (
        LOG_DIR,
        PROJECT_LOG_DIR,
        ARCHIVE_LOG_DIR,
        ARCHIVE_UNPACKED_DIR,
        LEGACY_LOG_DIR,
        TELEMETRY_DIR,
        LOCK_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)


def _unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    stem = path.stem
    suffix = path.suffix
    index = 2
    while True:
        candidate = path.with_name(f"{stem}__{index}{suffix}")
        if not candidate.exists():
            return candidate
        index += 1


def migrate_legacy_root_logs() -> list[Path]:
    """Move logs da raiz para logs/legacy de forma incremental e sem sobrescrever.

    A varredura roda em toda execucao do pipeline. Logs criados depois da primeira
    migracao tambem são coletados; arquivos abertos por outro processo permanecem
    na raiz e sao tentados novamente na proxima execucao.
    """
    ensure_log_dirs()
    marker = LOG_DIR / ".legacy_logs_migrated"
    moved: list[Path] = []
    failures: list[str] = []
    for source in sorted((LOG_DIR.parent).glob("*.log")):
        if not source.is_file():
            continue
        destination = _unique_path(LEGACY_LOG_DIR / source.name)
        try:
            shutil.move(str(source), str(destination))
            moved.append(destination)
        except Exception as exc:
            # Um log ainda aberto por outro processo nao pode ser movido no
            # Windows. Preserva-o na raiz e tenta novamente na proxima execucao.
            failures.append(f"{source.name}: {exc}")
    if not failures:
        marker.write_text(_now().isoformat(timespec="seconds"), encoding="utf-8")
    return moved


def log_flow_event(event: str, account_id: str = "", **fields: Any) -> None:
    """Registra eventos de abertura/falha/ocupacao/cota/liberacao em JSONL e texto."""
    ensure_log_dirs()
    payload: dict[str, Any] = {
        "schema": "VIDEOMAKER_FLOW_EVENT_V1",
        "ts": _now().isoformat(timespec="seconds"),
        "run_id": _CURRENT_RUN_ID.get(),
        "pid": os.getpid(),
        "event": str(event),
        "account_id": str(account_id or ""),
    }
    payload.update(fields)
    line = json.dumps(payload, ensure_ascii=False, default=str)
    with _LOG_LOCK:
        _append_jsonl(FLOW_EVENTS_FILE, line)
        details = " | ".join(f"{key}={value}" for key, value in fields.items())
        text = f"{payload['ts']} pid={payload['pid']}"
        if payload.get("run_id"):
            text += f" run_id={payload['run_id']}"
        text += f" {event} {account_id}"
        if details:
            text += f" | {details}"
        with FLOW_LOG_FILE.open("a", encoding="utf-8") as handle:
            handle.write(text + "\n")


class _TeeStream(TextIO):
    def __init__(self, original: TextIO, log_handle: TextIO) -> None:
        self.original = original
        self.log_handle = log_handle

    def write(self, text: str) -> int:
        written = self.original.write(text)
        self.log_handle.write(text)
        return written

    def flush(self) -> None:
        self.original.flush()
        self.log_handle.flush()

    def writelines(self, lines) -> None:
        for line in lines:
            self.write(line)

    def fileno(self) -> int:
        return self.original.fileno()

    def isatty(self) -> bool:
        try:
            return self.original.isatty()
        except Exception:
            return False

    @property
    def encoding(self) -> str:
        return getattr(self.original, "encoding", "utf-8")

    @property
    def errors(self) -> str | None:
        return getattr(self.original, "errors", None)


class RunLogSession:
    """Captura stdout/stderr de uma execucao do pipeline para logs/projects/<slug>/."""

    def __init__(self, slug: str, *, migrate_legacy: bool = True) -> None:
        ensure_log_dirs()
        if migrate_legacy:
            migrate_legacy_root_logs()
        self.slug = _safe_slug(slug)
        self.directory = PROJECT_LOG_DIR / self.slug
        self.directory.mkdir(parents=True, exist_ok=True)
        self.path = self.directory / f"pipeline_{_timestamp()}.log"
        self.run_id = uuid.uuid4().hex
        self.telemetry_path = self.directory / f"telemetry_{self.run_id}.jsonl"
        self._started_monotonic = time.perf_counter()
        self._context = {
            "python": platform.python_version(),
            "platform": platform.system(),
            "machine": platform.machine(),
        }
        self._handle = self.path.open("a", encoding="utf-8", buffering=1)
        self._active_marker = self.directory / f".active_run_{self.run_id}_{os.getpid()}.marker"
        self._active_marker.write_text(
            json.dumps({"run_id": self.run_id, "slug": self.slug, "pid": os.getpid(), "started_at": _now().isoformat()}, ensure_ascii=False),
            encoding="utf-8",
        )
        self._stdout = sys.stdout
        self._stderr = sys.stderr
        self._stdout_tee = _TeeStream(self._stdout, self._handle)
        self._stderr_tee = _TeeStream(self._stderr, self._handle)
        self._run_token = None
        self._closed = False

    @property
    def elapsed_s(self) -> float:
        return round(time.perf_counter() - self._started_monotonic, 3)

    def telemetry(
        self,
        event: str,
        *,
        stage: str = "",
        status: str = "",
        metrics: dict[str, Any] | None = None,
        context: dict[str, Any] | None = None,
        error: BaseException | None = None,
    ) -> None:
        """Grava telemetria JSONL diaria e uma copia por execucao, sem dados sensiveis."""
        ensure_log_dirs()
        payload: dict[str, Any] = {
            "schema": TELEMETRY_SCHEMA,
            "ts": _now().isoformat(timespec="milliseconds"),
            "run_id": self.run_id,
            "slug": self.slug,
            "pid": os.getpid(),
            "event": str(event),
            "stage": str(stage or ""),
            "status": str(status or ""),
            "elapsed_s": self.elapsed_s,
            "metrics": _sanitize_mapping(metrics),
            "context": _sanitize_mapping({**self._context, **dict(context or {})}),
        }
        if error is not None:
            payload["error"] = {
                "type": type(error).__name__,
                "message": _sanitize_text(error),
            }
        line = json.dumps(payload, ensure_ascii=False, default=str)
        daily_path = TELEMETRY_DIR / f"telemetry_{_now():%Y%m%d}.jsonl"
        with _LOG_LOCK:
            for path in (daily_path, self.telemetry_path):
                _append_jsonl(path, line)

    def start(self) -> "RunLogSession":
        sys.stdout = self._stdout_tee
        sys.stderr = self._stderr_tee
        self._run_token = _CURRENT_RUN_ID.set(self.run_id)
        return self

    def close(self) -> None:
        if self._closed:
            return
        try:
            self._handle.flush()
        finally:
            if sys.stdout is self._stdout_tee:
                sys.stdout = self._stdout
            if sys.stderr is self._stderr_tee:
                sys.stderr = self._stderr
            self._handle.close()
            self._closed = True
            if self._run_token is not None:
                _CURRENT_RUN_ID.reset(self._run_token)
                self._run_token = None
            self._active_marker.unlink(missing_ok=True)

    def __enter__(self) -> "RunLogSession":
        return self.start()

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()


def begin_run_logging(slug: str, *, migrate_legacy: bool = True) -> RunLogSession:
    return RunLogSession(slug, migrate_legacy=migrate_legacy).start()


def _load_rotation_state() -> dict[str, Any]:
    if ROTATION_STATE_FILE.exists():
        try:
            data = json.loads(ROTATION_STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("completed_projects", [])
                data.setdefault("archives", {})
                return data
        except Exception:
            pass
    return {
        "schema": "VIDEOMAKER_LOG_ROTATION_V1",
        "completed_projects": [],
        "archives": {},
    }


def _save_rotation_state(state: dict[str, Any]) -> None:
    ensure_log_dirs()
    temporary = ROTATION_STATE_FILE.with_suffix(f".tmp.{os.getpid()}.{threading.get_ident()}")
    temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(str(temporary), str(ROTATION_STATE_FILE))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _directory_manifest(directory: Path, slug: str) -> dict[str, Any]:
    files: list[dict[str, Any]] = []
    for path in sorted(p for p in directory.rglob("*") if p.is_file()):
        files.append({
            "path": path.relative_to(directory).as_posix(),
            "bytes": path.stat().st_size,
            "sha256": _sha256(path),
        })
    return {"slug": slug, "files": files}


def _valid_archive(path: Path, manifest: dict[str, Any]) -> bool:
    if not path.is_file():
        return False
    try:
        with zipfile.ZipFile(path, "r") as archive:
            if archive.testzip() is not None:
                return False
            names = set(archive.namelist())
            if "manifest.json" not in names:
                return False
            stored = json.loads(archive.read("manifest.json").decode("utf-8"))
            if stored.get("slug") != manifest.get("slug"):
                return False
            stored_files = {row.get("path"): row for row in stored.get("files", []) if isinstance(row, dict)}
            for row in manifest.get("files", []):
                current = stored_files.get(row.get("path"))
                if not current or int(current.get("bytes", -1)) != int(row.get("bytes", -2)):
                    return False
                if current.get("sha256") != row.get("sha256"):
                    return False
                member = f"{manifest['slug']}/{row['path']}"
                if member not in names or int(archive.getinfo(member).file_size) != int(row["bytes"]):
                    return False
            return True
    except Exception:
        return False


def _archive_project_logs(slug: str, source: Path) -> dict[str, Any]:
    ensure_log_dirs()
    manifest = _directory_manifest(source, slug)
    canonical_archive = ARCHIVE_LOG_DIR / f"{slug}.zip"
    archive_path = canonical_archive if _valid_archive(canonical_archive, manifest) else _unique_path(canonical_archive)
    temporary = archive_path.with_name(f".{archive_path.name}.tmp.{os.getpid()}.{threading.get_ident()}")
    try:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
            for row in manifest["files"]:
                file_path = source / row["path"]
                archive.write(file_path, arcname=f"{slug}/{row['path']}")
        with zipfile.ZipFile(temporary, "r") as archive:
            if archive.testzip() is not None:
                raise RuntimeError(f"ZIP de logs corrompido: {temporary}")
        os.replace(str(temporary), str(archive_path))
    finally:
        temporary.unlink(missing_ok=True)

    # A rotacao NUNCA apaga registro: o ZIP e a copia descompactada ficam ambos
    # preservados. Uma limpeza mensal/manual futura pode decidir sobre a copia.
    unpacked_path = _unique_path(ARCHIVE_UNPACKED_DIR / slug)
    shutil.move(str(source), str(unpacked_path))
    return {
        "slug": slug,
        "zip": str(archive_path),
        "unpacked": str(unpacked_path),
        "archived_at": _now().isoformat(timespec="seconds"),
        "files": len(manifest["files"]),
    }


def rotate_project_logs() -> list[dict[str, Any]]:
    """Arquiva projetos fora dos tres mais recentes; incremental e idempotente."""
    ensure_log_dirs()
    with _interprocess_lock(LOG_DIR / ".rotation.lock"), _LOG_LOCK:
        state = _load_rotation_state()
        completed = [str(row.get("slug") or row) if isinstance(row, dict) else str(row)
                     for row in state.get("completed_projects", [])]
        keep = set(completed[-KEEP_UNCOMPACTED_PROJECTS:])
        archived_now: list[dict[str, Any]] = []
        archives = state.setdefault("archives", {})

        for source in sorted(PROJECT_LOG_DIR.iterdir()):
            if not source.is_dir() or source.name in keep:
                continue
            if _directory_has_active_run(source):
                continue
            slug = source.name
            try:
                existing = archives.get(slug)
                if isinstance(existing, dict) and Path(str(existing.get("zip") or "")).is_file():
                    existing_zip = Path(str(existing.get("zip")))
                    if _valid_archive(existing_zip, _directory_manifest(source, slug)):
                        # Retomada apos crash entre criar o ZIP e mover a pasta.
                        destination = _unique_path(ARCHIVE_UNPACKED_DIR / slug)
                        shutil.move(str(source), str(destination))
                        existing["unpacked"] = str(destination)
                        continue
                    # Reexecucao de um projeto ja arquivado: preserva o ZIP antigo e
                    # cria um novo pacote incremental, nunca sobrescrevendo historia.
                    history = list(existing.get("zip_history") or [])
                    history.append({
                        "zip": str(existing_zip),
                        "unpacked": str(existing.get("unpacked") or ""),
                        "archived_at": str(existing.get("archived_at") or ""),
                    })
                    record = _archive_project_logs(slug, source)
                    record["zip_history"] = history
                    archives[slug] = record
                    archived_now.append(record)
                    continue
                record = _archive_project_logs(slug, source)
                archives[slug] = record
                archived_now.append(record)
            except Exception as exc:
                # Falha de disco/lock nao invalida um video ja concluido; a rotacao
                # sera retomada de forma idempotente na proxima execucao.
                state.setdefault("rotation_errors", []).append({
                    "slug": slug,
                    "error": str(exc),
                    "at": _now().isoformat(timespec="seconds"),
                })

        state["last_rotation_at"] = _now().isoformat(timespec="seconds")
        state["keep_uncompacted_projects"] = KEEP_UNCOMPACTED_PROJECTS
        state["rotate_every_projects"] = ROTATE_EVERY_PROJECTS
        _save_rotation_state(state)
        return archived_now


def mark_project_completed(
    slug: str,
    *,
    project_dir: Path | None = None,
    output_path: Path | None = None,
    status: str = "approved",
) -> dict[str, Any]:
    """Conta um projeto concluido uma unica vez e dispara a rotacao incremental."""
    safe_slug = _safe_slug(slug)
    with _interprocess_lock(LOG_DIR / ".rotation.lock"), _LOG_LOCK:
        state = _load_rotation_state()
        rows = state.setdefault("completed_projects", [])
        normalized = [str(row.get("slug") or row) if isinstance(row, dict) else str(row) for row in rows]
        now = _now().isoformat(timespec="seconds")
        if safe_slug not in normalized:
            rows.append({
                "slug": safe_slug,
                "completed_at": now,
                "status": str(status),
                "project_dir": str(project_dir or ""),
                "output_path": str(output_path or ""),
            })
        _save_rotation_state(state)
    rotated = rotate_project_logs()
    return {"slug": safe_slug, "archived": rotated, "state": _load_rotation_state()}
