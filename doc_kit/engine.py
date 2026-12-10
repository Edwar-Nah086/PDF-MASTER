"""Motor de documentos. No contiene clientes de red ni telemetría."""
from __future__ import annotations

import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from typing import Callable, Iterable

import pypdfium2 as pdfium
from PIL import Image, ImageOps
from pypdf import PdfReader, PdfWriter

PDF = {".pdf"}
IMAGES = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp", ".gif"}
FORMATS = {"PNG": ".png", "JPEG": ".jpg", "WEBP": ".webp", "TIFF": ".tiff", "BMP": ".bmp"}
Progress = Callable[[int, int, str], None]


class KitError(Exception):
    pass


class Cancelled(KitError):
    pass


def noop(_current: int, _total: int, _message: str) -> None:
    pass


def check_cancel(cancel: threading.Event | None) -> None:
    if cancel is not None and cancel.is_set():
        raise Cancelled("Operación cancelada. Los archivos originales no se modificaron.")


def size_text(length: int) -> str:
    number = float(length)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if number < 1024 or unit == "TB":
            return f"{int(number)} {unit}" if unit == "B" else f"{number:.1f} {unit}"
        number /= 1024
    return f"{length} B"


def safe_stem(name: str, default: str = "documento") -> str:
    # Never let a supplied output name become a directory path.
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(name)).strip(" .")
    name = name[:110].rstrip(" .") or default
    if name.upper().split(".")[0] in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}:
        name = "_" + name
    return name


def choose_directory(directory: Path | str) -> Path:
    result = Path(directory).expanduser().resolve()
    result.mkdir(parents=True, exist_ok=True)
    if not result.is_dir():
        raise KitError("Selecciona una carpeta de salida válida.")
    return result


def checked_inputs(paths: Iterable[Path | str], extensions: set[str], minimum: int = 1) -> list[Path]:
    files = [Path(p).expanduser().resolve() for p in paths]
    if len(files) < minimum:
        raise KitError(f"Selecciona al menos {minimum} archivo" + ("s." if minimum != 1 else "."))
    for file in files:
        if not file.is_file():
            raise KitError(f"No se encontró: {file.name}")
        if file.suffix.lower() not in extensions:
            raise KitError(f"Formato no compatible: {file.name}")
    return files


def candidate_path(directory: Path, stem: str, suffix: str, index: int) -> Path:
    return directory / (safe_stem(stem) + (f" ({index})" if index > 1 else "") + suffix)


def _publish(temp: Path, directory: Path, stem: str, suffix: str) -> Path:
    """Publish a completed file without replacing any existing file."""
    index = 1
    while True:
        target = candidate_path(directory, stem, suffix, index)
        try:
            os.link(temp, target)
        except FileExistsError:
            index += 1
            continue
        except OSError:
            # FAT/exFAT or other filesystems may not allow hard links.
            try:
                destination = target.open("xb")
            except FileExistsError:
                index += 1
                continue
            try:
                with destination, temp.open("rb") as source:
                    shutil.copyfileobj(source, destination, length=1024 * 1024)
            except BaseException:
                target.unlink(missing_ok=True)
                raise
        return target


def write_output(directory: Path, stem: str, suffix: str, producer: Callable[[Path], None],
                 cancel: threading.Event | None = None) -> Path:
    directory = choose_directory(directory)
    fd, raw = tempfile.mkstemp(prefix=".local-doc-kit-", suffix=suffix, dir=directory)
    os.close(fd)
    temp = Path(raw)
    try:
        check_cancel(cancel)
        producer(temp)
        check_cancel(cancel)
        return _publish(temp, directory, stem, suffix)
    finally:
        temp.unlink(missing_ok=True)


def checked_reader(path: Path) -> PdfReader:
    reader = PdfReader(path, strict=False)
    if reader.is_encrypted and not reader.decrypt(""):
        raise KitError(f"{path.name} está protegido con contraseña. Usa una copia autorizada desbloqueada.")
    if len(reader.pages) == 0:
        raise KitError(f"{path.name} no contiene páginas.")
    return reader


def merge_pdfs(paths, directory, name="documentos-unidos", progress: Progress = noop, cancel=None) -> list[Path]:
    files = checked_inputs(paths, PDF, 2)
    directory = choose_directory(directory)
    stem = safe_stem(re.sub(r"\.pdf$", "", name, flags=re.I), "documentos-unidos")

    def produce(temp: Path):
        writer = PdfWriter()
        try:
            for index, file in enumerate(files, start=1):
                check_cancel(cancel)
                progress(index - 1, len(files), f"Añadiendo {file.name}")
                reader = checked_reader(file)
                writer.append(reader, import_outline=True)
                progress(index, len(files), f"Añadido {file.name}")
            check_cancel(cancel)
            writer.write(temp)
        finally:
            writer.close()
    return [write_output(directory, stem, ".pdf", produce, cancel)]


def parse_ranges(specification: str, page_count: int) -> list[tuple[int, ...]]:
    """Parse comma-separated 1-based ranges into zero-based groups."""
    if page_count < 1:
        raise KitError("El PDF no contiene páginas.")
    if not specification.strip():
        raise KitError("Escribe rangos, por ejemplo: 1-3, 5, 7-9.")
    groups = []
    for part in specification.split(","):
        match = re.fullmatch(r"\s*(\d+)\s*(?:-\s*(\d+)\s*)?", part)
        if not match:
            raise KitError(f"Rango inválido: {part.strip() or '(vacío)'}.")
        start = int(match.group(1))
        end = int(match.group(2) or start)
        if start < 1 or end < start or end > page_count:
            raise KitError(f"El rango {part.strip()} debe estar entre 1 y {page_count}; el final no puede ser menor al inicio.")
        groups.append(tuple(range(start - 1, end)))
    return groups


def split_pdf(path, directory, mode="pages", ranges="", progress: Progress = noop, cancel=None) -> list[Path]:
    file = checked_inputs([path], PDF)[0]
    directory = choose_directory(directory)
    reader = checked_reader(file)
    count = len(reader.pages)
    if mode == "pages":
        groups = [(n,) for n in range(count)]
    elif mode == "ranges":
        groups = parse_ranges(ranges, count)
    else:
        raise KitError("Modo de división no válido.")
    outputs = []
    for index, pages in enumerate(groups, start=1):
        check_cancel(cancel)
        first, last = pages[0] + 1, pages[-1] + 1
        tag = f"p{first:03d}" if first == last else f"p{first:03d}-{last:03d}"
        progress(index - 1, len(groups), f"Exportando páginas {first} a {last}")

        def produce(temp: Path):
            writer = PdfWriter()
            try:
                for page in pages:
                    check_cancel(cancel)
                    writer.add_page(reader.pages[page])
                writer.write(temp)
            finally:
                writer.close()

        output = write_output(directory, f"{file.stem}_{tag}", ".pdf", produce, cancel)
        outputs.append(output)
        progress(index, len(groups), f"Guardado {output.name}")
    return outputs


def _render_page(document, index: int, dpi: int) -> Image.Image:
    page = document[index]
    bitmap = None
    try:
        bitmap = page.render(scale=dpi / 72)
        return bitmap.to_pil().copy()
    finally:
        if bitmap is not None:
            bitmap.close()
        page.close()


def flatten_rgb(image: Image.Image) -> Image.Image:
    if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
        rgba = image.convert("RGBA")
        base = Image.new("RGB", rgba.size, "white")
        base.paste(rgba, mask=rgba.getchannel("A"))
        return base
    return image.convert("RGB")


def compress_pdfs(paths, directory, mode="lossless", dpi=130, quality=75, progress: Progress = noop, cancel=None) -> list[Path]:
    files = checked_inputs(paths, PDF)
    directory = choose_directory(directory)
    if mode not in {"lossless", "raster"}:
        raise KitError("Modo de compresión no válido.")
    if not 72 <= int(dpi) <= 300 or not 30 <= int(quality) <= 95:
        raise KitError("Elige 72–300 DPI y calidad entre 30 y 95.")
    outputs = []
    for file_index, file in enumerate(files):
        check_cancel(cancel)
        original_size = file.stat().st_size
        reader = checked_reader(file)
        page_count = len(reader.pages)
        progress(file_index, len(files), f"Procesando {file.name} ({page_count} páginas)")

        def produce(temp: Path):
            writer = PdfWriter()
            try:
                if mode == "lossless":
                    writer.clone_document_from_reader(reader)
                    for number, page in enumerate(writer.pages, 1):
                        check_cancel(cancel)
                        page.compress_content_streams(level=9)
                        progress(file_index, len(files), f"Optimizando {file.name} · página {number}/{page_count}")
                    writer.compress_identical_objects()
                else:
                    document = pdfium.PdfDocument(file)
                    try:
                        for number in range(len(document)):
                            check_cancel(cancel)
                            progress(file_index, len(files), f"Renderizando {file.name} · página {number + 1}/{page_count}")
                            with _render_page(document, number, int(dpi)) as rendered:
                                with flatten_rgb(rendered) as rgb, io.BytesIO() as page_pdf:
                                    rgb.save(page_pdf, format="PDF", resolution=float(dpi), quality=int(quality))
                                    page_pdf.seek(0)
                                    writer.add_page(PdfReader(page_pdf).pages[0])
                    finally:
                        document.close()
                check_cancel(cancel)
                writer.write(temp)
            finally:
                writer.close()
            if mode == "lossless" and temp.stat().st_size >= original_size:
                shutil.copyfile(file, temp)
        tag = "optimizado" if mode == "lossless" else "raster"
        output = write_output(directory, f"{file.stem}_{tag}", ".pdf", produce, cancel)
        outputs.append(output)
        new_size = output.stat().st_size
        change = 100 * (original_size - new_size) / max(original_size, 1)
        note = f"{size_text(original_size)} → {size_text(new_size)} · reducción {change:.1f}%"
        if change <= 0:
            note += " · sin reducción" if change == 0 else " · el resultado es mayor"
        progress(file_index + 1, len(files), f"{output.name}: {note}")
    return outputs


def convert_images(paths, directory, target_format="PNG", quality=85, max_edge=0, progress: Progress = noop, cancel=None) -> list[Path]:
    files = checked_inputs(paths, IMAGES)
    directory = choose_directory(directory)
    target_format = target_format.upper()
    if target_format not in FORMATS or not 30 <= int(quality) <= 100 or int(max_edge) < 0:
        raise KitError("Revisa el formato, la calidad y el tamaño máximo.")
    outputs = []
    for file_index, file in enumerate(files):
        check_cancel(cancel)
        with Image.open(file) as source:
            frames = getattr(source, "n_frames", 1)
            for frame_index in range(frames):
                check_cancel(cancel)
                source.seek(frame_index)
                oriented = ImageOps.exif_transpose(source)
                try:
                    image = oriented.copy()
                finally:
                    if oriented is not source:
                        oriented.close()
                try:
                    if max_edge:
                        image.thumbnail((int(max_edge), int(max_edge)), Image.Resampling.LANCZOS)
                    if target_format in {"JPEG", "BMP"}:
                        rgb = flatten_rgb(image)
                        image.close()
                        image = rgb
                    elif image.mode not in ("RGB", "RGBA", "L"):
                        converted = image.convert("RGBA" if "transparency" in image.info or image.mode in ("LA", "PA") else "RGB")
                        image.close()
                        image = converted
                    # Preserve image transparency, but remove inherited EXIF/ICC/comments.
                    if "transparency" in image.info and image.mode != "RGBA":
                        converted = image.convert("RGBA")
                        image.close()
                        image = converted
                    image.info.clear()
                    options = {}
                    if target_format in {"JPEG", "WEBP"}:
                        options["quality"] = int(quality)
                    if target_format == "JPEG":
                        options.update(optimize=True, progressive=True)
                    if target_format == "PNG":
                        options["optimize"] = True
                    if target_format == "TIFF":
                        options["compression"] = "tiff_deflate"
                    tag = f"_cuadro{frame_index + 1:03d}" if frames > 1 else ""
                    stem = f"{file.stem}{tag}_{target_format.lower()}"
                    output = write_output(directory, stem, FORMATS[target_format],
                                          lambda temp: image.save(temp, format=target_format, **options), cancel)
                    outputs.append(output)
                finally:
                    image.close()
        progress(file_index + 1, len(files), f"Convertido {file.name} ({frames} cuadro(s))")
    return outputs


def find_tesseract() -> str | None:
    base = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
    bundled = base / "tesseract" / ("tesseract.exe" if os.name == "nt" else "tesseract")
    candidates = [os.environ.get("TESSERACT_PATH"), str(bundled), shutil.which("tesseract")]
    if os.name == "nt":
        for variable in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            folder = os.environ.get(variable)
            if folder:
                candidates.append(str(Path(folder) / "Tesseract-OCR" / "tesseract.exe"))
        candidates.append(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return str(Path(candidate).resolve())
    return None


def _subprocess_options():
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}


def _ocr_environment(executable: str) -> dict[str, str]:
    env = dict(os.environ)
    data = Path(executable).resolve().parent / "tessdata"
    if data.is_dir():
        env["TESSDATA_PREFIX"] = str(data)
    return env


def tesseract_languages(executable: str | None = None) -> list[str]:
    executable = executable or find_tesseract()
    if not executable:
        return []
    try:
        result = subprocess.run([executable, "--list-langs"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=12, env=_ocr_environment(executable), **_subprocess_options())
        if result.returncode != 0:
            return []
        return [line.strip() for line in result.stdout.splitlines()[1:] if re.fullmatch(r"[\w\-/]+", line.strip()) and line.strip() != "osd"]
    except (OSError, subprocess.TimeoutExpired):
        return []


def _run_ocr(executable: str, image: Image.Image, language: str, psm: int, temporary: Path, cancel=None) -> str:
    check_cancel(cancel)
    image_file = temporary / "page.png"
    with flatten_rgb(image) as rgb:
        rgb.info.clear()
        rgb.save(image_file, format="PNG")
    args = [executable, str(image_file), "stdout", "-l", language, "--psm", str(psm)]
    proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=_ocr_environment(executable), **_subprocess_options())
    try:
        while True:
            check_cancel(cancel)
            try:
                stdout, stderr = proc.communicate(timeout=.25)
                break
            except subprocess.TimeoutExpired:
                continue
        if proc.returncode:
            raise KitError("Tesseract no pudo reconocer el documento: " + stderr.decode("utf-8", errors="replace").strip()[:400])
        return stdout.decode("utf-8", errors="replace").strip()
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.communicate()
        image_file.unlink(missing_ok=True)


def extract_text(paths, directory, mode="ocr", language="spa+eng", dpi=250, psm=3, progress: Progress = noop, cancel=None) -> list[Path]:
    if mode not in {"ocr", "native"}:
        raise KitError("Modo de extracción no reconocido.")
    files = checked_inputs(paths, PDF if mode == "native" else PDF | IMAGES)
    directory = choose_directory(directory)
    executable = find_tesseract() if mode == "ocr" else None
    if mode == "ocr":
        if not executable:
            raise KitError("Tesseract OCR no está instalado. Consulta la guía de instalación; la extracción de texto PDF sí funciona sin él.")
        installed = tesseract_languages(executable)
        requested = language.split("+")
        if not requested or any(lang not in installed for lang in requested):
            raise KitError("Idiomas OCR no instalados. Disponibles: " + (", ".join(installed) or "ninguno"))
        if not 100 <= int(dpi) <= 400 or int(psm) not in (3, 6, 11):
            raise KitError("DPI OCR: 100–400; modo de segmentación: 3, 6 u 11.")
    outputs = []
    for file_index, file in enumerate(files):
        check_cancel(cancel)

        def produce(temp: Path):
            with temp.open("w", encoding="utf-8", newline="\n") as text_file:
                def append_page(index: int, text: str):
                    if index > 0:
                        text_file.write("\n\n")
                    text_file.write(f"--- Página / cuadro {index + 1} ---\n")
                    text_file.write(text.strip() or "[Sin texto reconocido]")
                    text_file.write("\n")
                if mode == "native":
                    reader = checked_reader(file)
                    for index, page in enumerate(reader.pages):
                        check_cancel(cancel)
                        progress(file_index, len(files), f"Leyendo {file.name} · página {index + 1}/{len(reader.pages)}")
                        append_page(index, page.extract_text() or "")
                else:
                    assert executable is not None
                    with tempfile.TemporaryDirectory(prefix="local-doc-kit-ocr-") as folder:
                        scratch = Path(folder)
                        if file.suffix.lower() == ".pdf":
                            checked_reader(file)
                            document = pdfium.PdfDocument(file)
                            try:
                                for index in range(len(document)):
                                    check_cancel(cancel)
                                    progress(file_index, len(files), f"OCR {file.name} · página {index + 1}/{len(document)}")
                                    with _render_page(document, index, int(dpi)) as image:
                                        append_page(index, _run_ocr(executable, image, language, int(psm), scratch, cancel))
                            finally:
                                document.close()
                        else:
                            with Image.open(file) as image:
                                for index in range(getattr(image, "n_frames", 1)):
                                    check_cancel(cancel)
                                    image.seek(index)
                                    progress(file_index, len(files), f"OCR {file.name} · cuadro {index + 1}/{getattr(image, 'n_frames', 1)}")
                                    oriented = ImageOps.exif_transpose(image)
                                    try:
                                        append_page(index, _run_ocr(executable, oriented, language, int(psm), scratch, cancel))
                                    finally:
                                        if oriented is not image:
                                            oriented.close()
        output = write_output(directory, f"{file.stem}_{'ocr' if mode == 'ocr' else 'texto'}", ".txt", produce, cancel)
        outputs.append(output)
        progress(file_index + 1, len(files), f"Guardado {output.name}")
    return outputs
