"""Собирает docs/report.pdf из report.html: python docs/report/build.py

Примеры кода берутся прямо из исходных файлов, а результаты тестов из настоящего запуска pytest.
"""

import ast
import html
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from textwrap import dedent

from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name

HERE = Path(__file__).parent
ROOT = HERE.parent.parent
CHROME_PLACES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    shutil.which("google-chrome"),
    shutil.which("chromium"),
]


def python_code(path, name):
    """Находит класс, функцию или метод вида Class.method и возвращает его исходный код."""
    source = (ROOT / path).read_text(encoding="utf-8")
    nodes = [ast.parse(source)]
    for part in name.split("."):
        nodes = [child for node in nodes for child in node.body if getattr(child, "name", None) == part]
    if not nodes:
        raise SystemExit(f"В файле {path} нет {name}")
    lines = source.splitlines()
    pieces = []
    for node in nodes:  # у свойства два метода с одним именем: чтение и запись
        first = min([node.lineno, *(decorator.lineno for decorator in node.decorator_list)])
        pieces.append(dedent("\n".join(lines[first - 1 : node.end_lineno])))
    return "\n\n".join(pieces)


def js_code(path, name):
    source = (ROOT / path).read_text(encoding="utf-8")
    found = re.search(rf"^(export )?(async )?function {name}\(.*?^}}", source, re.DOTALL | re.MULTILINE)
    if not found:
        raise SystemExit(f"В файле {path} нет {name}")
    return found[0]


def insert_code(match):
    language, path, name = match.groups()
    code = python_code(path, name) if language == "python" else js_code(path, name)
    colored = highlight(code, get_lexer_by_name(language), HtmlFormatter(nowrap=True))
    return f"<figure><figcaption>{path}</figcaption><pre>{colored}</pre></figure>"


def run_tests():
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--disable-warnings", "--no-header", "-p", "no:cacheprovider"],
        cwd=ROOT, capture_output=True, text=True,
    )
    if result.returncode:
        raise SystemExit(result.stdout)
    return html.escape(result.stdout.strip())


def main():
    chrome = next((place for place in CHROME_PLACES if place and Path(place).exists()), None)
    if chrome is None:
        raise SystemExit("Не найден Google Chrome.")

    page = (HERE / "report.html").read_text(encoding="utf-8")
    page = re.sub(r"\{\{(python|js):(.+?):(.+?)\}\}", insert_code, page)
    page = page.replace("{{tests}}", run_tests())
    page = page.replace("{{highlight}}", HtmlFormatter(style="friendly").get_style_defs("pre"))
    page = page.replace("{{docs}}", (ROOT / "docs").as_uri()).replace("{{frontend}}", (ROOT / "frontend").as_uri())

    with tempfile.TemporaryDirectory() as folder:
        ready = Path(folder) / "report.html"
        ready.write_text(page, encoding="utf-8")
        output = ROOT / "docs" / "report.pdf"
        subprocess.run(
            [chrome, "--headless", "--allow-file-access-from-files", f"--user-data-dir={folder}/profile",
             "--no-pdf-header-footer", f"--print-to-pdf={output}", ready.as_uri()],
            check=True, capture_output=True, timeout=60,
        )
    print(f"Готово: {output}")


if __name__ == "__main__":
    main()
