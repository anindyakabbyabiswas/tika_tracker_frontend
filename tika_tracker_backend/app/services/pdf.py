"""A small, dependency-free PDF writer for the vaccination history (SRS 3.15, FR-MYV-07).

Plain A4 pages, built-in Helvetica (no font files), text and rules only. Characters outside Latin-1 (Bangla) cannot be
shown in a built-in font, so callers pass English text; anything else prints as '?'. Output is deterministic."""
from __future__ import annotations

W, H, M = 595, 842, 42        # A4 in points, page margin
LEAD = 15                     # row height


def _esc(s: str) -> str:
    s = s.encode("latin-1", "replace").decode("latin-1")
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _fit(s: str, width: float, size: float) -> str:
    """Cut text to roughly `width` points (average Helvetica glyph is about half the font size)."""
    n = max(int(width / (size * 0.5)), 1)
    return s if len(s) <= n else s[: max(n - 1, 1)] + "..."


class Doc:
    def __init__(self) -> None:
        self.pages: list[list[str]] = [[]]
        self.y = H - M

    def _add(self, op: str) -> None:
        self.pages[-1].append(op)

    def text(self, x: float, y: float, s: str, size: float = 10, bold: bool = False) -> None:
        self._add(f"BT /{'F2' if bold else 'F1'} {size} Tf {x:.1f} {y:.1f} Td ({_esc(s)}) Tj ET")

    def rule(self, y: float, grey: float = 0.75) -> None:
        self._add(f"{grey} G 0.6 w {M} {y:.1f} m {W - M} {y:.1f} l S")

    def new_page(self) -> None:
        self.pages.append([])
        self.y = H - M

    def need(self, height: float) -> bool:
        """True (and a fresh page) when `height` does not fit above the bottom margin."""
        if self.y - height < M + 24:
            self.new_page()
            return True
        return False

    def line(self, s: str, size: float = 10, bold: bool = False, gap: float = LEAD) -> None:
        self.need(gap)
        self.text(M, self.y, s, size, bold)
        self.y -= gap

    def table_head(self, cols: list[tuple[str, float]]) -> None:
        self.need(LEAD * 2)
        x = M
        for label, w in cols:
            self.text(x, self.y, label, 9, True)
            x += w
        self.rule(self.y - 4, 0.4)
        self.y -= LEAD + 2

    def table_row(self, cols: list[tuple[str, float]], cells: list[str], head: list[tuple[str, float]] | None = None) -> None:
        if self.need(LEAD) and head:
            self.table_head(head)
        x = M
        for (_, w), cell in zip(cols, cells):
            self.text(x, self.y, _fit(cell, w - 6, 9), 9)
            x += w
        self.rule(self.y - 4)
        self.y -= LEAD

    def render(self, footer: str) -> bytes:
        total = len(self.pages)
        objs: list[bytes] = [b"", b"", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
                             b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"]
        kids = []
        for i, ops in enumerate(self.pages):
            ops = [*ops, f"BT /F1 8 Tf {M} {M - 14} Td ({_esc(footer)}   Page {i + 1} of {total}) Tj ET"]
            stream = "\n".join(ops).encode("latin-1")
            objs.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
            content_no = len(objs)
            objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {W} {H}] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
                        f"/Contents {content_no} 0 R >>".encode())
            kids.append(f"{len(objs)} 0 R")
        objs[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
        objs[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {total} >>".encode()
        out = bytearray(b"%PDF-1.4\n")
        offsets = []
        for n, body in enumerate(objs, 1):
            offsets.append(len(out))
            out += f"{n} 0 obj\n".encode() + body + b"\nendobj\n"
        xref = len(out)
        out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
        for off in offsets:
            out += f"{off:010d} 00000 n \n".encode()
        out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
        return bytes(out)
