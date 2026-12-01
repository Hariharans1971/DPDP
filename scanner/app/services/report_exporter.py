from __future__ import annotations

import io
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.schemas.report import ReadinessReportResponse
from app.services.document_exporter import ExportArtifact, slugify_filename

_TEMPLATES_EXPORT_DIR = Path(__file__).resolve().parent.parent / "templates" / "export"


class ReadinessReportExporter:
    """Renders an executive one-page DPDP Readiness Report PDF."""

    def __init__(self) -> None:
        self._env = Environment(
            loader=FileSystemLoader(str(_TEMPLATES_EXPORT_DIR)),
            autoescape=select_autoescape(["html", "j2"]),
            trim_blocks=True,
            lstrip_blocks=True,
        )

    def render_html(self, report: ReadinessReportResponse) -> str:
        """Render the HTML representation of the executive readiness report."""
        template = self._env.get_template("readiness_report.html.j2")
        return template.render(
            report=report,
            brand_color=report.company_overview.brand_color,
            generated_label=report.company_overview.generated_at.strftime(
                "%Y-%m-%d %H:%M UTC"
            ),
        )

    def export_pdf(self, report: ReadinessReportResponse) -> ExportArtifact:
        """Render the executive report to PDF bytes using PyMuPDF Story (fpdf2 fallback)."""
        full_html = self.render_html(report)
        slug = slugify_filename(
            f"dpdp-readiness-report-{report.company_overview.company_name}"
        )
        pdf_bytes = self._render_pdf_bytes(full_html=full_html, report=report)
        return ExportArtifact(
            content=pdf_bytes,
            media_type="application/pdf",
            filename=f"{slug}.pdf",
        )

    @staticmethod
    def _render_pdf_bytes(
        *, full_html: str, report: ReadinessReportResponse
    ) -> bytes:
        try:
            import pymupdf

            buf = io.BytesIO()
            writer = pymupdf.DocumentWriter(buf)
            story = pymupdf.Story(html=full_html)
            mediabox = pymupdf.paper_rect("a4")
            where = mediabox + (24, 24, -24, -24)
            more = True
            pages = 0
            while more and pages < 10:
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
            pdf.set_auto_page_break(auto=True, margin=12)
            pdf.add_page()
            pdf.set_font("Helvetica", "B", 14)
            company_safe = report.company_overview.company_name.encode(
                "latin-1", "replace"
            ).decode("latin-1")
            pdf.multi_cell(0, 7, f"DPDP Readiness Report - {company_safe}")
            pdf.set_font("Helvetica", size=10)
            pdf.multi_cell(
                0,
                6,
                f"Overall Score: {report.overall_score.overall_score}/100 ({report.overall_score.readiness_label})",
            )
            pdf.ln(3)
            for item in report.recommended_action_plan[:5]:
                safe_line = f"- [{item.priority}] {item.title}".encode(
                    "latin-1", "replace"
                ).decode("latin-1")
                pdf.multi_cell(0, 5, safe_line)
            pdf.ln(4)
            pdf.multi_cell(0, 5, report.disclaimer)
            return bytes(pdf.output())
