from __future__ import annotations

import html
import io
import re
from dataclasses import dataclass
from datetime import UTC, datetime

from app.services.document_template_engine import (
    DOCUMENT_DISCLAIMER,
    DocumentTemplateEngine,
)

_INLINE_CODE_RE = re.compile(r"`([^`]+)`")
_BOLD_RE = re.compile(r"\*\*([^*]+)\*\*")
_ITALIC_RE = re.compile(r"(?<!\*)\*([^*]+)\*(?!\*)")


def _format_inline(text: str) -> str:
    """Escape HTML and format inline Markdown bold, italic, and code spans."""
    escaped = html.escape(text, quote=True)
    # Protect inline code spans first
    code_tokens: list[str] = []

    def _replace_code(match: re.Match[str]) -> str:
        idx = len(code_tokens)
        code_tokens.append(f"<code>{match.group(1)}</code>")
        return f"\x00CODE{idx}\x00"

    escaped = _INLINE_CODE_RE.sub(_replace_code, escaped)
    escaped = _BOLD_RE.sub(r"<strong>\1</strong>", escaped)
    escaped = _ITALIC_RE.sub(r"<em>\1</em>", escaped)
    for idx, snippet in enumerate(code_tokens):
        escaped = escaped.replace(f"\x00CODE{idx}\x00", snippet)
    return escaped


def markdown_to_html(markdown_text: str) -> str:
    """Deterministically convert Markdown (headings, lists, tables, blockquotes) to safe HTML."""
    lines = markdown_text.splitlines()
    out: list[str] = []
    in_ul = False
    in_ol = False
    in_blockquote = False
    table_rows: list[list[str]] = []

    def close_lists() -> None:
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    def close_blockquote() -> None:
        nonlocal in_blockquote
        if in_blockquote:
            out.append("</blockquote>")
            in_blockquote = False

    def flush_table() -> None:
        nonlocal table_rows
        if not table_rows:
            return
        header = table_rows[0]
        body_start = 1
        if len(table_rows) > 1 and all(
            set(cell.strip()).issubset({"-", ":", " "}) for cell in table_rows[1]
        ):
            body_start = 2
        out.append("<table><thead><tr>")
        for cell in header:
            out.append(f"<th>{_format_inline(cell.strip())}</th>")
        out.append("</tr></thead><tbody>")
        for row in table_rows[body_start:]:
            out.append("<tr>")
            for idx in range(len(header)):
                val = row[idx].strip() if idx < len(row) else ""
                out.append(f"<td>{_format_inline(val)}</td>")
            out.append("</tr>")
        out.append("</tbody></table>")
        table_rows = []

    for raw_line in lines:
        stripped = raw_line.strip()

        if not stripped:
            close_lists()
            close_blockquote()
            flush_table()
            continue

        # Table row
        if stripped.startswith("|") and stripped.endswith("|") and len(stripped) > 2:
            close_lists()
            close_blockquote()
            cells = [c for c in stripped.strip("|").split("|")]
            table_rows.append(cells)
            continue
        else:
            flush_table()

        # Horizontal rule
        if stripped in {"---", "***", "___"}:
            close_lists()
            close_blockquote()
            out.append("<hr />")
            continue

        # Headings
        heading_match = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if heading_match:
            close_lists()
            close_blockquote()
            level = len(heading_match.group(1))
            out.append(f"<h{level}>{_format_inline(heading_match.group(2))}</h{level}>")
            continue

        # Blockquote
        if stripped.startswith(">"):
            close_lists()
            quote_text = stripped.lstrip(">").strip()
            if not in_blockquote:
                out.append("<blockquote>")
                in_blockquote = True
            out.append(f"<p>{_format_inline(quote_text)}</p>")
            continue
        else:
            close_blockquote()

        # Unordered list / checklist
        ul_match = re.match(r"^[-*]\s+(.*)$", stripped)
        if ul_match:
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            item_text = ul_match.group(1)
            if item_text.startswith("[ ] "):
                item_text = "\u2610 " + item_text[4:]
            elif item_text.lower().startswith("[x] "):
                item_text = "\u2611 " + item_text[4:]
            out.append(f"<li>{_format_inline(item_text)}</li>")
            continue

        # Ordered list
        ol_match = re.match(r"^\d+\.\s+(.*)$", stripped)
        if ol_match:
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                out.append("<ol>")
                in_ol = True
            out.append(f"<li>{_format_inline(ol_match.group(1))}</li>")
            continue

        close_lists()
        out.append(f"<p>{_format_inline(stripped)}</p>")

    close_lists()
    close_blockquote()
    flush_table()
    return "\n".join(out)


def slugify_filename(name: str) -> str:
    """Create a safe ASCII filename slug."""
    ascii_only = re.sub(r"[^a-zA-Z0-9_-]+", "-", name).strip("-").lower()
    return ascii_only[:64] or "dpdp-document"


@dataclass(frozen=True)
class ExportArtifact:
    """Exported document payload and HTTP content headers."""

    content: bytes
    media_type: str
    filename: str


class DocumentExporter:
    """Exports DPDP document drafts as Markdown, HTML, or PDF."""

    def __init__(self, template_engine: DocumentTemplateEngine | None = None) -> None:
        self.template_engine = template_engine or DocumentTemplateEngine()

    def export(
        self,
        *,
        title: str,
        content_markdown: str,
        document_type: str,
        language: str,
        version_number: int,
        status: str,
        company_name: str,
        export_format: str,
    ) -> ExportArtifact:
        """Render the document into Markdown, HTML, or PDF bytes."""
        fmt = export_format.strip().lower()
        if fmt == "md":
            fmt = "markdown"

        slug = slugify_filename(f"{document_type.lower()}-v{version_number}-{language.lower()}")
        if fmt == "markdown":
            md_body = content_markdown.strip()
            if DOCUMENT_DISCLAIMER not in md_body:
                md_body = f"> **Disclaimer:** {DOCUMENT_DISCLAIMER}\n\n{md_body}"
            header = (
                f"<!-- Company: {company_name} | Type: {document_type} | "
                f"Language: {language} | Version: v{version_number} | Status: {status} -->\n\n"
            )
            return ExportArtifact(
                content=(header + md_body + "\n").encode("utf-8"),
                media_type="text/markdown; charset=utf-8",
                filename=f"{slug}.md",
            )

        body_html = markdown_to_html(content_markdown)
        full_html = self.template_engine.render_export_html(
            {
                "title": title,
                "company_name": company_name,
                "document_type": document_type,
                "language": language,
                "version_number": version_number,
                "status": status,
                "exported_at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
                "disclaimer": DOCUMENT_DISCLAIMER,
                "body_html": body_html,
            }
        )

        if fmt == "html":
            return ExportArtifact(
                content=full_html.encode("utf-8"),
                media_type="text/html; charset=utf-8",
                filename=f"{slug}.html",
            )

        if fmt == "pdf":
            pdf_bytes = self._render_pdf(full_html=full_html, title=title, content_markdown=content_markdown)
            return ExportArtifact(
                content=pdf_bytes,
                media_type="application/pdf",
                filename=f"{slug}.pdf",
            )

        raise ValueError(f"Unsupported export format: {export_format}")

    @staticmethod
    def _render_pdf(*, full_html: str, title: str, content_markdown: str) -> bytes:
        """Render multi-page PDF using PyMuPDF Story, falling back to fpdf2 if needed."""
        try:
            import pymupdf

            buf = io.BytesIO()
            writer = pymupdf.DocumentWriter(buf)
            story = pymupdf.Story(html=full_html)
            mediabox = pymupdf.paper_rect("a4")
            where = mediabox + (36, 36, -36, -36)
            more = True
            pages = 0
            while more and pages < 100:
                dev = writer.begin_page(mediabox)
                more, _ = story.place(where)
                story.draw(dev, None)
                writer.end_page()
                pages += 1
            writer.close()
            return buf.getvalue()
        except ImportError:
            import fpdf

            pdf = fpdf.FPDF()
            pdf.set_auto_page_break(auto=True, margin=15)
            pdf.add_page()
            pdf.set_font("Helvetica", "B", 14)
            safe_title = title.encode("latin-1", "replace").decode("latin-1")
            pdf.multi_cell(0, 8, safe_title)
            pdf.ln(3)
            pdf.set_font("Helvetica", size=10)
            pdf.multi_cell(0, 6, DOCUMENT_DISCLAIMER)
            pdf.ln(4)
            safe_body = content_markdown.encode("latin-1", "replace").decode("latin-1")
            pdf.multi_cell(0, 6, safe_body)
            return bytes(pdf.output())
