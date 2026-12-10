import sys
from pathlib import Path

if __name__ == "__main__":
    if "--self-test" in sys.argv:
        try:
            from doc_kit.selftest import run
            message = run(require_ocr="--require-ocr" in sys.argv)
            status = 0
        except Exception as error:
            message = f"FAIL: {type(error).__name__}: {error}"
            status = 1
        if "--report" in sys.argv:
            Path(sys.argv[sys.argv.index("--report") + 1]).write_text(message, encoding="utf-8")
        elif sys.stdout is not None:
            print(message)
        sys.exit(status)
    elif "--check" in sys.argv:
        from doc_kit import __version__, engine
        print(f"PDF MASTER {__version__}")
        print("PDF e imágenes: OK")
        print("Tesseract:", engine.find_tesseract() or "no instalado")
        print("Idiomas OCR:", ", ".join(engine.tesseract_languages()) or "ninguno")
    else:
        from doc_kit.app import launch
        launch()
