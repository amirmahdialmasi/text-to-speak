
import threading
import queue

from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk
import pymupdf


# ==========================================
# DOCUMENT TEXT EXTRACTION
# ==========================================

def extract_document(file_path):

    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(
            "The selected file does not exist."
        )

    extension = path.suffix.lower()

    # --------------------------------------
    # TXT FILE
    # --------------------------------------

    if extension == ".txt":

        raw_data = path.read_bytes()

        text = None

        encodings = [
            "utf-8-sig",
            "utf-8",
            "cp1256",
            "cp1252"
        ]

        for encoding in encodings:

            try:

                text = raw_data.decode(encoding)

                break

            except UnicodeDecodeError:
                continue

        # Final fallback
        if text is None:

            text = raw_data.decode(
                "utf-8",
                errors="replace"
            )

        if not text.strip():

            raise ValueError(
                "The selected TXT file is empty."
            )

        return {
            "text": text,
            "pages": None,
            "type": "TXT",
            "filename": path.name
        }

    # --------------------------------------
    # PDF FILE
    # --------------------------------------

    elif extension == ".pdf":

        page_texts = []

        with pymupdf.open(str(path)) as document:

            if document.needs_pass:

                raise ValueError(
                    "This PDF is password protected."
                )

            page_count = len(document)

            if page_count == 0:

                raise ValueError(
                    "The PDF contains no pages."
                )

            for page_number, page in enumerate(document):

                extracted = page.get_text(
                    "text",
                    sort=True
                )

                if extracted.strip():

                    page_texts.append(
                        extracted.strip()
                    )

        text = "\n\n".join(page_texts)

        if not text.strip():

            raise ValueError(
                "No selectable text was found in this PDF.\n\n"
                "It may be a scanned PDF containing images. "
                "OCR is not included in Nova TTS 4.0."
            )

        return {
            "text": text,
            "pages": page_count,
            "type": "PDF",
            "filename": path.name
        }

    else:

        raise ValueError(
            "Unsupported file format. "
            "Please select a PDF or TXT file."
        )


# ==========================================
# DOCUMENT READER WINDOW
# ==========================================

class DocumentReaderWindow:

    def __init__(self, master, on_import):

        self.master = master
        self.on_import = on_import

        self.messages = queue.Queue()

        self.loading = False
        self.closed = False

        self.extracted_text = ""
        self.document_info = None

        # Create window
        self.window = ctk.CTkToplevel(master)

        self.window.title(
            "Nova TTS - Document Reader"
        )

        self.window.geometry("850x650")
        self.window.minsize(650, 500)

        self.window.transient(master)

        self.window.protocol(
            "WM_DELETE_WINDOW",
            self.close
        )

        self.build_ui()

        self.window.after(
            100,
            self.process_messages
        )

    # ======================================
    # BUILD UI
    # ======================================

    def build_ui(self):

        self.window.grid_columnconfigure(
            0,
            weight=1
        )

        self.window.grid_rowconfigure(
            2,
            weight=1
        )

        # Header
        header = ctk.CTkFrame(
            self.window,
            fg_color="transparent"
        )

        header.grid(
            row=0,
            column=0,
            padx=20,
            pady=15,
            sticky="ew"
        )

        header.grid_columnconfigure(
            0,
            weight=1
        )

        ctk.CTkLabel(
            header,
            text="Document Reader",
            font=ctk.CTkFont(
                size=25,
                weight="bold"
            )
        ).grid(
            row=0,
            column=0,
            sticky="w"
        )

        ctk.CTkLabel(
            header,
            text="Import PDF and TXT documents",
            text_color="gray"
        ).grid(
            row=1,
            column=0,
            sticky="w"
        )

        # Open button
        self.open_button = ctk.CTkButton(
            header,
            text="Open Document",
            width=150,
            command=self.open_document
        )

        self.open_button.grid(
            row=0,
            column=1,
            rowspan=2,
            padx=10
        )

        # Document information
        info_frame = ctk.CTkFrame(
            self.window,
            corner_radius=10
        )

        info_frame.grid(
            row=1,
            column=0,
            padx=20,
            pady=5,
            sticky="ew"
        )

        self.file_label = ctk.CTkLabel(
            info_frame,
            text="No document loaded",
            text_color="gray"
        )

        self.file_label.pack(
            padx=12,
            pady=(8, 2),
            anchor="w"
        )

        self.info_label = ctk.CTkLabel(
            info_frame,
            text="Open a PDF or TXT file to get started.",
            text_color="gray"
        )

        self.info_label.pack(
            padx=12,
            pady=(2, 8),
            anchor="w"
        )

        # Preview
        self.preview = ctk.CTkTextbox(
            self.window,
            font=ctk.CTkFont(size=14),
            corner_radius=10,
            wrap="word"
        )

        self.preview.grid(
            row=2,
            column=0,
            padx=20,
            pady=10,
            sticky="nsew"
        )

        self.preview.insert(
            "1.0",
            "Your extracted document text will appear here."
        )

        self.preview.configure(
            state="disabled"
        )

        # Progress bar
        self.progress = ctk.CTkProgressBar(
            self.window,
            mode="indeterminate"
        )

        self.progress.grid(
            row=3,
            column=0,
            padx=20,
            pady=5,
            sticky="ew"
        )

        self.progress.stop()

        # Status
        self.status_label = ctk.CTkLabel(
            self.window,
            text="Ready",
            text_color="gray"
        )

        self.status_label.grid(
            row=4,
            column=0,
            padx=20,
            pady=5
        )

        # Bottom buttons
        bottom = ctk.CTkFrame(
            self.window,
            fg_color="transparent"
        )

        bottom.grid(
            row=5,
            column=0,
            padx=20,
            pady=(5, 20),
            sticky="ew"
        )

        bottom.grid_columnconfigure(
            0,
            weight=1
        )

        self.replace_button = ctk.CTkButton(
            bottom,
            text="Replace Editor Text",
            command=lambda: self.import_text(False),
            state="disabled"
        )

        self.replace_button.grid(
            row=0,
            column=0,
            padx=5,
            sticky="ew"
        )

        self.append_button = ctk.CTkButton(
            bottom,
            text="Append to Editor",
            command=lambda: self.import_text(True),
            state="disabled",
            fg_color="#287A55"
        )

        self.append_button.grid(
            row=0,
            column=1,
            padx=5
        )

        self.close_button = ctk.CTkButton(
            bottom,
            text="Close",
            command=self.close,
            fg_color="gray"
        )

        self.close_button.grid(
            row=0,
            column=2,
            padx=5
        )

    # ======================================
    # OPEN DOCUMENT
    # ======================================

    def open_document(self):

        if self.loading:
            return

        file_path = filedialog.askopenfilename(
            parent=self.window,
            title="Select Document",
            filetypes=[
                ("Supported Documents", "*.pdf *.txt"),
                ("PDF Files", "*.pdf"),
                ("Text Files", "*.txt")
            ]
        )

        if not file_path:
            return

        self.loading = True

        self.open_button.configure(
            state="disabled"
        )

        self.replace_button.configure(
            state="disabled"
        )

        self.append_button.configure(
            state="disabled"
        )

        self.status_label.configure(
            text="Extracting document text..."
        )

        self.progress.start()

        self.file_label.configure(
            text=Path(file_path).name
        )

        worker = threading.Thread(
            target=self.extraction_worker,
            args=(file_path,),
            daemon=True
        )

        worker.start()

    # ======================================
    # BACKGROUND EXTRACTION
    # ======================================

    def extraction_worker(self, file_path):

        try:

            result = extract_document(file_path)

            self.messages.put(
                ("success", result)
            )

        except Exception as error:

            self.messages.put(
                ("error", str(error))
            )

    # ======================================
    # PROCESS MESSAGES
    # ======================================

    def process_messages(self):

        if self.closed:
            return

        while True:

            try:

                result_type, data = (
                    self.messages.get_nowait()
                )

            except queue.Empty:

                break

            self.loading = False

            self.progress.stop()

            self.open_button.configure(
                state="normal"
            )

            if result_type == "success":

                self.handle_success(data)

            elif result_type == "error":

                self.handle_error(data)

        if not self.closed:

            self.window.after(
                100,
                self.process_messages
            )

    # ======================================
    # SUCCESS
    # ======================================

    def handle_success(self, data):

        self.document_info = data

        self.extracted_text = data["text"]

        # Update preview
        self.preview.configure(
            state="normal"
        )

        self.preview.delete(
            "1.0",
            "end"
        )

        self.preview.insert(
            "1.0",
            self.extracted_text
        )

        self.preview.configure(
            state="disabled"
        )

        # Document details
        self.file_label.configure(
            text=data["filename"]
        )

        characters = len(
            self.extracted_text
        )

        if data["pages"] is not None:

            details = (
                f'{data["pages"]} pages | '
                f'{characters:,} characters | PDF'
            )

        else:

            details = (
                f'{characters:,} characters | TXT'
            )

        self.info_label.configure(
            text=details
        )

        self.status_label.configure(
            text="Text extracted successfully."
        )

        self.replace_button.configure(
            state="normal"
        )

        self.append_button.configure(
            state="normal"
        )

    # ======================================
    # ERROR
    # ======================================

    def handle_error(self, error):

        self.extracted_text = ""

        self.replace_button.configure(
            state="disabled"
        )

        self.append_button.configure(
            state="disabled"
        )

        self.status_label.configure(
            text="Document extraction failed."
        )

        messagebox.showerror(
            "Document Reader Error",
            error,
            parent=self.window
        )

    # ======================================
    # IMPORT TEXT
    # ======================================

    def import_text(self, append=False):

        if not self.extracted_text:
            return

        try:

            self.on_import(
                self.extracted_text,
                append
            )

            self.close()

        except Exception as error:

            messagebox.showerror(
                "Import Error",
                str(error),
                parent=self.window
            )

    # ======================================
    # CLOSE
    # ======================================

    def close(self):

        self.closed = True

        self.window.destroy()
