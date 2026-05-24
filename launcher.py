import subprocess, sys, os, signal, atexit, time, shutil

# Get script directory
script_dir = os.path.dirname(os.path.abspath(__file__))
backend_dir = os.path.join(script_dir, 'backend')
frontend_dir = os.path.join(script_dir, 'frontend')

backend = None
frontend = None


def find_npx():
    """Find npx.cmd full path"""
    # Try common locations
    for p in [r'D:\Nodejs\npx.cmd', r'C:\Program Files\nodejs\npx.cmd']:
        if os.path.exists(p):
            return p
    # Try PATH
    found = shutil.which('npx.cmd') or shutil.which('npx')
    if found:
        return found
    print('ERROR: npx.cmd not found. Please install Node.js or add it to PATH.')
    sys.exit(1)


def find_python():
    """Find Python executable"""
    # Try current Python
    if sys.executable:
        return sys.executable
    # Try common locations
    for p in [r'D:\Anaconda\python.exe', r'D:\python\python.exe']:
        if os.path.exists(p):
            return p
    # Try PATH
    found = shutil.which('python')
    if found:
        return found
    print('ERROR: Python not found.')
    sys.exit(1)


def cleanup():
    """Kill both processes on exit"""
    for proc, name in [(backend, 'Backend'), (frontend, 'Frontend')]:
        if proc and proc.poll() is None:
            print(f'Stopping {name}...')
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


atexit.register(cleanup)
signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
signal.signal(signal.SIGINT, lambda *_: sys.exit(0))


if __name__ == "__main__":
    npx_path = find_npx()
    python_path = find_python()
    print(f'Using npx   : {npx_path}')
    print(f'Using Python: {python_path}')
    print(f'Backend dir : {backend_dir}')
    print(f'Frontend dir: {frontend_dir}')
    print()

    # Check directories
    if not os.path.exists(backend_dir):
        print(f'ERROR: Backend directory not found: {backend_dir}')
        sys.exit(1)
    if not os.path.exists(frontend_dir):
        print(f'ERROR: Frontend directory not found: {frontend_dir}')
        sys.exit(1)

    # Start backend (port 8088, with auto-reload)
    try:
        backend = subprocess.Popen(
            [python_path, '-m', 'uvicorn', 'app.main:app', '--host', '0.0.0.0', '--port', '8088', '--reload'],
            cwd=backend_dir,
        )
        print(f'Backend started (PID: {backend.pid})')
    except Exception as e:
        print(f'ERROR starting backend: {e}')
        sys.exit(1)

    # Start frontend
    try:
        frontend = subprocess.Popen(
            [npx_path, 'vite', 'dev', '--host'],
            cwd=frontend_dir,
        )
        print(f'Frontend started (PID: {frontend.pid})')
    except Exception as e:
        print(f'ERROR starting frontend: {e}')
        sys.exit(1)

    print()
    print('=== AgentHub Services ===')
    print(f'Backend  : http://127.0.0.1:8088')
    print(f'Frontend : http://localhost:3000')
    print()
    print('Press Ctrl+C to stop both services.')

    try:
        while True:
            if backend.poll() is not None:
                print(f'Backend exited (code {backend.returncode}), restarting...')
                backend = subprocess.Popen(
                    [python_path, '-m', 'uvicorn', 'app.main:app', '--host', '0.0.0.0', '--port', '8088', '--reload'],
                    cwd=backend_dir,
                )
            if frontend.poll() is not None:
                print(f'Frontend exited (code {frontend.returncode})')
                break
            time.sleep(2)
    except KeyboardInterrupt:
        print('\nShutting down...')
    finally:
        cleanup()
