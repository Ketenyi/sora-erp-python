"""Build customer-facing Velldot implementation and go-to-market resources."""

from __future__ import annotations

import html
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from apps.core.velldot_docs import (  # noqa: E402
    IMPLEMENTATION_PHASES,
    MARKETING_PLAYBOOK,
    MODULE_MANUALS,
    PRICING_GUIDE,
    PRODUCT_SETTINGS,
    SALES_PLAYBOOK,
)


OUTPUT = ROOT / "static" / "docs" / "velldot"


def _pdf_styles():
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="VelldotTitle",
            parent=styles["Title"],
            fontName="Helvetica-Bold",
            fontSize=25,
            leading=31,
            textColor=colors.HexColor("#10243d"),
            alignment=TA_CENTER,
            spaceAfter=18,
        )
    )
    styles.add(
        ParagraphStyle(
            name="VelldotSubtitle",
            parent=styles["Normal"],
            fontSize=11,
            leading=17,
            textColor=colors.HexColor("#516176"),
            alignment=TA_CENTER,
            spaceAfter=24,
        )
    )
    styles.add(
        ParagraphStyle(
            name="VelldotH1",
            parent=styles["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=16,
            leading=21,
            textColor=colors.HexColor("#126ef5"),
            spaceBefore=12,
            spaceAfter=8,
            keepWithNext=True,
        )
    )
    styles.add(
        ParagraphStyle(
            name="VelldotH2",
            parent=styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=15,
            textColor=colors.HexColor("#10243d"),
            spaceBefore=9,
            spaceAfter=5,
            keepWithNext=True,
        )
    )
    styles.add(
        ParagraphStyle(
            name="VelldotBody",
            parent=styles["BodyText"],
            fontSize=9,
            leading=13,
            textColor=colors.HexColor("#26364b"),
            spaceAfter=6,
        )
    )
    styles.add(
        ParagraphStyle(
            name="VelldotSmall",
            parent=styles["BodyText"],
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#526176"),
            spaceAfter=4,
        )
    )
    return styles, A4


def _paragraph(text, style):
    from reportlab.platypus import Paragraph

    return Paragraph(html.escape(str(text)), style)


def _bullet_list(items, style):
    from reportlab.lib import colors
    from reportlab.platypus import ListFlowable, ListItem

    return ListFlowable(
        [ListItem(_paragraph(item, style), bulletColor=colors.HexColor("#126ef5")) for item in items],
        bulletType="bullet",
        leftIndent=17,
        bulletFontName="Helvetica",
        bulletFontSize=7,
        spaceAfter=8,
    )


def _footer(canvas, doc):
    from reportlab.lib import colors

    canvas.saveState()
    width, _height = doc.pagesize
    canvas.setStrokeColor(colors.HexColor("#e2e8f0"))
    canvas.line(42, 35, width - 42, 35)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#64748b"))
    canvas.drawString(42, 22, "Velldot ERP | Customer implementation resources")
    canvas.drawRightString(width - 42, 22, f"Page {doc.page}")
    canvas.restoreState()


def build_pdf(filename, title, subtitle, sections):
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        BaseDocTemplate,
        Frame,
        PageTemplate,
        PageBreak,
        Spacer,
    )

    styles, pagesize = _pdf_styles()
    doc = BaseDocTemplate(
        str(OUTPUT / filename),
        pagesize=pagesize,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=17 * mm,
        title=title,
        author="Velldot ERP",
        subject=subtitle,
    )
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="body")
    doc.addPageTemplates([PageTemplate(id="main", frames=frame, onPage=_footer)])
    story = [
        Spacer(1, 30 * mm),
        _paragraph(title, styles["VelldotTitle"]),
        _paragraph(subtitle, styles["VelldotSubtitle"]),
        _paragraph(
            "Prepared for workspace owners, implementation teams and module leads. "
            "Confirm current edition, enabled modules and customer agreement before use.",
            styles["VelldotBody"],
        ),
        PageBreak(),
    ]
    for heading, blocks in sections:
        story.append(_paragraph(heading, styles["VelldotH1"]))
        for label, value in blocks:
            if label == "body":
                story.append(_paragraph(value, styles["VelldotBody"]))
            elif label == "bullets":
                story.append(_bullet_list(value, styles["VelldotBody"]))
            elif label == "small":
                story.append(_paragraph(value, styles["VelldotSmall"]))
            else:
                story.append(_paragraph(label, styles["VelldotH2"]))
                if isinstance(value, list):
                    story.append(_bullet_list(value, styles["VelldotBody"]))
                else:
                    story.append(_paragraph(value, styles["VelldotBody"]))
        story.append(Spacer(1, 5 * mm))
    doc.build(story)


def _module_sections(manual):
    return [
        (manual["name"], [("body", manual["purpose"]), ("small", f"Typical roles: {manual['roles']}")]),
        ("Prerequisites and ownership", [("bullets", manual["prerequisites"])]),
        ("Configuration procedure", [("bullets", manual["configure"])]),
        ("Operating workflow", [("bullets", manual["workflow"])]),
        ("Controls and review", [("bullets", manual["controls"])]),
        ("Troubleshooting", [("bullets", manual["troubleshooting"])]),
        ("Acceptance tests", [("bullets", manual["acceptance"])]),
    ]


def build_pdfs():
    implementation_sections = []
    for phase in IMPLEMENTATION_PHASES:
        implementation_sections.append(
            (
                phase["title"],
                [
                    ("body", phase["outcome"]),
                    ("small", f"Accountable owner: {phase['owner']}"),
                    ("Procedure", phase["steps"]),
                    ("Exit criteria", phase["exit"]),
                ],
            )
        )
    implementation_sections.extend(
        [
            (
                item["scope"],
                [
                    ("small", f"Owner: {item['owner']}"),
                    ("Procedure", item["procedure"]),
                    ("Control", item["control"]),
                ],
            )
            for item in PRODUCT_SETTINGS
        ]
    )
    build_pdf(
        "Velldot-Implementation-Guide.pdf",
        "Velldot Implementation Guide",
        "A phased, owner-led route from discovery to supported go-live",
        implementation_sections,
    )

    manual_sections = []
    for manual in MODULE_MANUALS:
        manual_sections.extend(_module_sections(manual))
    build_pdf(
        "Velldot-Module-Operations-Manual.pdf",
        "Velldot Module Operations Manual",
        "Configuration procedures, operating workflows, controls and acceptance tests",
        manual_sections,
    )

    sales_sections = [
        ("Sales playbook", [("bullets", SALES_PLAYBOOK)]),
        ("Marketing campaign playbook", [(item["title"], item["detail"]) for item in MARKETING_PLAYBOOK]),
    ]
    build_pdf(
        "Velldot-Sales-and-Marketing-Playbook.pdf",
        "Velldot Sales and Marketing Playbook",
        "Discovery, qualification, demonstration, proposals and measurable campaigns",
        sales_sections,
    )
    build_pdf(
        "Velldot-Pricing-Guide.pdf",
        "Velldot Edition Pricing Guide",
        "How to explain edition pricing, active users, billing cycles and commercial scope",
        [("Pricing policy", [("bullets", PRICING_GUIDE)])],
    )
    brochure_sections = [
        (
            "A connected business workspace",
            [
                (
                    "body",
                    "Velldot is a modular ERP by Overdott. Organizations choose an edition, "
                    "manage their own licensed modules and users, and operate in a workspace "
                    "that is scoped to their tenant.",
                ),
                ("Capabilities", [manual["name"] + ": " + manual["purpose"] for manual in MODULE_MANUALS]),
            ],
        ),
        (
            "A practical path to value",
            [
                ("body", "Start with an agreed outcome, configure only the licensed modules, validate real workflows, train role-based users and measure adoption."),
                ("body", "Edition pricing is displayed per active workspace user and billing period. Review the live edition page and customer agreement for current amounts and terms."),
            ],
        ),
        (
            "Talk to Overdott",
            [
                ("body", "Bring your process map, user estimate, required modules, data sources and desired launch date to a Velldot discovery meeting."),
                ("small", "Custom domains require an active paid subscription. Trials use the main Velldot platform address."),
            ],
        ),
    ]
    build_pdf(
        "Velldot-Product-Brochure.pdf",
        "Velldot ERP",
        "Modular business operations, configured around your organization",
        brochure_sections,
    )


def _style_sheet(ws, widths):
    from openpyxl.styles import Alignment, Font, PatternFill

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for index, width in enumerate(widths, start=1):
        ws.column_dimensions[chr(64 + index)].width = width
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="12304A")
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 30
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)


def build_workbook():
    from openpyxl import Workbook
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = Workbook()
    readme = wb.active
    readme.title = "Start Here"
    for row in [
        ["Velldot Implementation Workbook", "Instructions"],
        ["Purpose", "Use this workbook to assign owners, track readiness, record evidence and approve launch."],
        ["How to use", "Replace role labels with named owners. Add dates and evidence links. Keep one row per deliverable."],
        ["Status values", "Not started; In progress; Blocked; Ready for review; Accepted"],
        ["Tenant address", "Use the deployment's main Velldot platform address during a trial. A tenant slug is not a subdomain."],
        ["Custom domains", "Custom-domain claim and activation require an active paid subscription and successful DNS verification."],
        ["Pricing", "Public prices are editions only. Verify the live edition page and agreement; module cards describe capabilities, not prices."],
    ]:
        readme.append(row)
    _style_sheet(readme, [26, 115])

    workplan = wb.create_sheet("Implementation Plan")
    workplan.append(["Phase", "Task", "Accountable owner", "Contributor", "Depends on", "Target date", "Status", "Evidence / notes"])
    for phase in IMPLEMENTATION_PHASES:
        for index, task in enumerate(phase["steps"]):
            workplan.append(
                [
                    phase["title"],
                    task,
                    phase["owner"] if index == 0 else "",
                    "",
                    phase["steps"][index - 1] if index else "",
                    "",
                    "Not started",
                    "",
                ]
            )
        for criterion in phase["exit"]:
            workplan.append([phase["title"], "Acceptance: " + criterion, phase["owner"], "", "", "", "Not started", ""])
    _style_sheet(workplan, [28, 78, 32, 28, 55, 16, 20, 55])
    status = DataValidation(
        type="list",
        formula1='"Not started,In progress,Blocked,Ready for review,Accepted"',
        allow_blank=False,
    )
    workplan.add_data_validation(status)
    status.add(f"G2:G{workplan.max_row}")

    modules = wb.create_sheet("Module Readiness")
    modules.append(["Module", "Purpose", "Role owner", "Prerequisite / configuration / workflow / control", "Owner", "Status", "Evidence / sign-off"])
    for manual in MODULE_MANUALS:
        for category in ("prerequisites", "configure", "workflow", "controls", "troubleshooting", "acceptance"):
            for step in manual[category]:
                modules.append(
                    [
                        manual["name"],
                        manual["purpose"],
                        manual["roles"],
                        f"{category.title()}: {step}",
                        "",
                        "Not started",
                        "",
                    ]
                )
    _style_sheet(modules, [25, 55, 52, 100, 28, 20, 50])
    module_status = DataValidation(
        type="list",
        formula1='"Not started,In progress,Blocked,Ready for review,Accepted"',
        allow_blank=False,
    )
    modules.add_data_validation(module_status)
    module_status.add(f"F2:F{modules.max_row}")

    migration = wb.create_sheet("Data Migration")
    migration.append(["Data set", "Source owner", "Source system", "Unique key", "Transformation / mapping", "Record count", "Control total", "Sample checked", "Rejected rows", "Business approval"])
    for row in [
        ["Customers / suppliers", "", "", "", "", "", "", "", "", ""],
        ["Employees / HR reference data", "", "", "", "", "", "", "", "", ""],
        ["Products / stock balances", "", "", "", "", "", "", "", "", ""],
        ["Accounts / opening balances", "", "", "", "", "", "", "", "", ""],
        ["Projects / active work", "", "", "", "", "", "", "", "", ""],
        ["Other approved data", "", "", "", "", "", "", "", "", ""],
    ]:
        migration.append(row)
    _style_sheet(migration, [28, 28, 28, 25, 55, 18, 25, 18, 18, 30])

    testing = wb.create_sheet("UAT Scenarios")
    testing.append(["ID", "Module", "Scenario", "Role / user", "Expected result", "Actual result", "Evidence", "Severity", "Retest", "Approver"])
    for manual in MODULE_MANUALS:
        for index, scenario in enumerate(manual["acceptance"], start=1):
            testing.append([f"{manual['name'][:3].upper()}-{index:02}", manual["name"], scenario, "", "", "", "", "", "", ""])
    _style_sheet(testing, [14, 25, 75, 28, 60, 60, 40, 16, 16, 28])

    readiness = wb.create_sheet("Go-Live Checklist")
    readiness.append(["Area", "Check", "Owner", "Status", "Evidence", "Decision / date"])
    rows = [
        ("Scope", "Signed module scope and success measures are approved."),
        ("Workspace", "Owner sign-in, tenant membership and module entitlements are verified."),
        ("Security", "Least-privilege roles, MFA/recovery and leaver process are tested."),
        ("Data", "Import totals, record counts and source-owner approval are reconciled."),
        ("Operations", "Module owners accepted UAT and critical defects are closed."),
        ("Integrations", "Consent, scopes, monitoring and revocation owner are documented."),
        ("Billing", "Edition, active-user count, term, currency, taxes and payment status are confirmed."),
        ("Continuity", "Backup, restoration, service support and incident contacts are verified."),
        ("Launch", "Cutover and rollback decision-makers, communications and hypercare are assigned."),
    ]
    for area, check in rows:
        readiness.append([area, check, "", "Not started", "", ""])
    _style_sheet(readiness, [24, 82, 30, 20, 55, 25])
    wb.save(OUTPUT / "Velldot-Implementation-Workbook.xlsx")


def _xml(tag, attrs=None, text=None):
    element = ET.Element(tag, attrs or {})
    if text is not None:
        element.text = text
    return element


def _slide_text_box(sp_tree, shape_id, name, x, y, width, height, text, *, title=False, bullet=False):
    ns = {
        "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
        "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    }
    p = ns["p"]
    a = ns["a"]
    shape = ET.SubElement(sp_tree, f"{{{p}}}sp")
    nv = ET.SubElement(shape, f"{{{p}}}nvSpPr")
    ET.SubElement(nv, f"{{{p}}}cNvPr", {"id": str(shape_id), "name": name})
    ET.SubElement(nv, f"{{{p}}}cNvSpPr", {"txBox": "1"})
    ET.SubElement(nv, f"{{{p}}}nvPr")
    props = ET.SubElement(shape, f"{{{p}}}spPr")
    xfrm = ET.SubElement(props, f"{{{a}}}xfrm")
    ET.SubElement(xfrm, f"{{{a}}}off", {"x": str(x), "y": str(y)})
    ET.SubElement(xfrm, f"{{{a}}}ext", {"cx": str(width), "cy": str(height)})
    ET.SubElement(props, f"{{{a}}}prstGeom", {"prst": "rect"}).append(ET.Element(f"{{{a}}}avLst"))
    tx_body = ET.SubElement(shape, f"{{{p}}}txBody")
    ET.SubElement(tx_body, f"{{{a}}}bodyPr", {"wrap": "square", "anchor": "ctr" if title else "t"})
    ET.SubElement(tx_body, f"{{{a}}}lstStyle")
    items = text if isinstance(text, list) else [text]
    for item in items:
        para = ET.SubElement(tx_body, f"{{{a}}}p")
        if bullet:
            ppr = ET.SubElement(para, f"{{{a}}}pPr")
            ET.SubElement(ppr, f"{{{a}}}buChar", {"char": "•"})
        run = ET.SubElement(para, f"{{{a}}}r")
        rpr = {
            "lang": "en-US",
            "sz": "2800" if title else "1500",
            "b": "1" if title else "0",
        }
        rpr_el = ET.SubElement(run, f"{{{a}}}rPr", rpr)
        fill = ET.SubElement(rpr_el, f"{{{a}}}solidFill")
        ET.SubElement(fill, f"{{{a}}}srgbClr", {"val": "10243D" if title else "26364B"})
        ET.SubElement(run, f"{{{a}}}t").text = str(item)
        ET.SubElement(para, f"{{{a}}}endParaRPr", {"lang": "en-US", "sz": rpr["sz"]})


def _slide_xml(title, bullets):
    p = "http://schemas.openxmlformats.org/presentationml/2006/main"
    a = "http://schemas.openxmlformats.org/drawingml/2006/main"
    ET.register_namespace("p", p)
    ET.register_namespace("a", a)
    root = ET.Element(f"{{{p}}}sld", {"showMasterSp": "0"})
    c_sld = ET.SubElement(root, f"{{{p}}}cSld")
    tree = ET.SubElement(c_sld, f"{{{p}}}spTree")
    nv = ET.SubElement(tree, f"{{{p}}}nvGrpSpPr")
    ET.SubElement(nv, f"{{{p}}}cNvPr", {"id": "1", "name": ""})
    ET.SubElement(nv, f"{{{p}}}cNvGrpSpPr")
    ET.SubElement(nv, f"{{{p}}}nvPr")
    ET.SubElement(tree, f"{{{p}}}grpSpPr")
    _slide_text_box(tree, 2, "Slide title", 650000, 500000, 10900000, 1000000, title, title=True)
    _slide_text_box(tree, 3, "Slide content", 900000, 1900000, 10800000, 4800000, bullets, bullet=True)
    ET.SubElement(root, f"{{{p}}}clrMapOvr").append(ET.Element(f"{{{a}}}masterClrMapping"))
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def build_presentation():
    content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>
<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>
<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>
<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>
{slides}
</Types>"""
    relationship_template = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{items}</Relationships>"""
    slides = [
        ("Velldot ERP", ["A modular business workspace by Overdott", "Choose an edition. Enable relevant modules. Work in your organization's tenant.", "Discovery | implementation | operations"]),
        ("One workspace, defined by your scope", ["Separate tenant data and memberships", "Module access reflects licensed entitlements", "Workspace owners manage users and commercial settings", "Module leads configure only their assigned capabilities"]),
        ("Capabilities across the product", [f"{manual['name']}: {manual['purpose']}" for manual in MODULE_MANUALS]),
        ("A practical implementation path", [phase["title"] + ": " + phase["outcome"] for phase in IMPLEMENTATION_PHASES]),
        ("Configure, validate, then launch", ["Name owners before configuration", "Clean and reconcile source data", "Test allowed and denied role scenarios", "Train by role and obtain business sign-off", "Monitor adoption, errors and operational controls"]),
        ("Edition-led commercial proposal", ["Compare edition prices on the current Velldot pricing page", "Confirm active-user estimate and billing cycle", "State included modules, taxes, onboarding and exclusions", "Do not quote standalone module rates from feature cards"]),
        ("Measured marketing", ["Define one audience and one primary action", "Use approved product facts, artwork and accessible links", "Set campaign owner, dates, tracking and success threshold", "Review qualified enquiries and conversions; retire expired content"]),
        ("Start with a discovery workshop", ["Map outcomes, users, current systems and data", "Select modules for the first launch", "Agree success measures and accountable owners", "Request a scoped Velldot demonstration from Overdott"]),
    ]
    files = {}
    slide_overrides = "\n".join(
        f'<Override PartName="/ppt/slides/slide{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        for i in range(1, len(slides) + 1)
    )
    files["[Content_Types].xml"] = content_types.format(slides=slide_overrides).encode()
    root_rels = relationship_template.format(
        items='<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>'
    )
    files["_rels/.rels"] = root_rels.encode()
    slide_ids = "".join(
        f'<p:sldId id="{255+i}" r:id="rId{i+1}"/>' for i in range(len(slides))
    )
    files["ppt/presentation.xml"] = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>
<p:sldIdLst>{slide_ids}</p:sldIdLst><p:sldSz cx="12192000" cy="6858000" type="wide"/>
<p:notesSz cx="6858000" cy="9144000"/><p:defaultTextStyle/></p:presentation>""".encode()
    presentation_rels = [
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>'
    ] + [
        f'<Relationship Id="rId{i+2}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{i+1}.xml"/>'
        for i in range(len(slides))
    ]
    files["ppt/_rels/presentation.xml.rels"] = relationship_template.format(items="".join(presentation_rels)).encode()
    files["ppt/slideMasters/slideMaster1.xml"] = b"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/></p:spTree></p:cSld>
<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>
<p:sldLayoutIdLst><p:sldLayoutId id="1" r:id="rId1"/></p:sldLayoutIdLst><p:txStyles><p:titleStyle/><p:bodyStyle/><p:otherStyle/></p:txStyles></p:sldMaster>"""
    files["ppt/slideMasters/_rels/slideMaster1.xml.rels"] = relationship_template.format(
        items='<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>'
    ).encode()
    files["ppt/slideLayouts/slideLayout1.xml"] = b"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1">
<p:cSld name="Blank"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/></p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>"""
    files["ppt/slideLayouts/_rels/slideLayout1.xml.rels"] = relationship_template.format(
        items='<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>'
    ).encode()
    files["ppt/theme/theme1.xml"] = b"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="Velldot">
<a:themeElements><a:clrScheme name="Velldot"><a:dk1><a:srgbClr val="10243D"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1><a:dk2><a:srgbClr val="26364B"/></a:dk2><a:lt2><a:srgbClr val="F6F9FC"/></a:lt2><a:accent1><a:srgbClr val="126EF5"/></a:accent1><a:accent2><a:srgbClr val="35B779"/></a:accent2><a:accent3><a:srgbClr val="64748B"/></a:accent3><a:accent4><a:srgbClr val="2F8CFF"/></a:accent4><a:accent5><a:srgbClr val="1E3A5F"/></a:accent5><a:accent6><a:srgbClr val="94A3B8"/></a:accent6><a:hlink><a:srgbClr val="126EF5"/></a:hlink><a:folHlink><a:srgbClr val="64748B"/></a:folHlink></a:clrScheme>
<a:fontScheme name="Velldot"><a:majorFont><a:latin typeface="Aptos Display"/></a:majorFont><a:minorFont><a:latin typeface="Aptos"/></a:minorFont></a:fontScheme><a:fmtScheme name="Velldot"><a:fillStyleLst/><a:lnStyleLst/><a:effectStyleLst/><a:bgFillStyleLst/></a:fmtScheme></a:themeElements></a:theme>"""
    for index, (title, bullets) in enumerate(slides, start=1):
        files[f"ppt/slides/slide{index}.xml"] = _slide_xml(title, bullets)
        files[f"ppt/slides/_rels/slide{index}.xml.rels"] = relationship_template.format(
            items='<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        ).encode()
    with zipfile.ZipFile(OUTPUT / "Velldot-Sales-Deck.pptx", "w", zipfile.ZIP_DEFLATED) as archive:
        for filename, payload in files.items():
            archive.writestr(filename, payload)


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    build_pdfs()
    build_workbook()
    build_presentation()
    print(f"Built Velldot documentation resources in {OUTPUT}")


if __name__ == "__main__":
    main()
