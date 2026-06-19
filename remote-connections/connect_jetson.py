import os
import shutil
import subprocess
import sys
import paramiko
import time

HOST = os.environ.get("JETSON_HOST", "192.168.1.9")
PORT = int(os.environ.get("JETSON_PORT", "22"))
USER = os.environ.get("JETSON_USER", "jetson1")
PASSWORD = os.environ.get("JETSON_PASSWORD", "")
REMOTE_DIR = "/home/jetson1/jetsonorin-utils"


def setup_ssh_key():
    key_path = os.path.expanduser("~/.ssh/id_ed25519")
    pub_key_path = key_path + ".pub"

    if not os.path.exists(key_path):
        print("[*] Generating SSH key...")
        subprocess.run(["ssh-keygen", "-t", "ed25519", "-f", key_path, "-N", ""], capture_output=True)

    if not os.path.exists(pub_key_path):
        print("[-] Public key not found.")
        return False

    with open(pub_key_path) as f:
        pub_key = f.read().strip()

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(HOST, port=PORT, username=USER, password=PASSWORD, timeout=10)
        client.exec_command(
            f'mkdir -p ~/.ssh && echo "{pub_key}" >> ~/.ssh/authorized_keys '
            f"&& sort -u ~/.ssh/authorized_keys -o ~/.ssh/authorized_keys "
            f"&& chmod 600 ~/.ssh/authorized_keys && chmod 700 ~/.ssh"
        )
        print("[+] SSH key installed on Jetson")
        client.close()
        return True
    except Exception as e:
        print(f"[-] SSH key install skipped: {e}")
        return False


def open_ssh_terminal():
    terms = [
        ("gnome-terminal", ["gnome-terminal", "--", "bash", "-c",
         f"ssh -t -o StrictHostKeyChecking=no {USER}@{HOST} 'cd {REMOTE_DIR} && exec bash -l'; exec bash"]),
        ("x-terminal-emulator", ["x-terminal-emulator", "-e",
         f"ssh -t -o StrictHostKeyChecking=no {USER}@{HOST} 'cd {REMOTE_DIR} && exec bash -l'"]),
        ("xterm", ["xterm", "-e",
         f"ssh -t -o StrictHostKeyChecking=no {USER}@{HOST} 'cd {REMOTE_DIR} && exec bash -l'"]),
    ]
    for name, cmd in terms:
        if shutil.which(name):
            print(f"[*] Opening {name} — SSH to {USER}@{HOST}:{REMOTE_DIR}")
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
    print("[-] No terminal emulator found, using inline shell only.")
    return False


def get_connection():
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(HOST, port=PORT, username=USER, password=PASSWORD, timeout=10)
    return client


def remote_cmd(client, command):
    stdin, stdout, stderr = client.exec_command(f"cd {REMOTE_DIR} && {command}", timeout=30)
    out = stdout.read().decode().strip()
    err = stderr.read().decode().strip()
    return out, err


def stream_status(client):
    stdin, stdout, stderr = client.exec_command(
        "ss -tlnp | grep 5000 || echo 'not running'", timeout=5
    )
    return stdout.read().decode().strip()


def show_banner(client):
    info, _ = remote_cmd(client, "hostname && uname -m && uptime -p")
    lines = [line for line in info.split("\n") if line.strip()]
    hostname = lines[0] if len(lines) > 0 else HOST
    print(f"[+] Connected: {hostname}")
    print(f"[+] {chr(10).join(lines[1:])}")

    running = stream_status(client)
    if "5000" in running:
        print(f"[+] Stream active at http://{HOST}:5000")
    else:
        print("[+] Stream not running (type 'stream' to start)")


def interactive_shell(client):
    print()
    print("  Commands:")
    print("    stream              Start/restart the video stream server")
    print("    status              Show stream and board status")
    print("    detect              Run YOLO detection on a test frame")
    print("    ls / tree           List remote project files")
    print("    pull                Git pull latest code from GitHub")
    print("    exit / Ctrl+C       Disconnect and exit")
    print()

    while True:
        try:
            cmd = input("jetson> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not cmd:
            continue

        if cmd == "exit" or cmd == "quit":
            break

        elif cmd == "stream":
            print("[*] Starting stream server on Jetson...")
            remote_cmd(client, f"pkill -f 'stream.py' 2>/dev/null; sleep 1")
            time.sleep(1)
            transport = client.get_transport()
            chan = transport.open_session()
            chan.exec_command(
                f"cd {REMOTE_DIR} && printf '2\\n\\n2\\n' | nohup python3 -u stream.py > /tmp/stream.log 2>&1 & disown"
            )
            chan.close()
            for i in range(15):
                running = stream_status(client)
                if "5000" in running:
                    print(f"[+] Stream running at http://{HOST}:5000 (took {i+1}s)")
                    break
                time.sleep(1)
            else:
                log, _ = remote_cmd(client, "tail -10 /tmp/stream.log 2>/dev/null || true")
                print(f"[-] Stream failed to start in 15s:\n{log[:500]}")

        elif cmd == "status":
            show_banner(client)
            procs, _ = remote_cmd(client, "ps aux | grep -E 'stream.py|detect' | grep -v grep || true")
            if procs:
                print(f"[+] Active processes:\n{procs}")

        elif cmd == "detect":
            print("[*] Running detection test...")
            chan = client.get_transport().open_session()
            chan.exec_command(f"cd {REMOTE_DIR} && python3 2>&1")
            chan.send("import cv2\ncap=cv2.VideoCapture(0,cv2.CAP_V4L2)\nret,frame=cap.read()\nprint(f'Frame: {frame.shape}' if ret else 'No frame')\ncap.release()\n")
            chan.shutdown_write()
            out = chan.recv(4096).decode().strip()
            chan.close()
            print(out)

        elif cmd == "ls":
            out, _ = remote_cmd(client, f"cd {REMOTE_DIR} && ls -la")
            print(out)

        elif cmd == "tree":
            out, _ = remote_cmd(client, f"cd {REMOTE_DIR} && find . -not -path '*/__pycache__/*' -not -path '*/.git/*' -not -name '*.pyc' | head -40")
            print(out)

        elif cmd.startswith("pull"):
            out, err = remote_cmd(client, "cd ~/jetsonorin-utils && git pull 2>&1 || echo 'Not a git repo'")
            print(out)

        else:
            out, err = remote_cmd(client, cmd)
            if out:
                print(out)
            if err:
                print(err)


def main():
    print("=" * 52)
    print("   JETSON ORIN REMOTE CONTROL")
    print("   jetsonorin-arducam-detections")
    print("=" * 52)

    try:
        client = get_connection()
    except Exception as e:
        print(f"[-] Connection failed: {e}")
        sys.exit(1)

    setup_ssh_key()
    open_ssh_terminal()
    show_banner(client)
    interactive_shell(client)

    client.close()
    print("\n[#] Disconnected.")


if __name__ == "__main__":
    main()
