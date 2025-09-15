import sys
import os
import json
import socket
from PyQt6.QtWidgets import *
from PyQt6.QtCore import QThread, pyqtSignal

class ClientWindow(QMainWindow):
    def __init__(self):  # Fixed
        super().__init__()  # Fixed
        self.setup_ui()
        self.server_ip = "192.168.78.128"  # Change to your server IP
        self.server_port = 5000

    def setup_ui(self):
        self.setWindowTitle("Media Transcoder")
        self.setFixedSize(450, 350)

        layout = QVBoxLayout()

        self.input_mode = QComboBox()
        self.input_mode.addItems(["Select File", "Enter URL"])
        self.input_mode.currentIndexChanged.connect(self.toggle_input)
        layout.addWidget(QLabel("Choose Input Type:"))
        layout.addWidget(self.input_mode)

        # File button
        self.file_btn = QPushButton("Select File")
        self.file_btn.clicked.connect(self.select_file)
        layout.addWidget(self.file_btn)

        # URL input
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("Enter media URL (http:// or https://)...")
        self.url_input.hide()
        layout.addWidget(self.url_input)

        # Format selection (Only available for file input)
        self.format_combo = QComboBox()
        self.format_combo.addItems(["MP4", "MOV"])  # Only MP4 and MOV for file input
        layout.addWidget(QLabel("Output Format:"))
        layout.addWidget(self.format_combo)

        # Progress bar
        self.progress = QProgressBar()
        layout.addWidget(self.progress)

        # Log
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        layout.addWidget(self.log)

        # Start button
        self.start_btn = QPushButton("Start Transcoding")
        self.start_btn.clicked.connect(self.start_transcode)
        layout.addWidget(self.start_btn)

        container = QWidget()
        container.setLayout(layout)
        self.setCentralWidget(container)

    def toggle_input(self, index):
        if index == 0:
            self.file_btn.show()
            self.url_input.hide()
            self.format_combo.setEnabled(True)  # Enable format selection for files
        else:
            self.file_btn.hide()
            self.url_input.show()
            self.format_combo.setEnabled(False)  # Disable format selection for URLs
            self.format_combo.setCurrentIndex(0)  # Set format to MP4 for URL input

    def select_file(self):
        path, _ = QFileDialog.getOpenFileName()
        if path:
            self.file_path = path
            self.log.append(f"Selected File: {os.path.basename(path)}")

    def start_transcode(self):
        source_type = "file" if self.input_mode.currentIndex() == 0 else "url"
        format = "mp4"  # Always set format to MP4 for URL input

        if source_type == "file":
            if not hasattr(self, 'file_path'):
                QMessageBox.critical(self, "Error", "No file selected!")
                return
            input_data = self.file_path
            format = self.format_combo.currentText().lower()  # Get selected format for file input
        else:
            input_data = self.url_input.text().strip()
            if not input_data:
                QMessageBox.critical(self, "Error", "URL cannot be empty!")
                return
            if not (input_data.startswith('http://') or input_data.startswith('https://')):
                QMessageBox.critical(self, "Error", "URL must start with http:// or https://")
                return

        self.worker = TranscoderThread(
            source_type,
            input_data,
            format,
            self.server_ip,
            self.server_port
        )
        self.worker.progress.connect(self.update_progress)
        self.worker.message.connect(self.log.append)
        self.worker.finished.connect(self.transcode_done)
        self.worker.start()
        self.start_btn.setEnabled(False)

    def update_progress(self, value):
        self.progress.setValue(value)

    def transcode_done(self, success):
        self.start_btn.setEnabled(True)
        if success:
            QMessageBox.information(self, "Done", "Transcoding completed!")
        else:
            QMessageBox.critical(self, "Failed", "Transcoding failed.")

class TranscoderThread(QThread):
    progress = pyqtSignal(int)
    message = pyqtSignal(str)
    finished = pyqtSignal(bool)

    def __init__(self, source_type, input_data, format, server_ip, server_port):  # Fixed
        super().__init__()  # Fixed
        self.source_type = source_type
        self.input_data = input_data
        self.format = format
        self.server_ip = server_ip
        self.server_port = server_port

    def run(self):
        try:
            with socket.socket() as s:
                s.connect((self.server_ip, self.server_port))

                # Prepare config
                if self.source_type == 'file':
                    config = {
                        "source_type": "file",
                        "file_size": os.path.getsize(self.input_data),
                        "format": self.format
                    }
                else:
                    config = {
                        "source_type": "url",
                        "url": self.input_data,
                        "format": self.format
                    }

                s.sendall(json.dumps(config).encode() + b'\n\n')

                if self.source_type == 'file':
                    self.message.emit("Uploading file...")
                    with open(self.input_data, 'rb') as f:
                        while chunk := f.read(4096):
                            s.sendall(chunk)

                self.message.emit("Waiting for transcoding to complete...")

                while True:
                    response = json.loads(self.recv_until(s, b'\n\n').decode())
                    if response.get("status") == "ready":
                        self.save_result(s, response["size"])
                        break
                    elif "progress" in response:
                        self.progress.emit(response["progress"])
                    elif "message" in response:
                        self.message.emit(response["message"])

                self.finished.emit(True)

        except Exception as e:
            self.message.emit(f"Error: {str(e)}")
            self.finished.emit(False)

    def recv_until(self, sock, delimiter):
        data = b''
        while True:
            chunk = sock.recv(1)
            if not chunk:
                break
            data += chunk
            if data.endswith(delimiter):
                return data[:-len(delimiter)]
        return data

    def save_result(self, sock, size):
        filename = f"converted.{self.format}"
        output_path = os.path.join(os.path.expanduser("~/Downloads"), filename)
        received = 0
        with open(output_path, 'wb') as f:
            while received < size:
                data = sock.recv(min(4096, size - received))
                if not data:
                    break
                f.write(data)
                received += len(data)
                self.progress.emit(int((received / size) * 100))

        self.message.emit(f"Saved to: {output_path}")

if __name__ == "__main__":  # Fixed
    app = QApplication(sys.argv)
    window = ClientWindow()
    window.show()
    sys.exit(app.exec())
