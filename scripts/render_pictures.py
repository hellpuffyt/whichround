"""Run the commands below and draw what they print, as PNG files in docs/images/.

    python scripts/render_pictures.py /path/to/chrome-headless-shell

The text in a picture is exactly what the command printed. Only the colours are added, and lines
longer than 80 characters are broken, as a terminal does.
"""

import os
import subprocess
import sys
import tempfile
from html import escape
from pathlib import Path

ROOT = Path(__file__).parent.parent
IMAGES = ROOT / "docs" / "images"
COLUMNS = 80
COMMANDS = {
    "one-rule-fits": "whichround examples/one.json",
    "no-rule-fits": 'whichround examples/none.json; echo "exit code $?"',
    "next-invoice": "whichround examples/several.json | tail -n 11",
}
SOCIAL = "whichround examples/one.json | head -n 4"
THEMES = {
    "light": {"back": "#f6f8fa", "text": "#1f2328", "good": "#116329", "bad": "#b42318"},
    "dark": {"back": "#161b22", "text": "#d7dde5", "good": "#8ddb8c", "bad": "#ff9e8f"},
}


def run(command: str) -> str:
    path = f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}"
    result = subprocess.run(  # noqa: S602 - the fixed commands above
        command, shell=True, cwd=ROOT, env={**os.environ, "PATH": path}, capture_output=True, text=True
    )
    if not result.stdout.strip() or result.stderr:
        raise SystemExit(f"unexpected result from: {command}\n{result.stderr}")
    return result.stdout.rstrip("\n")


def rows(text: str, theme: dict[str, str]) -> list[str]:
    """One HTML line for each line on the screen."""
    lines = []
    for line in text.split("\n"):
        good = line.startswith(("One known rule", "To narrow it down"))
        bad = line.startswith(("No known rule", "exit code"))
        colour = theme["good" if good else "bad" if bad else "text"]
        for start in range(0, max(len(line), 1), COLUMNS):
            part = escape(line[start : start + COLUMNS])
            lines.append(f'<span style="color:{colour}">{part}</span>')
    return lines


def shoot(browser: str, html: str, size: tuple[int, int], scale: int, target: Path) -> None:
    with tempfile.TemporaryDirectory() as folder:
        page = Path(folder) / "page.html"
        page.write_text(f'<!doctype html><meta charset="utf-8">{html}', encoding="utf-8")
        options = [
            f"--screenshot={target}",
            f"--window-size={size[0]},{size[1]}",
            f"--force-device-scale-factor={scale}",
            "--hide-scrollbars",
        ]
        subprocess.run([browser, *options, page.as_uri()], check=True, capture_output=True)  # noqa: S603


def terminal(lines: list[str], theme: dict[str, str], font: int, padding: int) -> str:
    return (
        f'<pre style="margin:0;padding:{padding}px;background:{theme["back"]};color:{theme["text"]};'
        f'font:{font}px/1.5 ui-monospace,Menlo,Consolas,monospace">' + "\n".join(lines) + "</pre>"
    )


def main() -> None:
    browser = sys.argv[1]
    notes = ["# How the pictures were made\n", (__doc__ or "").split("\n\n", 1)[1]]
    for name, command in COMMANDS.items():
        text = f"$ {command}\n{run(command)}"
        for mode, theme in THEMES.items():
            lines = rows(text, theme)
            html = f'<body style="margin:0;background:{theme["back"]}">{terminal(lines, theme, 20, 24)}'
            width = max(len(line) for line in text.split("\n"))
            size = (min(width, COLUMNS) * 12 + 60, len(lines) * 30 + 48)
            shoot(browser, html, size, 2, IMAGES / f"{name}-{mode}.png")
        notes.append(f"`{name}-light.png` and `{name}-dark.png`:\n\n```sh\n{command}\n```\n")
    dark = THEMES["dark"]
    html = (
        f'<body style="margin:0;background:{dark["back"]};color:{dark["text"]};'
        'font-family:system-ui,sans-serif"><div style="padding:64px 64px 36px">'
        '<div style="font-size:84px;font-weight:700">whichround</div>'
        '<div style="font-size:34px;margin-top:12px">Finds which rounding rules could have produced '
        "the invoices you already have</div></div>"
        '<div style="margin:0 64px;border:1px solid #3d444d;border-radius:10px;overflow:hidden">'
        + terminal(rows(f"$ whichround examples/one.json\n{run(SOCIAL)}", dark), dark, 27, 28)
        + "</div>"
    )
    shoot(browser, html, (1280, 640), 1, IMAGES / "social-preview.png")
    notes.append(f"`social-preview.png`, 1280 x 640, the output below the title:\n\n```sh\n{SOCIAL}\n```\n")
    (IMAGES / "README.md").write_text("\n".join(notes), encoding="utf-8")


if __name__ == "__main__":
    main()
