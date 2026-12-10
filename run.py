import sys

if __name__ == "__main__":
    if "--check" in sys.argv:
        from doc_kit import __version__, engine
        print(f"PDF MASTER {__version__}")
        print("PDF e imágenes: OK")
        executable = engine.find_tesseract()
        print("Tesseract:", executable or "no instalado")
        print("Idiomas OCR:", ", ".join(engine.tesseract_languages()) or "ninguno")
    else:
        from doc_kit.app import launch
        launch()
