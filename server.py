import socket
import threading
import subprocess
import os
import json
import uuid
import requests
from urllib.parse import urlparse

class TranscoderServer:
    def __init__(self):  # Fixed __init__
        self.host = '0.0.0.0'
        self.port = 5000
        self.ffmpeg_path = 'ffmpeg'
        self.temp_dir = 'temp_media'
        os.makedirs(self.temp_dir, exist_ok=True)

    def start(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind((self.host, self.port))
            s.listen()
            print(f"Server running on {self.host}:{self.port}")
            while True:
                conn, addr = s.accept()
                threading.Thread(target=self.handle_client, args=(conn, addr), daemon=True).start()

    def handle_client(self, conn, addr):
        try:
            config = json.loads(self.recv_until(conn, b'\n\n').decode())
            if config['source_type'] == 'file':
                self.process_file(conn, config)
            elif config['source_type'] == 'url':
                self.process_url(conn, config)
        except Exception as e:
            conn.sendall(json.dumps({"status": "error", "message": str(e)}).encode() + b'\n\n')
        finally:
            conn.close()

    def process_file(self, conn, config):
        temp_in = os.path.join(self.temp_dir, f"in_{uuid.uuid4()}")
        with open(temp_in, 'wb') as f:
            remaining = config['file_size']
            while remaining > 0:
                data = conn.recv(min(4096, remaining))
                if not data:
                    break
                f.write(data)
                remaining -= len(data)

        temp_out = os.path.join(self.temp_dir, f"out_{uuid.uuid4()}.{config['format']}")
        self.run_ffmpeg(conn, config, temp_in, temp_out)
        self.send_file(conn, temp_out)
        os.remove(temp_in)
        os.remove(temp_out)

    def process_url(self, conn, config):
        try:
            parsed = urlparse(config['url'])
            if not all([parsed.scheme, parsed.netloc]):
                raise ValueError("Invalid URL")

            temp_in = os.path.join(self.temp_dir, f"url_{uuid.uuid4()}")
            try:
                cmd = ['yt-dlp', '-f', 'best', '-o', f"{temp_in}.%(ext)s", config['url']]
                subprocess.run(cmd, check=True)
                for file in os.listdir(self.temp_dir):
                    if file.startswith(os.path.basename(temp_in)):
                        temp_in_full = os.path.join(self.temp_dir, file)
                        break
                else:
                    raise Exception("Downloaded file not found.")
            except Exception:
                with requests.get(config['url'], stream=True) as r:
                    r.raise_for_status()
                    with open(temp_in, 'wb') as f:
                        for chunk in r.iter_content(8192):
                            f.write(chunk)
                temp_in_full = temp_in

            temp_out = os.path.join(self.temp_dir, f"out_{uuid.uuid4()}.{config['format']}")
            self.run_ffmpeg(conn, config, temp_in_full, temp_out)
            self.send_file(conn, temp_out)
            os.remove(temp_in_full)
            os.remove(temp_out)
        except Exception as e:
            raise Exception(f"URL processing failed: {str(e)}")

    def run_ffmpeg(self, conn, config, input_path, output_path):
        cmd = self.build_command(config, input_path, output_path)
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        for line in process.stdout:
            print(line.strip())
            if 'time=' in line:
                try:
                    time_str = line.split('time=')[1].split()[0]
                    h, m, s = map(float, time_str.split(':'))
                    current_time = h * 3600 + m * 60 + s
                    progress = int(min(99, (current_time / self.estimate_duration(input_path)) * 100))
                    conn.sendall(json.dumps({"progress": progress}).encode() + b'\n\n')
                except:
                    pass
        if process.wait() != 0:
            raise Exception("Transcoding failed")

    def estimate_duration(self, file_path):
        try:
            result = subprocess.run([self.ffmpeg_path, '-i', file_path], stderr=subprocess.PIPE, text=True)
            for line in result.stderr.splitlines():
                if "Duration:" in line:
                    parts = line.split("Duration:")[1].split(",")[0].strip()
                    h, m, s = map(float, parts.split(":"))
                    return h * 3600 + m * 60 + s
        except:
            return 60
        return 60

    def build_command(self, config, input_path, output_path):
        base = [self.ffmpeg_path, '-y', '-i', input_path]
        if config['format'] == 'mp4':
            return base + ['-c:v', 'libx264', '-preset', 'fast', '-c:a', 'aac', output_path]
        elif config['format'] == 'mov':
            return base + ['-c:v', 'mpeg4', '-qscale:v', '2', '-c:a', 'pcm_s16le', output_path]
        else:
            return base + ['-c:v', 'libvpx', '-c:a', 'libvorbis', output_path]

    def send_file(self, conn, file_path):
        size = os.path.getsize(file_path)
        conn.sendall(json.dumps({"status": "ready", "size": size}).encode() + b'\n\n')
        with open(file_path, 'rb') as f:
            while chunk := f.read(4096):
                conn.sendall(chunk)

    def recv_until(self, conn, delimiter):
        data = b''
        while True:
            chunk = conn.recv(1)
            if not chunk:
                break
            data += chunk
            if data.endswith(delimiter):
                break
        return data

if __name__ == "__main__":  # Fixed __name__
    TranscoderServer().start()
