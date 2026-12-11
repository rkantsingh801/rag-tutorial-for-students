"""Unit and integration tests for the Document Extraction Module and Flask UI."""

from __future__ import annotations

import io
import logging
import tempfile
import unittest
from pathlib import Path

import pymupdf as fitz

from src.document_extraction.app import create_app
from src.document_extraction.config import ExtractionConfig
from src.document_extraction.exceptions import (
    CorruptedPDFError,
    DataDirectoryError,
    EncryptedPDFError,
    PDFNotFoundError,
)
from src.document_extraction.pdf_extractor import PDFExtractor, format_ocr_detections


def _create_sample_pdf(path: Path, pages_text: list[str]) -> Path:
    """Create a valid PDF at path with one page per entry in pages_text."""
    doc = fitz.open()
    for text in pages_text:
        page = doc.new_page()
        page.insert_text((72, 72), text)
    doc.save(path)
    doc.close()
    return path


def _create_encrypted_pdf(path: Path, text: str, password: str = "secret123") -> Path:
    """Create a user-password-protected PDF at path."""
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    doc.save(
        path,
        encryption=fitz.PDF_ENCRYPT_AES_256,
        user_pw=password,
        owner_pw="owner123",
    )
    doc.close()
    return path


class PDFExtractorTests(unittest.TestCase):
    """Tests for PDFExtractor core behavior and edge cases."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.data_dir = root / "data"
        self.logs_dir = root / "logs"
        self.data_dir.mkdir()
        self.config = ExtractionConfig(
            project_root=Path(__file__).resolve().parents[1],
            data_dir=self.data_dir,
            logs_dir=self.logs_dir,
            templates_dir=Path(__file__).resolve().parents[1] / "templates",
            static_dir=Path(__file__).resolve().parents[1] / "static",
        )
        self.logger = logging.getLogger(f"test_extractor_{id(self)}")
        self.logger.handlers.clear()
        self.logger.addHandler(logging.NullHandler())
        self.extractor = PDFExtractor(config=self.config, logger=self.logger)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_scan_and_extract_valid_pdf(self) -> None:
        pdf_path = _create_sample_pdf(
            self.data_dir / "sample.pdf",
            ["Hello Page One", "Hello Page Two"],
        )
        (self.data_dir / "ignore.txt").write_text("not a pdf", encoding="utf-8")

        detected = self.extractor.scan_pdf_files()
        self.assertEqual(detected, [pdf_path.resolve()])

        result = self.extractor.extract_file(pdf_path)
        self.assertTrue(result.is_success)
        self.assertEqual(result.page_count, 2)
        self.assertIn("Hello Page One", result.raw_text)
        self.assertIn("Hello Page Two", result.raw_text)
        self.assertEqual(len(result.pages), 2)

    def test_encrypted_pdf_raises_and_safe_handles_gracefully(self) -> None:
        encrypted_path = _create_encrypted_pdf(
            self.data_dir / "locked.pdf",
            "Confidential text",
        )
        with self.assertRaises(EncryptedPDFError):
            self.extractor.extract_file(encrypted_path)

        safe_result = self.extractor.extract_file_safe(encrypted_path)
        self.assertEqual(safe_result.status, "encrypted")
        self.assertEqual(safe_result.raw_text, "")
        self.assertIsNotNone(safe_result.error_message)

    def test_corrupted_and_empty_pdfs_handled_gracefully(self) -> None:
        corrupt_path = self.data_dir / "corrupt.pdf"
        corrupt_path.write_bytes(b"not actually pdf bytes %%%%")

        empty_path = self.data_dir / "empty.pdf"
        empty_path.write_bytes(b"")

        with self.assertRaises(CorruptedPDFError):
            self.extractor.extract_file(corrupt_path)
        with self.assertRaises(CorruptedPDFError):
            self.extractor.extract_file(empty_path)

        report = self.extractor.extract_all()
        self.assertEqual(report.total_files, 2)
        self.assertEqual(report.succeeded, 0)
        self.assertEqual(report.failed, 2)

    def test_missing_data_dir_and_missing_file_raise(self) -> None:
        missing_cfg = ExtractionConfig(
            project_root=self.config.project_root,
            data_dir=self.data_dir / "does_not_exist",
            logs_dir=self.logs_dir,
        )
        missing_extractor = PDFExtractor(config=missing_cfg, logger=self.logger)
        with self.assertRaises(DataDirectoryError):
            missing_extractor.scan_pdf_files()

        with self.assertRaises(PDFNotFoundError):
            self.extractor.extract_file(self.data_dir / "missing.pdf")

    def test_format_ocr_detections_orders_rtl_and_ltr_lines(self) -> None:
        detections = [
            ([[10, 10], [80, 10], [80, 30], [10, 30]], "دوسرا", 0.9),
            ([[120, 12], [200, 12], [200, 32], [120, 32]], "پہلا", 0.9),
            ([[120, 60], [200, 60], [200, 80], [120, 80]], "World", 0.9),
            ([[10, 62], [80, 62], [80, 82], [10, 82]], "Hello", 0.9),
        ]
        formatted = format_ocr_detections(detections)
        self.assertEqual(formatted, "پہلا دوسرا\nHello World")

    def test_ocr_fallback_runs_for_image_pdf_and_skips_blank_or_text_pdfs(self) -> None:
        class _StubReader:
            def __init__(self) -> None:
                self.calls = 0

            def readtext(self, *_args: object, **_kwargs: object) -> list[object]:
                self.calls += 1
                return [
                    ([[50, 20], [200, 20], [200, 50], [50, 50]], "اردو ٹیسٹ", 0.95),
                ]

        stub_reader = _StubReader()
        extractor = PDFExtractor(
            config=self.config,
            logger=self.logger,
            ocr_reader=stub_reader,
        )

        # 1. Searchable text PDF should not trigger OCR
        text_pdf = _create_sample_pdf(
            self.data_dir / "searchable.pdf",
            ["Regular searchable English text on the page."],
        )
        text_result = extractor.extract_file(text_pdf)
        self.assertIn("Regular searchable English text", text_result.raw_text)
        self.assertEqual(stub_reader.calls, 0)

        # 2. Blank page (no text, no images, no drawings) should not trigger OCR
        blank_pdf = self.data_dir / "blank.pdf"
        blank_doc = fitz.open()
        blank_doc.new_page()
        blank_doc.save(blank_pdf)
        blank_doc.close()
        blank_result = extractor.extract_file(blank_pdf)
        self.assertEqual(blank_result.raw_text, "")
        self.assertEqual(stub_reader.calls, 0)

        # 3. Image-only PDF (non-searchable) should trigger OCR fallback
        img_pdf = self.data_dir / "urdu_image.pdf"
        pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 400, 400), False)
        pix.clear_with(255)
        img_doc = fitz.open()
        page = img_doc.new_page(width=400, height=400)
        page.insert_image(page.rect, pixmap=pix)
        img_doc.save(img_pdf)
        img_doc.close()

        ocr_result = extractor.extract_file(img_pdf)
        self.assertEqual(stub_reader.calls, 1)
        self.assertIn("اردو ٹیسٹ", ocr_result.raw_text)

    def test_deduplication_removes_repeated_headers_and_lines_across_pages(self) -> None:
        pdf_path = _create_sample_pdf(
            self.data_dir / "dedup.pdf",
            [
                "2019-20\n2019-20\nRepeated Header Across Pages\nFirst unique page line\n1\nOR",
                "2019-20\nRepeated Header Across Pages\nSecond unique page line\n1\nOR",
                "2019-20\nRepeated Header Across Pages\nThird unique page line",
            ],
        )
        result = self.extractor.extract_file(pdf_path)
        self.assertEqual(result.raw_text.count("2019-20"), 1)
        self.assertEqual(result.raw_text.count("Repeated Header Across Pages"), 1)
        self.assertIn("First unique page line", result.raw_text)
        self.assertIn("Second unique page line", result.raw_text)
        self.assertIn("Third unique page line", result.raw_text)
        self.assertEqual(result.raw_text.count("\nOR"), 2)

    def test_extracts_word_ppt_excel_csv_xml_html_and_zip_with_dedup(self) -> None:
        import zipfile
        import docx
        import openpyxl
        import pptx

        # Word (.docx)
        doc_path = self.data_dir / "sample.docx"
        word_doc = docx.Document()
        word_doc.add_paragraph("Unique Doc Heading Here")
        word_doc.add_paragraph("Unique Doc Heading Here")
        table = word_doc.add_table(rows=2, cols=2)
        for r in range(2):
            table.cell(r, 0).text = "Col A"
            table.cell(r, 1).text = "Col B"
        word_doc.save(doc_path)

        word_res = self.extractor.extract_file(doc_path)
        self.assertEqual(word_res.raw_text.count("Unique Doc Heading Here"), 1)
        self.assertEqual(word_res.raw_text.count("Col A | Col B"), 1)

        # PowerPoint (.pptx)
        ppt_path = self.data_dir / "slides.pptx"
        prs = pptx.Presentation()
        slide1 = prs.slides.add_slide(prs.slide_layouts[1])
        slide1.shapes.title.text = "Slide One Title"
        slide1.placeholders[1].text = "Company Footer All Slides"
        slide1.notes_slide.notes_text_frame.text = "Speaker note one"
        slide2 = prs.slides.add_slide(prs.slide_layouts[1])
        slide2.shapes.title.text = "Slide Two Title"
        slide2.placeholders[1].text = "Company Footer All Slides"
        prs.save(ppt_path)

        ppt_res = self.extractor.extract_file(ppt_path)
        self.assertIn("Slide One Title", ppt_res.raw_text)
        self.assertIn("Slide Two Title", ppt_res.raw_text)
        self.assertIn("Speaker note one", ppt_res.raw_text)
        self.assertEqual(ppt_res.raw_text.count("Company Footer All Slides"), 1)

        # Excel (.xlsx) & CSV
        xlsx_path = self.data_dir / "sheet.xlsx"
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Items"
        ws.append(["Name", "Lang"])
        ws.append(["Chapter 1", "Urdu"])
        ws.append(["Chapter 1", "Urdu"])
        wb.save(xlsx_path)

        xlsx_res = self.extractor.extract_file(xlsx_path)
        self.assertIn("[Sheet: Items]", xlsx_res.raw_text)
        self.assertEqual(xlsx_res.raw_text.count("Chapter 1 | Urdu"), 1)

        csv_path = self.data_dir / "table.csv"
        csv_path.write_text("k,v\nalpha,1\nalpha,1\nbeta,2\n", encoding="utf-8")
        csv_res = self.extractor.extract_file(csv_path)
        self.assertEqual(csv_res.raw_text.count("alpha | 1"), 1)
        self.assertIn("beta | 2", csv_res.raw_text)

        # XML & HTML
        xml_path = self.data_dir / "data.xml"
        xml_path.write_text(
            "<root><title>Urdu XML Record</title><title>Urdu XML Record</title><item id='42'/></root>",
            encoding="utf-8",
        )
        xml_res = self.extractor.extract_file(xml_path)
        self.assertEqual(xml_res.raw_text.count("title: Urdu XML Record"), 1)
        self.assertIn("item: id=42", xml_res.raw_text)

        html_path = self.data_dir / "page.html"
        html_path.write_text(
            "<html><head><style>body{}</style></head><body><h1>Hello HTML Page</h1></body></html>",
            encoding="utf-8",
        )
        html_res = self.extractor.extract_file(html_path)
        self.assertIn("Hello HTML Page", html_res.raw_text)
        self.assertNotIn("body{}", html_res.raw_text)

        # ZIP with duplicate file + unsafe traversal path
        zip_path = self.data_dir / "bundle.zip"
        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.writestr("docs/a.txt", "Unique archive line inside zip")
            zf.writestr("docs/a_copy.txt", "Unique archive line inside zip")
            zf.writestr("../escape.txt", "Should be ignored")
            zf.write(xml_path, arcname="nested/data.xml")

        zip_res = self.extractor.extract_file(zip_path)
        self.assertEqual(zip_res.raw_text.count("Unique archive line inside zip"), 1)
        self.assertIn("title: Urdu XML Record", zip_res.raw_text)
        self.assertNotIn("Should be ignored", zip_res.raw_text)

    def test_extracts_image_and_video_with_frame_dedup(self) -> None:
        import cv2
        import numpy as np
        from PIL import Image

        class _StubMediaOCR:
            def __init__(self) -> None:
                self.calls = 0

            def readtext(self, *_args: object, **_kwargs: object) -> list[object]:
                self.calls += 1
                return [
                    ([[10, 10], [100, 10], [100, 30], [10, 30]], f"Frame Text {self.calls}", 0.9),
                ]

        stub_ocr = _StubMediaOCR()
        extractor = PDFExtractor(
            config=self.config,
            logger=self.logger,
            ocr_reader=stub_ocr,
        )

        # Image (.png)
        img_path = self.data_dir / "sample.png"
        Image.new("RGB", (120, 60), color=(255, 255, 255)).save(img_path)
        img_res = extractor.extract_file(img_path)
        self.assertEqual(img_res.raw_text, "Frame Text 1")

        # Video (.mp4): 4 identical black frames + 2 bright white frames at 1 fps
        vid_path = self.data_dir / "clip.mp4"
        writer = cv2.VideoWriter(
            str(vid_path),
            cv2.VideoWriter_fourcc(*"mp4v"),
            1.0,
            (160, 120),
        )
        black = np.zeros((120, 160, 3), dtype=np.uint8)
        white = np.full((120, 160, 3), 255, dtype=np.uint8)
        for frame in (black, black, black, black, white, white):
            writer.write(frame)
        writer.release()

        vid_res = extractor.extract_file(vid_path)
        # Only 2 unique visual frames (black then white) should trigger OCR
        self.assertEqual(stub_ocr.calls, 3)
        self.assertIn("Frame Text 2", vid_res.raw_text)
        self.assertIn("Frame Text 3", vid_res.raw_text)

    def test_video_english_only_filtering_and_audio_translate(self) -> None:
        filtered = format_ocr_detections(
            [
                ([[10, 10], [80, 10], [80, 30], [10, 30]], "ChatBot جا", 0.90),
                ([[10, 50], [80, 50], [80, 70], [10, 70]], "Noise", 0.20),
                ([[10, 90], [80, 90], [80, 110], [10, 110]], "ے", 0.95),
            ],
            min_confidence=0.45,
            english_only=True,
        )
        self.assertEqual(filtered, "ChatBot")

        class _StubWhisperSegment:
            def __init__(self, text: str) -> None:
                self.text = text

        class _StubWhisperModel:
            def __init__(self) -> None:
                self.tasks: list[str] = []

            def transcribe(self, _audio: object, **kwargs: object) -> tuple[list[object], None]:
                self.tasks.append(str(kwargs.get("task")))
                return [_StubWhisperSegment("Translated English audio line.")], None

        import wave
        import numpy as np

        wav_path = self.data_dir / "speech.wav"
        samples = np.zeros(1600, dtype=np.int16)
        with wave.open(str(wav_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes(samples.tobytes())

        stub_whisper = _StubWhisperModel()
        extractor = PDFExtractor(
            config=self.config,
            logger=self.logger,
            whisper_model=stub_whisper,
        )
        res = extractor.extract_file(wav_path)
        self.assertEqual(stub_whisper.tasks, ["translate"])
        self.assertIn("[Audio Transcript (English)]", res.raw_text)
        self.assertIn("Translated English audio line.", res.raw_text)


class ExtractionWebAppTests(unittest.TestCase):
    """Tests for the minimal Flask upload and raw text viewer backend."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        repo_root = Path(__file__).resolve().parents[1]
        self.data_dir = root / "data"
        self.logs_dir = root / "logs"
        self.config = ExtractionConfig(
            project_root=repo_root,
            data_dir=self.data_dir,
            logs_dir=self.logs_dir,
            templates_dir=repo_root / "templates",
            static_dir=repo_root / "static",
        )
        self.app = create_app(config=self.config)
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_index_upload_and_sequential_refresh(self) -> None:
        home_resp = self.client.get("/")
        self.assertEqual(home_resp.status_code, 200)

        pdf_one_bytes = io.BytesIO()
        doc1 = fitz.open()
        doc1.new_page().insert_text((72, 72), "First Document Text")
        doc1.save(pdf_one_bytes)
        doc1.close()
        pdf_one_bytes.seek(0)

        upload_one = self.client.post(
            "/upload",
            data={"file": (pdf_one_bytes, "first.pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(upload_one.status_code, 200)
        payload_one = upload_one.get_json()
        self.assertEqual(payload_one["result"]["status"], "success")
        self.assertIn("First Document Text", payload_one["result"]["raw_text"])
        self.assertTrue((self.data_dir / "first.pdf").exists())

        pdf_two_bytes = io.BytesIO()
        doc2 = fitz.open()
        doc2.new_page().insert_text((72, 72), "Second Document Text")
        doc2.save(pdf_two_bytes)
        doc2.close()
        pdf_two_bytes.seek(0)

        upload_two = self.client.post(
            "/upload",
            data={"file": (pdf_two_bytes, "second.pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(upload_two.status_code, 200)
        payload_two = upload_two.get_json()
        self.assertEqual(payload_two["result"]["filename"], "second.pdf")
        self.assertIn("Second Document Text", payload_two["result"]["raw_text"])
        self.assertNotIn("First Document Text", payload_two["result"]["raw_text"])
        self.assertEqual(len(payload_two["files"]), 2)

    def test_rejects_unsupported_file_and_path_traversal(self) -> None:
        bad_upload = self.client.post(
            "/upload",
            data={"file": (io.BytesIO(b"MZbinary"), "payload.exe")},
            content_type="multipart/form-data",
        )
        self.assertEqual(bad_upload.status_code, 400)

        traversal = self.client.get("/extract?file=../../etc/passwd")
        self.assertEqual(traversal.status_code, 404)

    def test_uploads_and_extracts_xml_file(self) -> None:
        xml_bytes = io.BytesIO(b"<note><heading>Reminder</heading><body>Check XML</body></note>")
        upload_resp = self.client.post(
            "/upload",
            data={"file": (xml_bytes, "note.xml")},
            content_type="multipart/form-data",
        )
        self.assertEqual(upload_resp.status_code, 200)
        payload = upload_resp.get_json()
        self.assertEqual(payload["result"]["status"], "success")
        self.assertIn("heading: Reminder", payload["result"]["raw_text"])
        self.assertIn("body: Check XML", payload["result"]["raw_text"])


if __name__ == "__main__":
    unittest.main()
