import sys
import os
import shutil
import re
import socket
import pygame
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QPushButton, QFileDialog,
    QListWidget, QListWidgetItem, QMessageBox, QLabel, QHBoxLayout,
    QCheckBox, QMainWindow, QStackedWidget, QToolBar, QLineEdit,
    QTableWidget, QTableWidgetItem, QProgressBar
)
from PySide6.QtCore import Qt, Signal, QThread
from PySide6.QtGui import QIcon
from mutagen import File
import yt_dlp

# ---------- Music Organizer ----------
class MusicOrganizerApp(QWidget):
    def __init__(self):
        super().__init__()
        self.initUI()
        self.current_playing_item = None
        pygame.mixer.init()

    def initUI(self):
        self.setWindowTitle("Music Organizer")
        layout = QVBoxLayout()

        self.select_folder_btn = QPushButton("Select Music Folder")
        self.select_folder_btn.clicked.connect(self.select_folder)
        layout.addWidget(self.select_folder_btn)

        self.music_list_widget = QListWidget()
        self.music_list_widget.setDragDropMode(QListWidget.InternalMove)
        layout.addWidget(self.music_list_widget)

        self.delete_button = QPushButton("Delete Selected Music")
        self.delete_button.clicked.connect(self.delete_selected_music)
        layout.addWidget(self.delete_button)

        self.save_list_btn = QPushButton("Save Reordered List to New Folder")
        self.save_list_btn.clicked.connect(self.save_reordered_list)
        layout.addWidget(self.save_list_btn)

        self.media_info_label = QLabel("Media Info: ")
        layout.addWidget(self.media_info_label)

        self.toggle_play_button = QCheckBox("Enable Play/Pause on Click")
        layout.addWidget(self.toggle_play_button)

        self.setLayout(layout)
        self.music_list_widget.model().rowsMoved.connect(self.update_numbers)
        self.music_list_widget.itemClicked.connect(self.update_media_info)
        self.music_list_widget.itemClicked.connect(self.play_pause_music)

    def select_folder(self):
        folder_path = QFileDialog.getExistingDirectory(self, "Select Music Folder")
        if folder_path:
            self.load_music_files(folder_path)

    def load_music_files(self, folder_path):
        self.music_list_widget.clear()
        for idx, filename in enumerate(sorted(os.listdir(folder_path))):
            if filename.endswith((".mp3", ".wav", ".flac")):
                item_text = f"{idx+1}. {filename}"
                item = QListWidgetItem(item_text)
                item.setData(Qt.UserRole, os.path.join(folder_path, filename))
                item.setIcon(QIcon("play_icon.png"))
                self.music_list_widget.addItem(item)

    def delete_selected_music(self):
        selected_items = self.music_list_widget.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "Warning", "Please select a music to delete.")
            return
        for item in selected_items:
            if self.current_playing_item == item:
                pygame.mixer.music.stop()
                self.current_playing_item.setIcon(QIcon("play_icon.png"))
                self.current_playing_item = None
            self.music_list_widget.takeItem(self.music_list_widget.row(item))
        self.update_numbers()
        self.media_info_label.setText("Media Info: ")

    def update_numbers(self):
        for idx in range(self.music_list_widget.count()):
            item = self.music_list_widget.item(idx)
            filename = os.path.basename(item.data(Qt.UserRole))
            item.setText(f"{idx+1}. {filename}")

    def update_media_info(self, item):
        file_path = item.data(Qt.UserRole)
        audio = File(file_path)
        if audio:
            info = f"Title: {audio.get('title', ['Unknown'])[0]}, Artist: {audio.get('artist', ['Unknown'])[0]}, Duration: {audio.info.length:.2f}s"
            self.media_info_label.setText(f"Media Info: {info}")
        else:
            self.media_info_label.setText("Media Info: Unable to read file.")

    def play_pause_music(self, item):
        if self.toggle_play_button.isChecked():
            if self.current_playing_item == item:
                pygame.mixer.music.stop()
                item.setIcon(QIcon("play_icon.png"))
                self.current_playing_item = None
            else:
                if self.current_playing_item:
                    pygame.mixer.music.stop()
                    self.current_playing_item.setIcon(QIcon("play_icon.png"))
                pygame.mixer.music.load(item.data(Qt.UserRole))
                pygame.mixer.music.play()
                item.setIcon(QIcon("stop_icon.png"))
                self.current_playing_item = item

    def save_reordered_list(self):
        save_folder = QFileDialog.getExistingDirectory(self, "Select Folder to Save Ordered List")
        if save_folder:
            for idx in range(self.music_list_widget.count()):
                item = self.music_list_widget.item(idx)
                original_path = item.data(Qt.UserRole)
                new_path = os.path.join(save_folder, f"{idx+1}. {os.path.basename(original_path)}")
                shutil.copy2(original_path, new_path)
            QMessageBox.information(self, "Success", "Music list saved successfully!")

# ---------- Download Page ----------
class DownloadPage(QWidget):
    def __init__(self):
        super().__init__()
        self.folder_path = ""
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        folder_layout = QHBoxLayout()
        self.folder_label = QLabel("Folder: Not selected yet")
        folder_button = QPushButton("Select Folder")
        folder_button.clicked.connect(self.select_folder)
        folder_layout.addWidget(folder_button)
        folder_layout.addWidget(self.folder_label)
        layout.addLayout(folder_layout)

        url_layout = QHBoxLayout()
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("Paste YouTube URL here...")
        url_layout.addWidget(QLabel("URL:"))
        url_layout.addWidget(self.url_input)
        layout.addLayout(url_layout)

        self.download_button = QPushButton("Download")
        self.download_button.clicked.connect(self.start_download)
        layout.addWidget(self.download_button)

        self.download_list = QTableWidget(0,2)
        self.download_list.setHorizontalHeaderLabels(["Song Name", "Status"])
        self.download_list.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.download_list)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        layout.addWidget(QLabel("Download Progress:"))
        layout.addWidget(self.progress_bar)

        self.message_list = QListWidget()
        layout.addWidget(QLabel("Messages:"))
        layout.addWidget(self.message_list)

        self.setLayout(layout)

    def select_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Folder")
        if folder:
            self.folder_path = folder
            self.folder_label.setText(f"Folder: {folder}")

    def check_internet(self):
        try:
            socket.create_connection(("8.8.8.8", 53), timeout=3)
            return True
        except OSError:
            return False

    def start_download(self):
        url = self.url_input.text()
        if not url:
            self.message_list.addItem("Please enter a URL.")
            return

        if not self.folder_path:
            self.message_list.addItem("Please select a folder first.")
            folder = QFileDialog.getExistingDirectory(self, "Select Folder")
            if folder:
                self.folder_path = folder
                self.folder_label.setText(f"Folder: {folder}")
            else:
                self.message_list.addItem("Folder selection required.")
                return

        if not self.check_internet():
            self.message_list.addItem("No internet connection. Connect to the internet and try again.")
            return

        self.download_thread = DownloadThread(url, self.folder_path)
        self.download_thread.progress.connect(self.update_progress)
        self.download_thread.result.connect(self.download_finished)
        self.download_thread.start()

    def update_progress(self, val):
        self.progress_bar.setValue(val)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: 1px solid #555;
                border-radius: 5px;
                text-align: center;
            }
            QProgressBar::chunk {
                background-color: #4CAF50;
            }
        """)
        if val >= 100:
            self.progress_bar.setFormat("Done")
        else:
            self.progress_bar.setFormat("%p%")

    def download_finished(self, title, status):
        self.message_list.addItem(f"{title}: {status}")
        if status == "Success":
            row = self.download_list.rowCount()
            self.download_list.insertRow(row)
            self.download_list.setItem(row, 0, QTableWidgetItem(title))
            self.download_list.setItem(row, 1, QTableWidgetItem(status))
        self.url_input.clear()

class DownloadThread(QThread):
    progress = Signal(int)
    result = Signal(str, str)

    def __init__(self, url, folder):
        super().__init__()
        self.url = url
        self.folder = folder

    def run(self):
        try:
            if "&list=" in self.url:
                self.url = self.url.split("&list=")[0]

            ydl_opts = {
                'format': 'bestaudio/best',
                'outtmpl': f"{self.folder}/%(title)s.%(ext)s",
                'postprocessors':[{'key':'FFmpegExtractAudio','preferredcodec':'mp3','preferredquality':'192'}],
                'noplaylist': True,
                'progress_hooks':[self.on_progress]
            }

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(self.url, download=True)
                title = info.get("title","Unknown")
                self.result.emit(title, "Success")
        except Exception as e:
            self.result.emit("Unknown", f"Error: {str(e)}")

    def on_progress(self,d):
        if d['status'] == 'downloading':
            percent = float(re.sub(r'\x1b\[[0-9;]*m','',d.get('_percent_str','0.0%')).strip('%'))
            self.progress.emit(int(percent))

# ---------- Main Window ----------
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("🎵 Easy MP3 Downloader & Organizer")
        self.setGeometry(400,150,800,500)

        self.stack = QStackedWidget()
        self.download_page = DownloadPage()
        self.organizer_page = MusicOrganizerApp()
        self.stack.addWidget(self.download_page)
        self.stack.addWidget(self.organizer_page)
        self.setCentralWidget(self.stack)

        self.toolbar = QToolBar()
        self.addToolBar(self.toolbar)

        self.download_btn = QPushButton("Download")
        self.organizer_btn = QPushButton("Organizer")
        self.download_btn.clicked.connect(lambda:self.switch_page(self.download_page))
        self.organizer_btn.clicked.connect(lambda:self.switch_page(self.organizer_page))

        self.toolbar.addWidget(self.download_btn)
        self.toolbar.addWidget(self.organizer_btn)

        # Dark/Light toggle
        self.theme_btn = QPushButton("🌙")
        self.theme_btn.setCheckable(True)
        self.theme_btn.clicked.connect(self.toggle_theme)
        self.toolbar.addWidget(self.theme_btn)

        self.statusBar().showMessage("© 2025 Your Company - All rights reserved")
        self.current_theme = "light"
        self.switch_page(self.download_page)
        self.show()

    def switch_page(self, page):
        self.stack.setCurrentWidget(page)
        # Seçili butonu belirgin yap
        self.download_btn.setStyleSheet("font-weight:bold;" if page==self.download_page else "")
        self.organizer_btn.setStyleSheet("font-weight:bold;" if page==self.organizer_page else "")

    def toggle_theme(self):
        if self.theme_btn.isChecked():
            self.setStyleSheet("""
                QWidget { background:#121212; color:#e0e0e0; }
                QLineEdit, QTableWidget { background:#1e1e1e; color:#e0e0e0; }
                QPushButton { background:#1e1e1e; color:#fff; }
                QListWidget { background:#1e1e1e; color:#fff; }
            """)
            self.theme_btn.setText("☀️")
            self.current_theme = "dark"
        else:
            self.setStyleSheet("")
            self.theme_btn.setText("🌙")
            self.current_theme = "light"

if __name__=="__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    sys.exit(app.exec())
