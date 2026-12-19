"""PDF generation for word practice and SRT analysis reports."""

import datetime as _dt
import re


def _pdf_escape(text: str) -> str:
    """Sanitize text for a PDF literal string."""
    text = str(text).encode("latin-1", "replace").decode("latin-1")
    return re.sub(r"([\\()])", r"\\\1", text)


def _render_pdf(objects: list[str]) -> bytes:
    """Turn PDF objects into a complete PDF byte string."""
    pdf = "%PDF-1.4\n"
    positions = [0]
    for index, obj in enumerate(objects):
        positions.append(len(pdf))
        pdf += f"{index + 1} 0 obj\n{obj}\nendobj\n"
    startxref = len(pdf)
    pdf += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    pdf += "\n".join(f"{position:010d} 00000 n " for position in positions[1:]) + "\n"
    pdf += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{startxref}\n%%EOF"
    return pdf.encode("latin-1")


def _word_page(words: list[str], offset: int) -> str:
    rows = [
        "BT", "/F1 20 Tf", "54 790 Td", "(SSB 60-Word Practice Test) Tj",
        "/F1 10 Tf", "0 -28 Td",
        f"(Date: {_dt.date.today().strftime('%m/%d/%Y')}  |  Total Words: 60  |  Time per Word: 15 seconds) Tj",
        "0 -30 Td",
    ]
    for index, word in enumerate(words):
        rows.append(f"({_pdf_escape(f'{offset + index + 1:02d}. {word}')}) Tj")
        rows.append("0 -18 Td")
    rows.append("ET")
    return "\n".join(rows)


def build_word_pdf(words: list[str]) -> bytes:
    """Build the two-page word-list practice PDF."""
    streams = [_word_page(words[:30], 0), _word_page(words[30:60], 30)]
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 5 0 R >> >> /Contents 6 0 R >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 5 0 R >> >> /Contents 7 0 R >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    objects.extend(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream" for stream in streams)
    return _render_pdf(objects)


def _wrap(text: str, width: int = 92) -> list[str]:
    lines = []
    for paragraph in str(text or "").split("\n"):
        current = ""
        for word in paragraph.strip().split():
            candidate = f"{current} {word}" if current else word
            if len(candidate) > width:
                if current:
                    lines.append(current)
                current = word
            else:
                current = candidate
        if current:
            lines.append(current)
    return lines


def _report_field(label: str, value, lines: list[str]) -> None:
    wrapped = _wrap(value) or ["-"]
    for index, line in enumerate(wrapped):
        lines.append(f"{label}: {line}" if index == 0 else f"    {line}")


def _report_lines(questions: list, responses: dict, analysis: dict) -> list[str]:
    analysis = analysis if isinstance(analysis, dict) else {}
    answered_count = sum(1 for value in responses.values() if isinstance(value, str) and value.strip())
    lines = [
        "SSB PRACTICE - SRT ANALYSIS REPORT",
        f"Date: {_dt.date.today().strftime('%d %b %Y')}  |  Answered {answered_count} of {len(questions)} situations",
        "", "OVERALL ASSESSMENT",
    ]
    _report_field("", analysis.get("summary"), lines)
    lines.extend(["", "PERFORMANCE DIMENSIONS"])
    for dimension in analysis.get("dimensions") or []:
        if isinstance(dimension, dict):
            lines.append(f"  - {dimension.get('name')}: {dimension.get('score')} / 100")
    lines.extend(["", "STRENGTHS"])
    for strength in analysis.get("strengths") or []:
        _report_field("  -", strength, lines)
    lines.extend(["", "IMPROVEMENTS"])
    for improvement in analysis.get("improvements") or []:
        _report_field("  -", improvement, lines)
    lines.extend(["", "SITUATION-BY-SITUATION EVALUATION", ""])
    for item in analysis.get("items") or []:
        if not isinstance(item, dict):
            continue
        lines.extend([f"SRT {str(item.get('id', '?')).zfill(2)}  |  Score {item.get('score', '-')} / 10"])
        _report_field("Situation", item.get("situation"), lines)
        _report_field("Your response", item.get("response") or "No response recorded.", lines)
        _report_field("Feedback", item.get("feedback"), lines)
        _report_field("How to improve", item.get("improvement"), lines)
        lines.append("")
    return lines


def _report_stream(page_number: int, total_pages: int, lines: list[str]) -> str:
    rows = [
        "BT", "/F1 13 Tf", "42 800 Td",
        f"({_pdf_escape(f'SSB Practice - SRT Analysis Report  |  Page {page_number} of {total_pages}')}) Tj",
        "/F1 9 Tf", "0 -26 Td",
    ]
    for line in lines:
        rows.extend([f"({_pdf_escape(line)}) Tj", "0 -13 Td"])
    rows.append("ET")
    return "\n".join(rows)


def build_report_pdf(questions: list, responses: dict, analysis: dict) -> bytes:
    """Build a paginated PDF containing questions, answers, and analysis."""
    entries = _report_lines(questions, responses, analysis)
    pages: list[list[str]] = [[]]
    for line in entries:
        if len(pages[-1]) >= 42:
            pages.append([])
        pages[-1].append(line)

    page_count = len(pages)
    content_start = 3 + page_count
    font_number = content_start + page_count
    page_kids = " ".join(f"{3 + index} 0 R" for index in range(page_count))
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{page_kids}] /Count {page_count} >>",
    ]
    for index in range(page_count):
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 {font_number} 0 R >> >> /Contents {content_start + index} 0 R >>"
        )
    objects.extend(
        f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream"
        for stream in (_report_stream(index + 1, page_count, pages[index]) for index in range(page_count))
    )
    objects.append("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    return _render_pdf(objects)
