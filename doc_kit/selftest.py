"""Smoke test for the packaged Windows application, without a visible UI."""
from __future__ import annotations

import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader, PdfWriter

from . import engine


def run(require_ocr: bool = False) -> str:
    with tempfile.TemporaryDirectory(prefix="pdf-master-test-") as temp:
        root = Path(temp)
        output = root / "outputs"
        doc1, doc2 = root / "one.pdf", root / "two.pdf"
        for path, count in [(doc1, 2), (doc2, 3)]:
            writer = PdfWriter()
            for _ in range(count):
                writer.add_blank_page(width=200, height=300)
            writer.write(path)
            writer.close()
        original = doc1.read_bytes()
        merge = engine.merge_pdfs([doc1, doc2], output)[0]
        if len(PdfReader(merge).pages) != 5:
            raise RuntimeError("Unión incorrecta")
        if len(engine.split_pdf(doc1, output)) != 2:
            raise RuntimeError("División incorrecta")
        compressed = engine.compress_pdfs([doc1], output, mode="lossless")[0]
        if compressed.stat().st_size > doc1.stat().st_size:
            raise RuntimeError("La optimización aumentó el peso")
        raster = engine.compress_pdfs([doc1], output, mode="raster")[0]
        if len(PdfReader(raster).pages) != 2:
            raise RuntimeError("Compresión por imagen incorrecta")
        png = root / "image.png"
        with Image.new("RGB", (1200, 400), "white") as image:
            draw = ImageDraw.Draw(image)
            try:
                font = ImageFont.truetype("arial.ttf", 90)
            except OSError:
                font = ImageFont.load_default(size=90)
            draw.text((60, 115), "PDF MASTER 123", font=font, fill="black")
            image.save(png)
        jpg = engine.convert_images([png], output, "JPEG", max_edge=600)[0]
        with Image.open(jpg) as converted:
            if converted.size != (600, 200):
                raise RuntimeError("Conversión incorrecta")
        text = engine.extract_text([doc1], output, mode="native")[0].read_text(encoding="utf-8")
        if "Página / cuadro 2" not in text:
            raise RuntimeError("Extracción incorrecta")
        if doc1.read_bytes() != original:
            raise RuntimeError("El archivo original se modificó")
        langs = engine.tesseract_languages()
        if require_ocr and not {"eng", "spa"}.issubset(langs):
            raise RuntimeError(f"Faltan idiomas OCR: {langs}")
        if "eng" in langs:
            result = engine.extract_text([png], output, mode="ocr", language="eng", psm=6)[0]
            recognized = result.read_text(encoding="utf-8").upper()
            if "PDF MASTER 123" not in recognized:
                raise RuntimeError(f"OCR incorrecto: {recognized}")
        # Tkinter imports in the packaged executable must resolve as well.
        from .app import App  # noqa: F401
        return "PASS: PDF, compresión raster, imágenes, texto, originales y OCR (" + ", ".join(langs) + ")"
