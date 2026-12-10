# PDF MASTER · Local Doc Kit

**Tu caja de herramientas de documentos, sin nube.** Aplicación de escritorio de Nah086 (Edwar) para procesar archivos directamente en el computador. No requiere cuenta ni ejecuta un servidor web.

## Herramientas

| Herramienta | Funcionalidad |
| :--- | :--- |
| Unir PDF | Seleccionar varios PDFs, reorganizar su orden y guardarlos como un solo documento. |
| Dividir PDF | Exportar cada página o grupos definidos por rangos como `1-3, 5, 7-9`. |
| Comprimir PDF | Optimizar contenido y duplicados sin rasterizar, o generar un PDF basado en imágenes con resolución y calidad configurables. |
| Convertir imágenes | PNG, JPEG, WEBP, TIFF y BMP; entradas también GIF. Redimensionar opcionalmente, gestionar transparencia y separar fotogramas. |
| OCR y texto | Reconocer texto de imágenes y PDFs escaneados con Tesseract; extraer texto seleccionable de PDFs sin OCR. Exporta TXT UTF-8. |

La ventana incluye selección múltiple, reordenamiento, tamaño de archivo, configuración, progreso, cancelación, mensajes y apertura de la carpeta de resultados.

## Windows sin instalar Python: edición portátil 1.1.1

La edición portátil reúne el ejecutable y sus dependencias locales. Cuando GitHub Actions termine la compilación y publique el paquete, se podrá descargar desde la sección **Releases** de este repositorio.

1. Descarga `PDF-MASTER-Windows-x64.zip` (Windows de 64 bits).
2. Extrae toda la carpeta.
3. Abre `PDF-MASTER.exe`. Conserva las carpetas `_internal` y `tesseract` junto al ejecutable.
4. Los documentos se procesan localmente, incluido el OCR en español e inglés.

No necesita Python instalado. La firma de autor Nah086 aparece en la interfaz y en las propiedades del ejecutable. No es una firma digital con certificado. El ejecutable no está firmado digitalmente; verifica la procedencia de la descarga y el SHA-256 que acompaña el paquete. Si quieres recompilarlo, utiliza `packaging/build-windows.ps1` en una máquina de desarrollo Windows con Python 3.12 y Tesseract.

## Instalación desde código fuente en Windows

1. Instala Python 3.11 o 3.12 desde [Python oficial](https://www.python.org/downloads/windows/), incluyendo el lanzador `py` o PATH.
2. Descarga o clona este repositorio. Abre la carpeta del proyecto.
3. Ejecuta **Instalar.bat**. Crea un entorno virtual e instala las tres dependencias.
4. Ejecuta **Abrir-PDF-Master.bat** cuando quieras usar la aplicación.

Para descargar el código desde PowerShell:

```powershell
Set-Location ([Environment]::GetFolderPath('Desktop'))
git clone https://github.com/Edwar-Nah086/PDF-MASTER.git
Set-Location PDF-MASTER
.\Instalar.bat
.\Abrir-PDF-Master.bat
```

### OCR local (opcional)

Unir, dividir, comprimir, convertir y extraer texto nativo funcionan sin instalar Tesseract.

Para reconocer texto de escaneos e imágenes instala [Tesseract OCR siguiendo la documentación oficial](https://tesseract-ocr.github.io/tessdoc/Installation.html) con los archivos de idioma español (`spa`) e inglés (`eng`). La aplicación detecta el ejecutable en PATH o en las ubicaciones habituales de Windows. También admite la variable de entorno `TESSERACT_PATH` con la ruta exacta a `tesseract.exe`.

Pulsa **Detectar** en la sección OCR después de instalarlo. Si ambos idiomas están instalados, la aplicación podrá usar `spa+eng`. Los datos de idioma se cargan desde el equipo y no requieren Internet.

### Instalación sin conexión

La primera instalación normalmente descarga Python, paquetes e idiomas OCR. Una vez instalados, **todas las funciones operan sin conexión**. Para preparar paquetes de Python en otra máquina con la misma versión, sistema y arquitectura:

```powershell
python -m pip download --only-binary=:all: -r requirements.txt -d wheels
```

Copia la carpeta `wheels` al proyecto. `Instalar.bat` la detectará y usará `--no-index`. Transfiere también el instalador oficial de Python y Tesseract con sus idiomas si el equipo destino carece de ellos.

### Otros sistemas

Con Python, Tkinter y Tesseract opcional instalados:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

## Privacidad y límites

- El motor no contiene llamadas HTTP, telemetría, almacenamiento remoto ni APIs de terceros.
- Los archivos originales nunca se sobrescriben. Los resultados se guardan en la carpeta seleccionada, por defecto `PDF-Master-Salida` dentro de tu perfil. Si existe un nombre, se genera otro con un número.
- El OCR usa archivos temporales locales que se eliminan al terminar; esto no equivale a borrado forense. Elige una carpeta que no esté sincronizada con servicios externos.
- No hay una cuota artificial de peso impuesta por la aplicación. La capacidad real depende de RAM, espacio, dimensiones de imagen, salvaguardas de las librerías y complejidad de los documentos.
- Una optimización sin pérdida que no reduce el tamaño deja una copia idéntica. La compresión por imagen puede perder resolución, texto seleccionable, enlaces, formularios y otros elementos interactivos; se confirma antes de ejecutarla y puede aumentar el peso de PDFs ya pequeños.
- Los documentos modificados pueden invalidar firmas digitales. No modifica los originales ni intenta romper contraseñas; requiere una copia autorizada accesible. El OCR no garantiza una transcripción perfecta.
- Se eliminan metadatos heredados en las imágenes convertidas, pero la herramienta no es un anonimizador de PDF ni un sistema de borrado seguro.
- La cancelación es cooperativa: finaliza el paso actual y conserva las salidas que ya completó. No elimina archivos que hayas generado.

## Estructura

```text
PDF-MASTER/
├── run.py                       # Entrada de la aplicación
├── Instalar.bat                 # Instalación Windows
├── Abrir-PDF-Master.bat         # Abrir aplicación
├── Verificar.bat                # Diagnóstico y pruebas
├── requirements.txt
├── doc_kit/
│   ├── engine.py               # Operaciones locales
│   ├── app.py                  # Interfaz gráfica
│   └── __init__.py
└── tests/
    └── test_engine.py
```

## Validación

```powershell
python run.py --check
python -m unittest discover -s tests -v
```

Los tests crean documentos sintéticos en una carpeta temporal y verifican unión, orden, división, compresión, imágenes transparentes, múltiples fotogramas, OCR, cancelación, no sobrescritura y protección de los originales. La prueba OCR se salta si no está instalado el idioma `eng` de Tesseract.

## Tecnologías

Python + Tkinter, pypdf, Pillow, pypdfium2 y Tesseract OCR (opcional). Las dependencias conservan sus propias licencias.
