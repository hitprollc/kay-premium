"""A very small PDF writer: Helvetica, filled boxes, lines and one JPEG. Enough for a report, and nothing to install."""

from __future__ import annotations

W, H = 595, 842  # A4 in points
_WIDTHS = dict(zip(map(chr, range(32, 127)), (
    278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278, *[556] * 10, 278, 278, 584, 584, 584, 556, 1015,
    667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778, 667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611,
    278, 278, 278, 469, 556, 333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278,
    556, 500, 722, 500, 500, 500, 334, 260, 334, 584,
), strict=True))


def width(text: str, size: float, bold: bool = False) -> float:
    return sum(_WIDTHS.get(c, 556) for c in text) * size / 1000 * (1.07 if bold else 1)


def wrap(text: str, size: float, room: float, bold: bool = False) -> list[str]:
    out = []
    for part in text.splitlines() or [""]:
        line = ""
        for word in part.split():
            while width(word, size, bold) > room:  # one word longer than the line
                cut = len(word)
                while cut > 1 and width(word[:cut], size, bold) > room:
                    cut -= 1
                out += [line] if line else []
                out.append(word[:cut])
                line, word = "", word[cut:]
            if line and width(f"{line} {word}", size, bold) > room:
                out.append(line)
                line = word
            else:
                line = f"{line} {word}".strip()
        out.append(line)
    return out


def _color(value: str) -> str:
    return " ".join(f"{int(value[i:i + 2], 16) / 255:.3f}" for i in (1, 3, 5))


class Pdf:
    def __init__(self) -> None:
        self.pages: list[list[str]] = []
        self.image: tuple[bytes, int, int] | None = None
        self.add_page()

    def add_page(self) -> None:
        self.pages.append([])

    def box(self, x: float, y: float, w: float, h: float, color: str) -> None:
        """y counts from the top of the page."""
        self.pages[-1].append(f"{_color(color)} rg {x:.1f} {H - y - h:.1f} {w:.1f} {h:.1f} re f")

    def text(self, x: float, y: float, text: str, size: float = 10, color: str = "#221c15", bold: bool = False) -> None:
        raw = text.encode("cp1252", "replace").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)").decode("latin-1")
        raw = "".join(c if c >= " " else " " for c in raw)
        self.pages[-1].append(f"BT {_color(color)} rg /F{2 if bold else 1} {size} Tf {x:.1f} {H - y:.1f} Td ({raw}) Tj ET")

    def picture(self, x: float, y: float, w: float, h: float) -> None:
        self.pages[-1].append(f"q {w:.1f} 0 0 {h:.1f} {x:.1f} {H - y - h:.1f} cm /Im Do Q")

    def output(self) -> bytes:
        count = len(self.pages)
        objects = [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            f"<< /Type /Pages /Count {count} /Kids [{' '.join(f'{6 + 2 * i} 0 R' for i in range(count))}] >>".encode(),
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
        ]
        data, w, h = self.image or (b"", 1, 1)
        objects.append(
            f"<< /Type /XObject /Subtype /Image /Width {w} /Height {h} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length {len(data)} >>\nstream\n".encode() + data + b"\nendstream"
            if self.image else b"<< >>"
        )
        xobject = " /XObject << /Im 5 0 R >>" if self.image else ""
        for i, page in enumerate(self.pages):
            body = "\n".join(page).encode("latin-1")
            objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {W} {H}] /Resources << /Font << /F1 3 0 R /F2 4 0 R >>{xobject} >> /Contents {7 + 2 * i} 0 R >>".encode())
            objects.append(f"<< /Length {len(body)} >>\nstream\n".encode() + body + b"\nendstream")
        out, places = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"), []
        for number, content in enumerate(objects, 1):
            places.append(len(out))
            out += f"{number} 0 obj\n".encode() + content + b"\nendobj\n"
        start = len(out)
        out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
        for place in places:
            out += f"{place:010d} 00000 n \n".encode()
        out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()
        return bytes(out)
