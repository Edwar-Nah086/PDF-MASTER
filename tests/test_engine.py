import os
import tempfile
import threading
import unittest
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader, PdfWriter
from doc_kit import engine as e


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.out = self.root / "salida"
        self.a = self.make_pdf("a.pdf", [200, 300, 400])
        self.b = self.make_pdf("b.pdf", [500, 600])

    def tearDown(self):
        self.temp.cleanup()

    def make_pdf(self, name, sizes):
        path = self.root / name
        writer = PdfWriter()
        for size in sizes:
            writer.add_blank_page(width=size, height=300)
        writer.write(path)
        writer.close()
        return path

    def test_merge_order_no_overwrite(self):
        original = self.a.read_bytes()
        first = e.merge_pdfs([self.b, self.a], self.out)[0]
        second = e.merge_pdfs([self.a, self.b], self.out)[0]
        self.assertEqual([int(x.mediabox.width) for x in PdfReader(first).pages], [500, 600, 200, 300, 400])
        self.assertEqual(len(PdfReader(second).pages), 5)
        self.assertNotEqual(first, second)
        self.assertEqual(self.a.read_bytes(), original)

    def test_split_each_page_and_groups(self):
        each = e.split_pdf(self.a, self.out)
        self.assertEqual(len(each), 3)
        self.assertTrue(all(len(PdfReader(x).pages) == 1 for x in each))
        groups = e.split_pdf(self.a, self.out, "ranges", "2-3, 1")
        self.assertEqual([len(PdfReader(x).pages) for x in groups], [2, 1])
        self.assertEqual([int(p.mediabox.width) for p in PdfReader(groups[0]).pages], [300, 400])

    def test_invalid_ranges(self):
        for value in ("", "0", "1-6", "4-2", "1,,3", "abc"):
            with self.assertRaises(e.KitError):
                e.parse_ranges(value, 4)
        self.assertEqual(e.parse_ranges("1-2, 4", 4), [(0, 1), (3,)])

    def test_lossless_pdf(self):
        original = self.a.read_bytes()
        result = e.compress_pdfs([self.a], self.out)[0]
        self.assertEqual(len(PdfReader(result).pages), 3)
        self.assertLessEqual(result.stat().st_size, self.a.stat().st_size)
        self.assertEqual(self.a.read_bytes(), original)

    def test_raster_pdf(self):
        original = self.a.read_bytes()
        output = e.compress_pdfs([self.a], self.out, mode="raster", dpi=100, quality=60)[0]
        pages = PdfReader(output).pages
        self.assertEqual(len(pages), 3)
        self.assertAlmostEqual(float(pages[0].mediabox.width), 200, delta=2)
        self.assertAlmostEqual(float(pages[0].mediabox.height), 300, delta=2)
        self.assertEqual(self.a.read_bytes(), original)

    def test_image_resize_alpha_and_metadata(self):
        path = self.root / "transparente.png"
        with Image.new("RGBA", (300, 100), (255, 0, 0, 0)) as image:
            image.save(path)
        jpg = e.convert_images([path], self.out, "JPEG", max_edge=150)[0]
        with Image.open(jpg) as img:
            self.assertEqual(img.size, (150, 50))
            self.assertEqual(img.mode, "RGB")
            self.assertTrue(all(v >= 250 for v in img.getpixel((0, 0))))
        png = e.convert_images([path], self.out, "PNG")[0]
        with Image.open(png) as img:
            self.assertEqual(img.size, (300, 100))
            self.assertEqual(img.getpixel((0, 0))[3], 0)

    def test_multiframe_image(self):
        path = self.root / "multipage.tiff"
        first = Image.new("RGB", (60, 30), "red")
        second = Image.new("RGB", (60, 30), "blue")
        first.save(path, save_all=True, append_images=[second])
        first.close()
        second.close()
        outputs = e.convert_images([path], self.out, "WEBP")
        self.assertEqual(len(outputs), 2)
        self.assertTrue(all(x.suffix == ".webp" for x in outputs))

    def test_extract_native(self):
        output = e.extract_text([self.a], self.out, mode="native")[0]
        text = output.read_text(encoding="utf-8")
        self.assertIn("P\u00e1gina / cuadro 3", text)
        self.assertIn("Sin texto reconocido", text)

    def test_cancelled_does_not_create_output(self):
        event = threading.Event()
        event.set()
        with self.assertRaises(e.Cancelled):
            e.merge_pdfs([self.a, self.b], self.out, cancel=event)
        self.assertEqual(list(self.out.glob("*")), [])

    def test_output_names(self):
        self.assertEqual(e.safe_stem("CON"), "_CON")
        self.assertNotIn("/", e.safe_stem("../file"))
        self.assertNotIn("\\", e.safe_stem("dir\\file"))

    @unittest.skipUnless("eng" in e.tesseract_languages(), "Tesseract English not installed")
    def test_ocr_image_and_scanned_pdf(self):
        path = self.root / "test.png"
        pdf = self.root / "scan.pdf"
        with Image.new("RGB", (1200, 350), "white") as image:
            draw = ImageDraw.Draw(image)
            try:
                font = ImageFont.truetype("DejaVuSans.ttf", 82)
            except OSError:
                font = ImageFont.load_default(size=82)
            draw.text((40, 90), "PDF MASTER 123", font=font, fill="black")
            image.save(path)
            image.save(pdf, "PDF", resolution=150)
        results = e.extract_text([path, pdf], self.out, mode="ocr", language="eng", dpi=200, psm=6)
        self.assertEqual(len(results), 2)
        for result in results:
            self.assertIn("PDF MASTER 123", result.read_text(encoding="utf-8").upper())


if __name__ == "__main__":
    unittest.main()
