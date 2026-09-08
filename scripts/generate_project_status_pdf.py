"""Generate a comprehensive, beautifully formatted Project Status PDF report for IBVAP."""
import os
import sys
from datetime import datetime

from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    HRFlowable,
    KeepTogether,
)
from reportlab.pdfgen import canvas


class NumberedCanvas(canvas.Canvas):
    """Canvas for generating multi-page documents with running headers and page numbers."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        self.saveState()
        self.setFont("Helvetica-Bold", 8)
        self.setFillColor(colors.HexColor("#475569"))

        # Header (pages > 1)
        if self._pageNumber > 1:
            self.drawString(54, 750, "IBVAP — Intelligent Border Video Analytics Platform | Status Report")
            self.drawRightString(558, 750, "SIH 2026 (PS 26187)")
            self.setStrokeColor(colors.HexColor("#CBD5E1"))
            self.setLineWidth(0.5)
            self.line(54, 744, 558, 744)

        # Footer (all pages)
        self.setFont("Helvetica", 8)
        self.drawString(54, 36, "Confidential — Team Infinite Horizons — For Evaluation & Development Tracking")
        page_str = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(558, 36, page_str)
        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.5)
        self.line(54, 48, 558, 48)

        self.restoreState()


def build_pdf_report(output_filename="IBVAP_Project_Status_Report.pdf"):
    doc = SimpleDocTemplate(
        output_filename,
        pagesize=letter,
        leftMargin=54,
        rightMargin=54,
        topMargin=54,
        bottomMargin=54,
    )

    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=4,
    )

    subtitle_style = ParagraphStyle(
        "DocSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=15,
        textColor=colors.HexColor("#0284C7"),
        spaceAfter=12,
    )

    h1_style = ParagraphStyle(
        "SectionH1",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=17,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=12,
        spaceAfter=6,
        keepWithNext=True,
    )

    h2_style = ParagraphStyle(
        "SectionH2",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=14,
        textColor=colors.HexColor("#1E293B"),
        spaceBefore=8,
        spaceAfter=4,
        keepWithNext=True,
    )

    body_style = ParagraphStyle(
        "BodyDark",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#334155"),
        spaceAfter=4,
    )

    bullet_style = ParagraphStyle(
        "BulletText",
        parent=body_style,
        leftIndent=12,
        firstLineIndent=-8,
        spaceAfter=3,
    )

    table_header_style = ParagraphStyle(
        "TableHeader",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=11,
        textColor=colors.white,
    )

    table_cell_style = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#1E293B"),
    )

    table_cell_bold = ParagraphStyle(
        "TableCellBold",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#0F172A"),
    )

    story = []

    # Title Banner
    story.append(Paragraph("IBVAP: Intelligent Border Video Analytics Platform", title_style))
    story.append(Paragraph("Comprehensive Project Progress, Completed Work & Pending Roadmap", subtitle_style))

    # Meta Table
    meta_data = [
        [
            Paragraph("<b>Problem Statement:</b> PS 26187 (SIH 2026)", table_cell_style),
            Paragraph("<b>Team:</b> Infinite Horizons", table_cell_style),
            Paragraph(f"<b>Generated:</b> {datetime.now().strftime('%d-%b-%Y')}", table_cell_style),
        ],
        [
            Paragraph("<b>Repository:</b> github.com/1pruthvik/IBVAP", table_cell_style),
            Paragraph("<b>Active Branch:</b> pruthvik (Lead)", table_cell_style),
            Paragraph("<b>Overall Completion:</b> <b>78%</b>", table_cell_style),
        ],
    ]
    t_meta = Table(meta_data, colWidths=[170, 160, 174])
    t_meta.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F1F5F9")),
                ("PADDING", (0, 0), (-1, -1), 5),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(t_meta)
    story.append(Spacer(1, 10))

    # Section 1: Executive Summary
    story.append(Paragraph("1. Executive Summary & Architecture", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0284C7"), spaceAfter=6))
    story.append(
        Paragraph(
            "<b>IBVAP</b> is an explainable, software-defined multi-camera threat intelligence platform that layers on top of existing "
            "border CCTV camera infrastructure. Rather than relying on simple bounding boxes, IBVAP fuses spatial foot-point tracking, "
            "virtual fence proximity, dwell times, cross-camera Re-ID association, and Time-to-Fence (TTF) velocity to compute an "
            "explainable <b>Threat Score (0–100)</b> with automated evidence aggregation.",
            body_style,
        )
    )

    # Section 2: Subsystem Status Overview Table
    story.append(Paragraph("2. Subsystem Completion Status Matrix", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0284C7"), spaceAfter=6))

    status_data = [
        [
            Paragraph("Subsystem / Module", table_header_style),
            Paragraph("Owner", table_header_style),
            Paragraph("Status", table_header_style),
            Paragraph("Key Deliverables Completed", table_header_style),
        ],
        [
            Paragraph("<b>Core Threat Fusion & TTF</b>", table_cell_bold),
            Paragraph("Pruthvik", table_cell_style),
            Paragraph("<font color='#059669'><b>100% DONE</b></font>", table_cell_style),
            Paragraph("0–100 Threat scoring, rule engine, 6-parameter fusion, TTF velocity prediction, human-readable explanations.", table_cell_style),
        ],
        [
            Paragraph("<b>Context & Spatial Engine</b>", table_cell_bold),
            Paragraph("Pruthvik", table_cell_style),
            Paragraph("<font color='#059669'><b>100% DONE</b></font>", table_cell_style),
            Paragraph("Shapely polygon restricted zones, virtual fence distance, dwell time, night-time multiplier.", table_cell_style),
        ],
        [
            Paragraph("<b>Cross-Camera Re-ID & Topology</b>", table_cell_bold),
            Paragraph("Pruthvik", table_cell_style),
            Paragraph("<font color='#D97706'><b>80% PROGRESS</b></font>", table_cell_style),
            Paragraph("Multi-camera transition graph, spatio-temporal validation windows, cosine similarity association.", table_cell_style),
        ],
        [
            Paragraph("<b>Command & Control UI (Web)</b>", table_cell_bold),
            Paragraph("Siri / Pruthvik", table_cell_style),
            Paragraph("<font color='#059669'><b>95% DONE</b></font>", table_cell_style),
            Paragraph("Live CCTV viewer with Quad-View matrix, 3D WebGL tactical terrain, 24-camera array, TTF gauge, event timeline.", table_cell_style),
        ],
        [
            Paragraph("<b>Backend REST + WS + PostGIS</b>", table_cell_bold),
            Paragraph("Nivish / Team", table_cell_style),
            Paragraph("<font color='#059669'><b>90% DONE</b></font>", table_cell_style),
            Paragraph("FastAPI 32+ endpoints, WebSocket real-time broadcast, PostGIS schemas, Redis caching, outbox service.", table_cell_style),
        ],
        [
            Paragraph("<b>Object Detection (YOLO)</b>", table_cell_bold),
            Paragraph("Shravani", table_cell_style),
            Paragraph("<font color='#D97706'><b>80% PROGRESS</b></font>", table_cell_style),
            Paragraph("YOLO11 wrapper, auto CUDA device detection, confidence filters, detection schemas, unit tests.", table_cell_style),
        ],
        [
            Paragraph("<b>Video Ingestion & Edge Buffer</b>", table_cell_bold),
            Paragraph("Ujwal", table_cell_style),
            Paragraph("<font color='#D97706'><b>70% PROGRESS</b></font>", table_cell_style),
            Paragraph("Stream orchestrator, multi-camera simulated video streams, live CLI stream test runner.", table_cell_style),
        ],
        [
            Paragraph("<b>Specialist AI (Face & ANPR)</b>", table_cell_bold),
            Paragraph("Team", table_cell_style),
            Paragraph("<font color='#DC2626'><b>20% PENDING</b></font>", table_cell_style),
            Paragraph("Folder architectures created; models/OCR pipelines to be hooked up conditionally.", table_cell_style),
        ],
    ]

    t_status = Table(status_data, colWidths=[120, 65, 75, 244])
    t_status.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("PADDING", (0, 0), (-1, -1), 4),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(t_status)
    story.append(Spacer(1, 10))

    # Section 3: Detailed Work Completed
    story.append(Paragraph("3. Detailed Work Completed (Deliverables)", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0284C7"), spaceAfter=6))

    story.append(Paragraph("<b>A. AI Inference, Threat Fusion & Context Engine:</b>", h2_style))
    completed_ai = [
        "<b>Explainable Threat Fusion:</b> Weighted heuristic rules fusing 6 distinct contextual dimensions (Restricted Zone, Night Operation, Direction Toward Fence, Dwell/Loitering, Cross-Camera Verification, Proximity).",
        "<b>Predictive Time-to-Fence (TTF):</b> Calculates ground contact foot-point trajectory velocity vectors to estimate exact seconds before perimeter boundary breach.",
        "<b>Best-Evidence Selector:</b> Evaluates image sharpness (Laplacian variance), bounding box resolution, and detection confidence across multi-camera streams to auto-select optimal forensic capture.",
        "<b>Cross-Camera Association:</b> Spatio-temporal graph modeling transition times between cameras (e.g., CAM-01 to CAM-02 in 5-25s) with cosine similarity matching.",
        "<b>Automated CLI Pipeline Runner:</b> Script for processing synthetic scenarios or real MP4 video streams with latency logging.",
    ]
    for item in completed_ai:
        story.append(Paragraph(f"• {item}", bullet_style))

    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>B. Command & Control Dashboard (React + Three.js):</b>", h2_style))
    completed_ui = [
        "<b>Tactical Command Layout:</b> Single-screen responsive dashboard running at <code>http://localhost:3000/</code>.",
        "<b>Live CCTV Stream Viewer:</b> Includes Quad-View 2x2 multi-camera matrix, Night-Vision (NV-IR) and Thermal FLIR filters, and live AI bounding box overlays.",
        "<b>3D WebGL Border Terrain:</b> Interactive Three.js scene showing border terrain, fence lines, camera towers, searchlights, and real-time intruder positioning.",
        "<b>24-Camera Array Strip:</b> Horizontal network overview with sector filtering, online/offline status, and live video stream indicators.",
        "<b>Threat Intelligence Panel:</b> Radial threat score gauge, TTF countdown, explainable alert reasons, and quick drilldown audit modal.",
    ]
    for item in completed_ui:
        story.append(Paragraph(f"• {item}", bullet_style))

    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>C. Backend Architecture, Database & APIs:</b>", h2_style))
    completed_be = [
        "<b>FastAPI Platform:</b> Complete modular backend with REST endpoints for cameras, events, evidence, audit logs, and metrics.",
        "<b>Real-Time WebSockets:</b> Live alert broadcast channel with client subscription handling.",
        "<b>Database Schemas:</b> SQLAlchemy 2.0 async models with PostGIS spatial geography geometry support.",
        "<b>Outbox Pattern & Retention Worker:</b> Background workers ensuring reliable alert dispatch and automated evidence storage tiering.",
    ]
    for item in completed_be:
        story.append(Paragraph(f"• {item}", bullet_style))

    story.append(Spacer(1, 10))

    # Section 4: Detailed Work Left
    story.append(Paragraph("4. Remaining Work & Development Roadmap", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0284C7"), spaceAfter=6))

    story.append(Paragraph("<b>Priority 1: Critical for SIH Demonstration & Pitch</b>", h2_style))
    p1_items = [
        "<b>Re-ID Feature Extractor Model (apps/inference/reid/):</b> Plug in an OSNet/ResNet lightweight feature extractor to generate 128/512-dim embedding vectors directly from cropped person detections.",
        "<b>Specialist AI — Conditional Face & ANPR (apps/inference/face, anpr):</b> Implement lightweight face crop quality gate and OCR license plate reader triggered only when high-threat targets/vehicles are detected.",
        "<b>1-Click Master Demo Launcher (start_all.bat):</b> A single Windows batch script to launch the FastAPI backend server, Vite dashboard, and sample RTSP/video stream pipeline synchronously.",
    ]
    for item in p1_items:
        story.append(Paragraph(f"• {item}", bullet_style))

    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>Priority 2: Full System Polish & Edge Capabilities</b>", h2_style))
    p2_items = [
        "<b>Automated 15s MP4 Evidence Clip Generator:</b> Hook up the circular RAM buffer to automatically package 5s pre-alert + 10s post-alert video clips to disk/MinIO upon CRITICAL threat trigger.",
        "<b>Interactive Zone Drawing Tool in Dashboard:</b> Add an in-browser canvas tool allowing operators to click and draw custom polygon restricted zones directly on live video feeds.",
        "<b>Evidence Clip Playback in Events Tab:</b> Enable embedded video playback for historical events inside the Events Drilldown page.",
    ]
    for item in p2_items:
        story.append(Paragraph(f"• {item}", bullet_style))

    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>Priority 3: Presentation, Pitch Deck & Documentation</b>", h2_style))
    p3_items = [
        "<b>SIH PPT Pitch Deck (Sanjana):</b> Finalize 10-12 slide pitch deck emphasizing <i>'Explainable Multi-Camera Threat Fusion'</i> over raw detection.",
        "<b>Offline Edge Hardware Package:</b> Finalize standalone instructions for running on edge computing hardware (Jetson / mini PC) with zero cloud dependency.",
    ]
    for item in p3_items:
        story.append(Paragraph(f"• {item}", bullet_style))

    story.append(Spacer(1, 10))

    # Section 5: Team Responsibility & Action Plan
    story.append(Paragraph("5. Team Role Allocation & Next Steps", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0284C7"), spaceAfter=6))

    team_data = [
        [
            Paragraph("Member", table_header_style),
            Paragraph("Branch", table_header_style),
            Paragraph("Assigned Modules", table_header_style),
            Paragraph("Immediate Next Action", table_header_style),
        ],
        [
            Paragraph("<b>Pruthvik (Lead)</b>", table_cell_bold),
            Paragraph("<code>pruthvik</code>", table_cell_style),
            Paragraph("Threat Fusion, Context, Architecture, Integration", table_cell_style),
            Paragraph("Integrate Re-ID feature embeddings & build 1-click launcher.", table_cell_style),
        ],
        [
            Paragraph("<b>Shravani / Sravani</b>", table_cell_bold),
            Paragraph("<code>shravani</code>", table_cell_style),
            Paragraph("Detection & Specialist AI", table_cell_style),
            Paragraph("Complete conditional Face detection & ANPR OCR logic.", table_cell_style),
        ],
        [
            Paragraph("<b>Ujwal</b>", table_cell_bold),
            Paragraph("<code>ujwal</code>", table_cell_style),
            Paragraph("Video Pipeline & Edge Deployment", table_cell_style),
            Paragraph("Finalize circular RAM buffer MP4 clip generator.", table_cell_style),
        ],
        [
            Paragraph("<b>Nivish</b>", table_cell_bold),
            Paragraph("<code>nivish</code>", table_cell_style),
            Paragraph("Backend, Database & Storage", table_cell_style),
            Paragraph("Test local PostgreSQL/MinIO integration & API latency.", table_cell_style),
        ],
        [
            Paragraph("<b>Siri</b>", table_cell_bold),
            Paragraph("<code>siri-ui</code>", table_cell_style),
            Paragraph("Command Dashboard & UI/UX", table_cell_style),
            Paragraph("Add interactive polygon zone drawing & event clip modal.", table_cell_style),
        ],
        [
            Paragraph("<b>Sanjana</b>", table_cell_bold),
            Paragraph("<code>sanjana</code>", table_cell_style),
            Paragraph("Research, Documentation & Presentation", table_cell_style),
            Paragraph("Finalize SIH PPT presentation deck and demo script.", table_cell_style),
        ],
    ]

    t_team = Table(team_data, colWidths=[85, 60, 150, 209])
    t_team.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("PADDING", (0, 0), (-1, -1), 4),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(t_team)

    # Build Document
    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"Generated PDF successfully: {output_filename}")


if __name__ == "__main__":
    out_file = sys.argv[1] if len(sys.argv) > 1 else "IBVAP_Project_Status_Report.pdf"
    build_pdf_report(out_file)
