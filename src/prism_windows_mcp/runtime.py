"""Windows transport for GraphPad Prism script execution, with operation evidence.

Prism performs the native science. This module writes a Prism script (.pzc),
launches it through the installed Windows application, proves completion from
Prism's own terminal log plus a per-run nonce file, and keeps durable records.

No hosted service and no dependency on agent-conversation tools.
"""
from __future__ import annotations

import contextlib
import ctypes
import hashlib
import json
import locale
import msvcrt
import os
from pathlib import Path
import re
import subprocess
import time
import uuid

import psutil

from .errors import PrismError

APP = Path(os.environ.get('PRISM_MCP_APP', r'D:\Prism\prism.exe'))
BUNDLE = 'prism.exe'
VERIFIED_VERSION = ('11.2.0', '346')
_LOCAL_APPDATA = Path(os.environ.get('LOCALAPPDATA') or (Path.home() / 'AppData/Local'))
_CONTROL_OVERRIDE = os.environ.get('PRISM_MCP_CONTROL_DIR')
CONTROL_ROOT = Path(_CONTROL_OVERRIDE) if _CONTROL_OVERRIDE else _LOCAL_APPDATA / 'PrismMCP' / 'Control'
RECOVERY_EVIDENCE_LIMIT = 16 * 1024 * 1024
PLACEMENT_TRANSITION_SECONDS = 2.0
DISCOVERY_SUFFIXES = frozenset({'.prism', '.prismt'})

IS_WINDOWS = os.name == 'nt'


def allows_untested_version() -> bool:
    """Explicit opt-in for a Prism build other than the accepted pin."""
    return os.environ.get('PRISM_MCP_ALLOW_UNTESTED_VERSION', '').strip().lower() in {'1', 'true', 'yes', 'on'}


# --------------------------------------------------------------------------
# Small pure helpers
# --------------------------------------------------------------------------

def apple_quote(value: str | Path) -> str:
    """Retained for diagnostic parity with the macOS source; not used to dispatch."""
    return '"' + str(value).replace('\\', '\\\\').replace('"', '\\"') + '"'


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp-' + uuid.uuid4().hex)
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
    os.replace(temp, path)


def quote(value: str | Path) -> str:
    s = str(value)
    if any(c in s for c in ('"', '\n', '\r', '\x00')):
        raise PrismError('INVALID_ARGUMENT', 'Prism script argument contains unsupported characters.')
    return '"' + s.replace('%', '%%') + '"'


def decode_log(data: bytes) -> str:
    if not data:
        return ''
    if data.startswith((b'\xff\xfe\x00\x00', b'\x00\x00\xfe\xff')):
        return data.decode('utf-32', errors='replace')
    if data[:4][1:] == b'\x00\x00\x00':
        return data[:len(data) - len(data) % 4].decode('utf-32-le', errors='replace')
    if data.startswith((b'\xff\xfe', b'\xfe\xff')):
        return data.decode('utf-16', errors='replace')
    if data.startswith(b'\xef\xbb\xbf'):
        return data[3:].decode('utf-8', errors='replace')
    try:
        return data.decode('utf-8')
    except UnicodeDecodeError:
        return data.decode(script_encoding(), errors='replace')


def script_encoding() -> str:
    """Prism reads .pzc files in the Windows ANSI code page, not UTF-8."""
    encoding = locale.getpreferredencoding(False) or 'utf-8'
    try:
        ''.encode(encoding)
        return encoding
    except LookupError:
        return 'utf-8'


# --------------------------------------------------------------------------
# Application discovery
# --------------------------------------------------------------------------

def _registry_install_locations() -> list[Path]:
    locations: list[Path] = []
    try:
        import winreg
    except ImportError:
        return locations
    roots = [winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER]
    sub = r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall'
    for root in roots:
        try:
            with winreg.OpenKey(root, sub) as key:
                for index in range(winreg.QueryInfoKey(key)[0]):
                    try:
                        name = winreg.EnumKey(key, index)
                        with winreg.OpenKey(key, name) as entry:
                            try:
                                display = winreg.QueryValueEx(entry, 'DisplayName')[0]
                            except OSError:
                                continue
                            if 'prism' not in str(display).lower():
                                continue
                            for value_name in ('InstallLocation', 'DisplayIcon'):
                                try:
                                    value = winreg.QueryValueEx(entry, value_name)[0]
                                except OSError:
                                    continue
                                if not value:
                                    continue
                                candidate = Path(str(value).strip('"').split(',')[0])
                                if candidate.is_dir():
                                    candidate = candidate / 'prism.exe'
                                locations.append(candidate)
                    except OSError:
                        continue
        except OSError:
            continue
    return locations


def _candidate_apps() -> list[Path]:
    candidates: list[Path] = []
    override = os.environ.get('PRISM_MCP_APP')
    if override:
        candidate = Path(override)
        candidates.append(candidate / 'prism.exe' if candidate.is_dir() else candidate)
    candidates.append(APP)
    for base in (os.environ.get('ProgramFiles'), os.environ.get('ProgramFiles(x86)'),
                 os.environ.get('LOCALAPPDATA')):
        if not base:
            continue
        for pattern in ('GraphPad/Prism*/prism.exe', 'GraphPad Software/Prism*/prism.exe',
                        'Programs/GraphPad/Prism*/prism.exe'):
            try:
                candidates.extend(sorted(Path(base).glob(pattern), reverse=True))
            except OSError:
                pass
    candidates.extend(_registry_install_locations())
    unique: list[Path] = []
    seen = set()
    for candidate in candidates:
        key = str(candidate).lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(candidate)
    return unique


def resolve_app_path() -> Path:
    for candidate in _candidate_apps():
        if candidate.is_file():
            return candidate
    return APP


def _file_version(path: Path) -> tuple[str | None, str | None]:
    if not path.is_file():
        return None, None
    try:
        import win32api
        info = win32api.GetFileVersionInfo(str(path), '\\')
        fixed = info.get('FileVersion') or info.get('ProductVersion')
        if fixed:
            parts = str(fixed).split()
            token = parts[1] if len(parts) > 1 and parts[0].lower() == 'fileversion' else parts[0]
            values = token.split('.')
            if len(values) >= 4:
                return '.'.join(values[:3]), str(int(values[3])) if values[3].isdigit() else values[3]
            return token, None
        ms = info.get('FileVersionMS')
        ls = info.get('FileVersionLS')
        if ms is None or ls is None:
            return None, None
        return f'{ms >> 16}.{ms & 0xFFFF}.{ls >> 16}', str(ls & 0xFFFF)
    except Exception:
        return None, None


def application_info() -> dict:
    path = resolve_app_path()
    version, build = _file_version(path)
    info = {'installed': path.is_file(), 'path': str(path), 'bundle_id': BUNDLE,
            'version': version, 'build': build, 'platform': 'windows',
            'version_compatible': (version, build) == VERIFIED_VERSION}
    if info['installed']:
        try:
            import win32api
            data = win32api.GetFileVersionInfo(str(path), '\\')
            file_version = data.get('FileVersion')
            product_name = data.get('ProductName')
            if file_version:
                info['file_version'] = str(file_version)
            if product_name:
                info['product_name'] = str(product_name)
        except Exception:
            pass
    return info


def _prism_processes() -> list[psutil.Process]:
    found = []
    for process in psutil.process_iter(['pid', 'name', 'exe']):
        try:
            name = (process.info.get('name') or '').lower()
            if name != 'prism.exe':
                continue
            exe = process.info.get('exe')
            if exe and Path(exe).name.lower() != 'prism.exe':
                continue
            found.append(process)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return found


def verify_running_application() -> str:
    configured = resolve_app_path()
    running = []
    for process in _prism_processes():
        try:
            running.append(process.exe())
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    if not running:
        return ''
    for exe in running:
        try:
            if Path(exe).resolve() != configured.resolve():
                raise PrismError('WRONG_APPLICATION', 'A different Prism installation is running.', running_path=exe)
        except OSError:
            raise PrismError('WRONG_APPLICATION', 'A Prism process path could not be verified.', running_path=exe)
    return str(configured)


# --------------------------------------------------------------------------
# Windows / document observation
# --------------------------------------------------------------------------

def _enum_visible_windows(pid: int) -> list[tuple[int, str, str]]:
    import win32gui
    import win32process
    result: list[tuple[int, str, str]] = []

    def callback(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd):
            return True
        _, owner = win32process.GetWindowThreadProcessId(hwnd)
        if owner == pid:
            result.append((hwnd, win32gui.GetClassName(hwnd), win32gui.GetWindowText(hwnd)))
        return True

    win32gui.EnumWindows(callback, None)
    return result


def _open_document_paths(processes: list[psutil.Process]) -> list[str]:
    found: list[str] = []
    seen = set()
    for process in processes:
        try:
            handles = process.open_files()
        except (psutil.AccessDenied, psutil.NoSuchProcess):
            continue
        for handle in handles:
            path = handle.path
            if Path(path).suffix.lower() not in DISCOVERY_SUFFIXES:
                continue
            resolved = str(Path(path).resolve())
            key = resolved.lower()
            if key in seen:
                continue
            seen.add(key)
            found.append(resolved)
    return found


def windows() -> list[dict]:
    """Return Prism document and modal windows in the shape the backend expects.

    ``edited`` is always ``None``: Windows exposes no reliable dirty flag. The
    backend treats unknown as dirty, so automated mutation refuses an open target.
    """
    processes = _prism_processes()
    documents = _open_document_paths(processes)
    entries: list[dict] = []
    main_titles: list[str] = []
    for process in processes:
        try:
            pid = process.pid
        except psutil.NoSuchProcess:
            continue
        for hwnd, class_name, title in _enum_visible_windows(pid):
            if class_name == 'IPMainClass11':
                main_titles.append(title)
                entries.append({'title': title, 'document_url': None, 'edited': None,
                                'modal': False, 'path': documents[0] if documents else None,
                                'class_name': class_name, 'pid': pid})
            elif class_name == '#32770':
                entries.append({'title': title, 'document_url': None, 'edited': None,
                                'modal': True, 'path': None, 'class_name': class_name, 'pid': pid})
            elif class_name == 'PrismWaitingTip':
                entries.append({'title': title, 'document_url': None, 'edited': None,
                                'modal': True, 'path': None, 'class_name': class_name, 'pid': pid})
    for path in documents[1:]:
        entries.append({'title': main_titles[0] if main_titles else Path(path).name,
                        'document_url': None, 'edited': None, 'modal': False,
                        'path': path, 'class_name': 'IPMainClass11', 'pid': None})
    return entries


def native_script_windows() -> list[dict]:
    """Identify modal dialogs and native script/controller progress windows."""
    found = []
    for window in windows():
        title = window.get('title') or ''
        if window.get('modal') is True:
            found.append(window)
        elif title == 'GraphPad Prism Script' or re.fullmatch(r'\d+% done', title):
            found.append(window)
    return found


def _endpoint_helper(pid: int | None) -> bool:
    """True when a launched Prism process is only the waiting helper, not the app."""
    if not pid:
        return False
    try:
        process = psutil.Process(pid)
    except psutil.NoSuchProcess:
        return False
    try:
        for _, class_name, title in _enum_visible_windows(pid):
            if class_name in ('PrismWaitingTip', '#32770') or title == 'Calculating':
                return True
            if class_name == 'IPMainClass11':
                return False
    except Exception:
        return False
    # A helper may briefly own no visible window while it waits.
    return True


def _terminate_helper(pid: int | None):
    if not pid or not _endpoint_helper(pid):
        return
    try:
        process = psutil.Process(pid)
        process.terminate()
        try:
            process.wait(timeout=3)
        except psutil.TimeoutExpired:
            process.kill()
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return


def _dialog_texts(hwnd: int) -> list[str]:
    import win32gui
    texts: list[str] = []

    def callback(child, _):
        try:
            if win32gui.GetClassName(child) == 'Static':
                texts.append(win32gui.GetWindowText(child))
        except Exception:
            pass
        return True

    win32gui.EnumChildWindows(hwnd, callback, None)
    return texts


def _script_dialogs(script: Path | None = None) -> list[tuple[int, str]]:
    """Return (hwnd, title) for Prism's script controller/error dialogs."""
    dialogs: list[tuple[int, str]] = []
    for process in _prism_processes():
        try:
            pid = process.pid
        except psutil.NoSuchProcess:
            continue
        for hwnd, class_name, title in _enum_visible_windows(pid):
            if class_name != '#32770':
                continue
            texts = _dialog_texts(hwnd)
            is_script = title in ('GraphPad Prism Script', 'ERROR! STOPPED!', 'Prism Script Running') \
                or 'ERROR! STOPPED!' in texts or 'Script syntax' in texts
            if not is_script:
                continue
            if script is not None:
                reported = ' '.join(texts)
                wanted = str(script)
                if wanted not in reported and wanted.replace('\\', '\\\\') not in reported \
                        and Path(wanted).name not in reported:
                    continue
            dialogs.append((hwnd, title))
    return dialogs


def _click_dialog_close(hwnd: int) -> bool:
    import win32con
    import win32gui

    def find_button():
        result = []
        def callback(child, _):
            try:
                if win32gui.GetClassName(child) == 'Button':
                    label = win32gui.GetWindowText(child).replace('&', '')
                    if label.lower() == 'close':
                        result.append(child)
            except Exception:
                pass
            return True
        win32gui.EnumChildWindows(hwnd, callback, None)
        return result[0] if result else None

    button = find_button()
    if not button:
        return False
    win32gui.SendMessage(button, win32con.BM_CLICK, 0, 0)
    return True


def _dismiss_script_dialog(script: Path):
    """Close only a Prism script dialog that names this exact owned script."""
    for hwnd, _ in _script_dialogs(script):
        if _click_dialog_close(hwnd):
            deadline = time.monotonic() + 5
            import win32gui
            while win32gui.IsWindow(hwnd) and time.monotonic() < deadline:
                time.sleep(0.05)


# --------------------------------------------------------------------------
# Recovery evidence
# --------------------------------------------------------------------------

def _recovery_bytes(path: Path, *, optional=False) -> tuple[bytes, dict] | None:
    """Read a bounded stable local evidence file without following a final symlink."""
    try:
        if path.is_symlink():
            raise PrismError('RECOVERY_REQUIRED', 'Recovery evidence cannot be a symbolic link.', path=str(path))
        if optional and not path.exists():
            return None
        before = path.stat()
        if not path.is_file() or before.st_size > RECOVERY_EVIDENCE_LIMIT:
            raise PrismError('RECOVERY_REQUIRED', 'Recovery evidence is not a bounded regular file.', path=str(path))
        data = path.read_bytes()
        after = path.stat()
        identity = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
        if identity(before) != identity(after):
            raise PrismError('RECOVERY_REQUIRED', 'Recovery evidence changed while being read.', path=str(path))
        return data, {'path': str(path), 'sha256': hashlib.sha256(data).hexdigest(),
                      'bytes': len(data), 'mtime_ns': after.st_mtime_ns}
    except OSError as exc:
        raise PrismError('RECOVERY_REQUIRED', 'Required recovery evidence is unavailable.', path=str(path),
                         cause=type(exc).__name__) from exc


def _recovery_object(data: bytes, path: Path) -> dict:
    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError('duplicate key')
            value[key] = item
        return value

    try:
        value = json.loads(data, object_pairs_hook=unique)
        if not isinstance(value, dict):
            raise ValueError('expected object')
        return value
    except (ValueError, UnicodeDecodeError, RecursionError) as exc:
        raise PrismError('RECOVERY_REQUIRED', 'Recovery checkpoint is corrupt or unrecognized; quarantine remains.',
                         path=str(path), cause=type(exc).__name__) from exc


# --------------------------------------------------------------------------
# Operation
# --------------------------------------------------------------------------

def _short_script_path(script: Path) -> str:
    """Return a dispatch-safe absolute script path (no spaces when possible)."""
    text = str(script.resolve())
    if ' ' not in text:
        return text
    try:
        buffer = ctypes.create_unicode_buffer(32768)
        length = ctypes.windll.kernel32.GetShortPathNameW(text, buffer, len(buffer))
        if length and ' ' not in buffer.value:
            return buffer.value
    except Exception:
        pass
    raise PrismError('CONTROL_UNAVAILABLE', 'Prism script paths containing spaces cannot be dispatched reliably.',
                     path=text)


class Operation:
    def __init__(self, state: Path, kind: str, inputs: dict, request_id: str | None = None):
        self.state = state
        self.run_id = uuid.uuid4().hex
        self.directory = state / 'runs' / self.run_id
        self.directory.mkdir(parents=True, exist_ok=True)
        self.record = {'run_id': self.run_id, 'kind': kind, 'status': 'created',
                       'request_id': request_id, 'created_at': time.time(),
                       'input_fingerprint': hashlib.sha256(json.dumps(inputs, sort_keys=True, allow_nan=False).encode()).hexdigest(),
                       'target_document': inputs.get('path'), 'steps': [], 'directory': str(self.directory)}
        self.persist()

    def persist(self):
        write_json(self.directory / 'operation.json', self.record)

    def finish(self, result: dict):
        self.record.update(status='succeeded', completed_at=time.time(), result=result)
        self.persist()

    def fail(self, exc: PrismError):
        self.record.update(status='failed', completed_at=time.time(), error=exc.as_dict())
        self.persist()

    def _dispatch(self, script: Path) -> subprocess.Popen:
        app = str(resolve_app_path())
        argument = '@' + _short_script_path(script)
        try:
            return subprocess.Popen([app, argument], cwd=str(script.parent), stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as exc:
            raise PrismError('CONTROL_UNAVAILABLE', 'Prism could not be launched for this script.',
                             cause=type(exc).__name__) from exc

    def script(self, commands: list[str], *, expected: list[Path] = (), timeout=90) -> dict:
        if (self.directory / 'cancel.request').exists():
            raise PrismError('CANCELLED', 'Operation cancelled before native dispatch.', run_id=self.run_id)
        number = len(self.record['steps']) + 1
        stepdir = self.directory / f'step-{number:02d}'
        stepdir.mkdir()
        script = stepdir / 'run.pzc'
        log = script.with_suffix('.log')
        done = stepdir / 'completed.txt'
        token = f'{self.run_id}:{number}:{uuid.uuid4().hex}'
        version_file = stepdir / 'engine-version.txt'
        lines = ['CreateLog',
                 f'OpenOutput {quote(version_file)}, clear', 'WVersion', 'CloseOutput',
                 *commands,
                 f'OpenOutput {quote(done)}, clear', f'WText {quote(token)}', 'CloseOutput', '']
        try:
            script_text = '\r\n'.join(lines)
            script.write_text(script_text, encoding=script_encoding(), newline='')
        except UnicodeEncodeError as exc:
            raise PrismError('INVALID_ARGUMENT',
                             'Prism script text contains characters that the Windows ANSI code page cannot encode.',
                             encoding=script_encoding()) from exc
        step = {'number': number, 'script': str(script), 'script_sha256': digest(script),
                'log': str(log), 'completion_token': token, 'expected_outputs': [str(x) for x in expected],
                'status': 'running', 'started_at': time.time(), 'started_at_ns': time.time_ns(),
                'output_baselines': {str(p): {'mtime_ns': p.stat().st_mtime_ns, 'sha256': digest(p)} for p in expected if p.exists()}}
        self.record['status'] = 'running'
        self.record['steps'].append(step)
        self.persist()
        from .placement import enforce
        step['placement_events'] = []

        def placement_check(phase):
            event = {'phase': phase, 'checked_at': time.time()}
            try:
                result = enforce()
            except PrismError as exc:
                event.update(status='failed', error=exc.as_dict())
                step['placement_events'].append(event)
                raise
            event.update(status='succeeded', result=result)
            step['placement_events'].append(event)
            return result

        try:
            verify_running_application()
            pending_windows = native_script_windows()
            if pending_windows:
                raise PrismError('PRISM_BUSY', 'A native modal dialog or script controller is still open; no new script was dispatched.',
                                 native_script_windows=pending_windows)
            placement_check('before_dispatch')
        except PrismError as exc:
            step.update(status='failed', completed_at=time.time(), error=exc.as_dict())
            self.persist()
            raise
        CONTROL_ROOT.mkdir(parents=True, exist_ok=True)
        inflight = CONTROL_ROOT / 'inflight.json'
        write_json(inflight, {'run_id': self.run_id, 'script': str(script), 'log': str(log),
                              'done': str(done), 'token': token, 'operation': str(self.directory / 'operation.json')})
        process = self._dispatch(script)
        pid = process.pid
        started = time.monotonic()
        logtext = ''
        next_placement_check = 0.0
        placement_transient_since = None
        native_terminal_verified = False
        cleanup_uncertain = False
        try:
            while time.monotonic() - started < timeout or step.get('native_completion_verified'):
                if log.exists():
                    logtext = decode_log(log.read_bytes())
                if logtext.rstrip().endswith('PROBLEM! Not completed because of error.'):
                    native_terminal_verified = True
                    cleanup_uncertain = True
                    step.update(native_terminal_outcome='failed', native_cleanup_uncertain=True)
                    self.persist()
                    _dismiss_script_dialog(script)
                    self._wait_sender(process, pid)
                    self._wait_controller_clear(script, pid)
                    cleanup_uncertain = False
                    step.update(native_cleanup_uncertain=False, native_control_ready=True,
                                native_control_ready_at=time.time())
                    raise PrismError('PRISM_SCRIPT_ERROR', 'Prism stopped the current script.',
                                     run_id=self.run_id, log=str(log), native_error=logtext[-2500:])
                complete = done.is_file() and token == decode_log(done.read_bytes()).strip()
                if complete and logtext.rstrip().endswith('COMPLETE! No Errors.'):
                    native_terminal_verified = True
                    if not step.get('native_completion_verified'):
                        cleanup_uncertain = True
                        step.update(native_completion_verified=True, native_terminal_outcome='completed',
                                    native_cleanup_uncertain=True,
                                    native_completion_verified_at=time.time(),
                                    completion_evidence={'done_sha256': digest(done), 'log_sha256': digest(log)})
                        self.persist()
                now = time.monotonic()
                if step.get('native_completion_verified') or now >= next_placement_check:
                    phase = 'after_native_completion' if step.get('native_completion_verified') else 'while_running'
                    try:
                        placement_check(phase)
                    except PrismError as exc:
                        if exc.code != 'PLACEMENT_TRANSIENT':
                            raise
                        if placement_transient_since is None:
                            placement_transient_since = now
                        if time.monotonic() - placement_transient_since >= PLACEMENT_TRANSITION_SECONDS:
                            raise PrismError('PLACEMENT_UNAVAILABLE', 'Prism windows did not stabilize for placement verification.',
                                             retry_seconds=PLACEMENT_TRANSITION_SECONDS,
                                             native_completion_verified=bool(step.get('native_completion_verified')),
                                             last_error=exc.as_dict()) from exc
                        next_placement_check = time.monotonic() + .1
                        time.sleep(.1)
                        continue
                    placement_transient_since = None
                    next_placement_check = time.monotonic() + .4
                if step.get('native_completion_verified'):
                    cleanup_uncertain = True
                    step['native_cleanup_uncertain'] = True
                    self._wait_sender(process, pid)
                    self._wait_controller_clear(script, pid)
                    cleanup_uncertain = False
                    step.update(native_cleanup_uncertain=False, native_control_ready=True,
                                native_control_ready_at=time.time())
                    missing = [str(p) for p in expected if not p.is_file() or p.stat().st_size == 0]
                    if missing:
                        raise PrismError('MISSING_OUTPUT', 'Prism completed without every expected nonempty output.', outputs=missing)
                    stale = [str(p) for p in expected if str(p) in step['output_baselines'] and p.stat().st_mtime_ns <= step['output_baselines'][str(p)]['mtime_ns']]
                    if stale:
                        raise PrismError('STALE_OUTPUT', 'Expected output was not refreshed by the current operation.', outputs=stale)
                    verify_running_application()
                    step.update(status='succeeded', completed_at=time.time(),
                                native_version=decode_log(version_file.read_bytes()) if version_file.exists() else None,
                                output_sha256={str(p): digest(p) for p in expected})
                    (stepdir / 'run.log.txt').write_text(logtext, encoding='utf-8')
                    self.persist()
                    inflight.unlink(missing_ok=True)
                    return step
                if process.poll() not in (None, 0) and not _endpoint_helper(pid):
                    raise PrismError('CONTROL_UNAVAILABLE', 'Prism did not accept the script.',
                                     returncode=process.poll(), run_id=self.run_id)
                time.sleep(.1)
            raise PrismError('PRISM_TIMEOUT', 'Native completion is uncertain; mutations are quarantined until recovery.',
                             run_id=self.run_id, log=str(log), timeout_seconds=timeout)
        except PrismError as exc:
            step.update(status='failed', completed_at=time.time(), error=exc.as_dict(),
                        native_terminal_verified=native_terminal_verified)
            (stepdir / 'run.log.txt').write_text(logtext, encoding='utf-8')
            self.persist()
            if native_terminal_verified and not cleanup_uncertain:
                inflight.unlink(missing_ok=True)
            raise
        finally:
            if process.poll() is None and _endpoint_helper(pid):
                _terminate_helper(pid)

    def _wait_sender(self, process: subprocess.Popen, pid: int):
        """Wait for the launcher/helper to return. The main application stays."""
        if not _endpoint_helper(pid):
            return
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            _terminate_helper(pid)

    def _wait_controller_clear(self, script: Path, pid: int):
        deadline = time.monotonic() + 10
        while _script_dialogs(script):
            if time.monotonic() >= deadline:
                raise PrismError('PRISM_CLEANUP_TIMEOUT', 'Prism wrote terminal output but its script controller remains open.',
                                 run_id=self.run_id, script=str(script))
            time.sleep(0.1)
        # A lingering waiting-tip helper is the launcher, not the controller.
        _terminate_helper(pid)


class Runtime:
    def __init__(self, state_dir: str | Path | None = None):
        default = _LOCAL_APPDATA / 'PrismMCP' / 'state'
        self.state = Path(state_dir or os.environ.get('PRISM_MCP_STATE_DIR', str(default))).resolve()
        self.state.mkdir(parents=True, exist_ok=True)
        CONTROL_ROOT.mkdir(parents=True, exist_ok=True)

    @contextlib.contextmanager
    def locked(self, *, recovery=False):
        lock_path = CONTROL_ROOT / 'prism.lock'
        with lock_path.open('a+b') as lock:
            lock.seek(0, os.SEEK_END)
            if lock.tell() == 0:
                lock.write(b'\0')
                lock.flush()
            lock.seek(0)
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise PrismError('PRISM_BUSY', 'Another native operation holds the Prism lock.') from exc
            try:
                if not recovery and (CONTROL_ROOT / 'inflight.json').exists():
                    try:
                        checkpoint = json.loads((CONTROL_ROOT / 'inflight.json').read_text(encoding='utf-8'))
                    except (OSError, ValueError):
                        checkpoint = {'path': str(CONTROL_ROOT / 'inflight.json'), 'readable': False}
                    raise PrismError('RECOVERY_REQUIRED', 'An earlier operation has uncertain completion.',
                                     checkpoint=checkpoint)
                app = application_info()
                if not app['installed']:
                    raise PrismError('APP_UNAVAILABLE', 'The configured Prism application is not installed.', application=app)
                if not app['version_compatible'] and not allows_untested_version():
                    raise PrismError('UNVERIFIED_VERSION',
                                     'Native mutations are pinned to Prism 11.2.0 build 346; '
                                     'set PRISM_MCP_ALLOW_UNTESTED_VERSION=1 only for a compatible build you have verified.',
                                     application=app)
                verify_running_application()
                yield
            finally:
                lock.seek(0)
                with contextlib.suppress(OSError):
                    msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)

    def operation(self, kind: str, inputs: dict, request_id: str | None = None) -> Operation:
        return Operation(self.state, kind, inputs, request_id)

    def recover(self) -> dict:
        """Clear uncertainty only after verifying this exact native script terminated.

        This does not publish checkpoints, retry commands, or change an operation
        into a successful scientific result. Process absence alone cannot exclude
        a launch still in transit and therefore never clears quarantine.
        """
        recovery_id = uuid.uuid4().hex
        record_path = self.state / 'recoveries' / f'{recovery_id}.json'
        report = {'recovery_id': recovery_id, 'created_at': time.time(), 'status': 'checking',
                  'quarantine_cleared': False, 'record_path': str(record_path)}
        try:
            write_json(record_path, report)
            with self.locked(recovery=True):
                inflight = CONTROL_ROOT / 'inflight.json'
                pending = _recovery_bytes(inflight, optional=True)
                if pending is None:
                    report.update(status='not_needed', quarantined=False, completed_at=time.time())
                    write_json(record_path, report)
                    return {'ok': True, **report}
                checkpoint_data, checkpoint_evidence = pending
                checkpoint = _recovery_object(checkpoint_data, inflight)
                run_id = checkpoint.get('run_id')
                if not isinstance(run_id, str) or len(run_id) != 32 or any(c not in '0123456789abcdef' for c in run_id):
                    raise PrismError('RECOVERY_REQUIRED', 'Recovery checkpoint has an invalid run ID.')
                report['run_id'] = run_id

                def checkpoint_path(key):
                    value = checkpoint.get(key)
                    if not isinstance(value, str) or not Path(value).is_absolute():
                        raise PrismError('RECOVERY_REQUIRED', 'Recovery checkpoint has an invalid evidence path.', field=key)
                    path = Path(value)
                    if '..' in path.parts or path.is_symlink() or path.resolve() != path:
                        raise PrismError('RECOVERY_REQUIRED', 'Recovery evidence path is not canonical.', field=key)
                    return path

                operation_path = checkpoint_path('operation')
                operation_dir = operation_path.parent
                if operation_path.name != 'operation.json' or operation_dir.name != run_id or operation_dir.parent.name != 'runs':
                    raise PrismError('RECOVERY_REQUIRED', 'Recovery checkpoint does not identify an owned operation record.')
                operation_data, operation_evidence = _recovery_bytes(operation_path)
                operation = _recovery_object(operation_data, operation_path)
                steps = operation.get('steps')
                if (operation.get('run_id') != run_id or operation.get('directory') != str(operation_dir)
                        or not isinstance(steps, list) or not steps or not isinstance(steps[-1], dict)):
                    raise PrismError('RECOVERY_REQUIRED', 'Recovery checkpoint and operation identity disagree.')
                step = steps[-1]
                number = step.get('number')
                if type(number) is not int or number < 1 or number != len(steps):
                    raise PrismError('RECOVERY_REQUIRED', 'Recovery checkpoint does not identify the latest native step.')
                step_dir = operation_dir / f'step-{number:02d}'
                script, log, done = (checkpoint_path(key) for key in ('script', 'log', 'done'))
                if (script != step_dir / 'run.pzc' or log != script.with_suffix('.log')
                        or done != step_dir / 'completed.txt' or step.get('script') != str(script)
                        or step.get('log') != str(log)):
                    raise PrismError('RECOVERY_REQUIRED', 'Recovery evidence paths do not match the owned native step.')
                token = checkpoint.get('token')
                prefix = f'{run_id}:{number}:'
                if (not isinstance(token, str) or not token.startswith(prefix)
                        or len(token[len(prefix):]) != 32
                        or any(c not in '0123456789abcdef' for c in token[len(prefix):])
                        or step.get('completion_token') != token):
                    raise PrismError('RECOVERY_REQUIRED', 'Recovery completion token does not match the native step.')
                script_data, script_evidence = _recovery_bytes(script)
                if script_evidence['sha256'] != step.get('script_sha256'):
                    raise PrismError('RECOVERY_REQUIRED', 'The native script fingerprint changed; quarantine remains.')
                try:
                    script_lines = script_data.decode(script_encoding()).splitlines()
                except (UnicodeDecodeError, LookupError):
                    try:
                        script_lines = script_data.decode('utf-8-sig').splitlines()
                    except UnicodeDecodeError as exc:
                        raise PrismError('RECOVERY_REQUIRED', 'The native script is no longer decodable.') from exc
                if f'WText {quote(token)}' not in script_lines or f'OpenOutput {quote(done)}, clear' not in script_lines:
                    raise PrismError('RECOVERY_REQUIRED', 'The native script does not contain its recorded completion output.')
                started_at_ns = step.get('started_at_ns')
                if type(started_at_ns) is not int or started_at_ns <= 0:
                    raise PrismError('RECOVERY_REQUIRED', 'The native step has no reliable dispatch timestamp.')
                log_data, log_evidence = _recovery_bytes(log)
                if log_evidence['mtime_ns'] < started_at_ns:
                    raise PrismError('RECOVERY_REQUIRED', 'The native log predates this dispatch; quarantine remains.')
                logtext = decode_log(log_data).rstrip()
                terminal_error = logtext.endswith('PROBLEM! Not completed because of error.')
                completion_data = _recovery_bytes(done, optional=True)
                complete = bool(completion_data and completion_data[1]['mtime_ns'] >= started_at_ns
                                and decode_log(completion_data[0]).strip() == token
                                and logtext.endswith('COMPLETE! No Errors.'))
                running_path = verify_running_application()
                report['application_running'] = bool(running_path)
                evidence = {'checkpoint': checkpoint_evidence, 'operation': operation_evidence,
                            'script': script_evidence, 'native_log': log_evidence}
                if completion_data is not None:
                    evidence['completion_output'] = completion_data[1]
                report['evidence'] = evidence
                if not terminal_error and not complete:
                    raise PrismError('RECOVERY_REQUIRED', 'No matching terminal native evidence; quarantine remains.',
                                     run_id=run_id, application_running=bool(running_path),
                                     native_state='unknown_or_active',
                                     process_absence_is_not_terminal_evidence=True)

                outcome = 'failed' if terminal_error else 'completed'
                if terminal_error and running_path:
                    _dismiss_script_dialog(script)
                    report['error_dialog_dismissal'] = 'attempted_exact_script_only'
                elif terminal_error:
                    report['error_dialog_dismissal'] = 'application_not_running'

                if running_path and (_script_dialogs(script) or step.get('native_cleanup_uncertain')):
                    raise PrismError('RECOVERY_REQUIRED', 'Terminal output exists, but native controller cleanup is unverified. Preserve open documents and close Prism before recovering this run.',
                                     run_id=run_id, native_terminal_evidence_verified=True,
                                     native_controller_cleanup_verified=False)

                for item in evidence.values():
                    current = _recovery_bytes(Path(item['path']))
                    if current[1]['sha256'] != item['sha256'] or current[1]['mtime_ns'] != item['mtime_ns']:
                        raise PrismError('RECOVERY_REQUIRED', 'Recovery evidence changed before quarantine could be cleared.',
                                         path=item['path'])
                recovered_at = time.time()
                native_recovery = {'recovery_id': recovery_id, 'record_path': str(record_path),
                                   'native_outcome': outcome, 'terminal_evidence_verified': True,
                                   'semantic_completion_verified': False, 'at': recovered_at}
                prior_status = operation.get('status')
                if prior_status not in ('succeeded', 'failed'):
                    operation.update(status='failed', completed_at=recovered_at,
                                     error=PrismError('RECOVERED_UNVERIFIED_OPERATION',
                                                      'Native execution ended; the interrupted semantic operation was not verified.',
                                                      native_outcome=outcome).as_dict())
                if step.get('status') not in ('succeeded', 'failed'):
                    step.update(status='failed', completed_at=recovered_at)
                step['recovery'] = native_recovery
                operation.setdefault('recoveries', []).append(native_recovery)
                report.update(status='terminal_evidence_verified', quarantined=True,
                              native_outcome=outcome, operation_status=operation['status'],
                              prior_operation_status=prior_status, semantic_completion_verified=False,
                              completed_at=recovered_at)
                write_json(record_path, report)
                write_json(operation_path, operation)
                current_checkpoint = _recovery_bytes(inflight)
                if current_checkpoint[1]['sha256'] != checkpoint_evidence['sha256']:
                    raise PrismError('RECOVERY_REQUIRED', 'Global quarantine changed while recovery was recorded.')
                inflight.unlink()
                report.update(status='quarantine_cleared', quarantine_cleared=True, quarantined=False)
                write_json(record_path, report)
                return {'ok': True, **report}
        except PrismError as exc:
            report.update(status='blocked', quarantined=(CONTROL_ROOT / 'inflight.json').exists(),
                          completed_at=time.time(), error=exc.as_dict())
            exc.details.setdefault('recovery_id', recovery_id)
            exc.details.setdefault('recovery_record', str(record_path))
            try:
                write_json(record_path, report)
            except (OSError, ValueError) as record_error:
                exc.details.setdefault('recovery_record_write_error', type(record_error).__name__)
            raise
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
            cleared = report['quarantine_cleared']
            error = PrismError('RECOVERY_RECORD_FAILED' if cleared else 'RECOVERY_REQUIRED',
                               'Native uncertainty was cleared, but the final recovery record could not be saved.' if cleared
                               else 'Recovery could not complete; no quarantine was released.',
                               cause=type(exc).__name__, recovery_id=recovery_id, recovery_record=str(record_path),
                               quarantine_cleared=cleared, quarantined=(CONTROL_ROOT / 'inflight.json').exists())
            report.update(status='recording_failed' if cleared else 'blocked', quarantined=(CONTROL_ROOT / 'inflight.json').exists(),
                          completed_at=time.time(), error=error.as_dict())
            try:
                write_json(record_path, report)
            except (OSError, ValueError) as record_error:
                error.details['recovery_record_write_error'] = type(record_error).__name__
            raise error from exc

    def status(self, run_id: str) -> dict:
        if not run_id or any(c not in '0123456789abcdef' for c in run_id) or len(run_id) != 32:
            raise PrismError('INVALID_RUN_ID', 'Run ID must be 32 hexadecimal characters.')
        path = self.state / 'runs' / run_id / 'operation.json'
        if not path.is_file():
            raise PrismError('RUN_NOT_FOUND', 'No recorded operation has this run ID.')
        return json.loads(path.read_text(encoding='utf-8'))
