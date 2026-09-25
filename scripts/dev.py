"""Start and supervise the local Tichu frontend and backend together."""

import os
from pathlib import Path
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / 'backend'
FRONTEND = ROOT / 'frontend'
ENGINE = ROOT.parent / 'tichu' / 'src'


def require_command(name: str) -> str:
    """Find an executable required to run the development services.

    Parameters:
        name: Executable to locate on PATH.
    Returns:
        Absolute executable path.
    Raises:
        RuntimeError: The executable is not installed or not on PATH.
    """
    command = shutil.which(name)
    if command is None:
        raise RuntimeError(f'{name} is required. Install it and run make dev again.')
    return command


def prepare() -> Path:
    """Create local configuration and install dependencies if they are missing.

    Returns:
        Backend virtual environment Python executable.
    Raises:
        RuntimeError: A required tool is unavailable.
        OSError: Configuration cannot be written.
        subprocess.CalledProcessError: Dependency installation fails.
    """
    require_command('node')
    env_file = ROOT / '.env'
    if not env_file.exists():
        env_file.write_text(
            f'TICHU_JWT_SECRET={secrets.token_hex(32)}\n'
            'TICHU_PUBLIC_BASE_URL=http://localhost:8000\n'
            'VITE_API_BASE_URL=/api\n'
            'VITE_PROXY_TARGET=http://127.0.0.1:8000\n'
        )
        env_file.chmod(0o600)
    python = BACKEND / '.venv' / 'bin' / 'python'
    if not python.exists() or subprocess.run(
        [str(python), '-c', 'import redis'], capture_output=True
    ).returncode:
        subprocess.run([require_command('uv'), 'sync'], cwd=BACKEND, check=True)
    if not (FRONTEND / 'node_modules' / 'vite' / 'bin' / 'vite.js').exists():
        subprocess.run([require_command('npm'), 'ci'], cwd=FRONTEND, check=True)
    return python


def assert_ports_available():
    """Check the two fixed development ports without stopping unrelated processes.

    Raises:
        RuntimeError: Another process is using a required port.
    """
    for port in (8000, 5173):
        with socket.socket() as probe:
            try:
                probe.bind(('127.0.0.1', port))
            except OSError as error:
                raise RuntimeError(f'Port {port} is busy. Stop the existing server, then run make dev again.') from error


def stop_processes(processes: list[subprocess.Popen]):
    """Stop both service process groups, including the backend reload worker.

    Parameters:
        processes: Service processes started by this launcher.
    """
    for process in processes:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    for process in processes:
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()


def wait_until_ready(processes: list[subprocess.Popen]):
    """Wait for both HTTP services and detect early startup failures.

    Parameters:
        processes: Service processes to monitor.
    Raises:
        RuntimeError: A service exits or startup takes more than thirty seconds.
    """
    pending = {'http://127.0.0.1:8000/health', 'http://127.0.0.1:5173/'}
    deadline = time.monotonic() + 30
    while pending and time.monotonic() < deadline:
        if any(process.poll() is not None for process in processes):
            raise RuntimeError('A service exited during startup. See its output above.')
        for url in list(pending):
            try:
                with urlopen(url, timeout=1) as response:
                    if response.status == 200:
                        pending.remove(url)
            except (URLError, TimeoutError):
                pass
        if pending:
            time.sleep(.2)
    if pending:
        raise RuntimeError('A service did not become ready within 30 seconds.')


def interrupt(signum, frame):
    """Route termination signals through the launcher's cleanup block.

    Parameters:
        signum: Received signal number.
        frame: Interrupted stack frame.
    Raises:
        KeyboardInterrupt: Triggers orderly service shutdown.
    """
    raise KeyboardInterrupt


def main() -> int:
    """Start both services with live source reloading until interrupted.

    Returns:
        Zero for a normal stop, otherwise one for startup or service failure.
    """
    processes = []
    try:
        assert_ports_available()
        python = prepare()
        environment = os.environ.copy()
        environment['PYTHONPATH'] = os.pathsep.join([str(ENGINE), str(BACKEND), environment.get('PYTHONPATH', '')])
        environment['PYTHONDONTWRITEBYTECODE'] = '1'
        environment['VITE_PROXY_TARGET'] = 'http://127.0.0.1:8000'
        commands = [
            (BACKEND, [str(python), '-m', 'uvicorn', 'app.main:app', '--env-file', str(ROOT / '.env'), '--host', '0.0.0.0', '--port', '8000', '--reload', '--reload-dir', str(BACKEND / 'app'), '--reload-dir', str(ENGINE / 'tichu'), '--no-access-log']),
            (FRONTEND, [require_command('node'), str(FRONTEND / 'node_modules/vite/bin/vite.js'), '--host', '0.0.0.0', '--port', '5173', '--strictPort']),
        ]
        signal.signal(signal.SIGTERM, interrupt)
        for cwd, command in commands:
            processes.append(subprocess.Popen(command, cwd=cwd, env=environment, start_new_session=True))
        wait_until_ready(processes)
        print('\nTichu is ready: http://localhost:5173/\nBoth services reload source changes. Ctrl+C stops both.\n', flush=True)
        while all(process.poll() is None for process in processes):
            time.sleep(.3)
        raise RuntimeError('A service exited. Stopping the other service too.')
    except KeyboardInterrupt:
        print('\nStopping frontend and backend…', flush=True)
        return 0
    except (RuntimeError, OSError, subprocess.CalledProcessError) as error:
        print(f'Cannot run Tichu: {error}', file=sys.stderr)
        return 1
    finally:
        stop_processes(processes)


if __name__ == '__main__':
    sys.exit(main())
