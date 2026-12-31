"""Zero-dependency deterministic PDF 1.4 generator for FlexiCredit Explainable Reports."""
from typing import Any, Dict, List


def _escape_pdf_text(text: str) -> str:
    safe = text.encode("latin-1", "replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _wrap_line(line: str, width: int = 88) -> List[str]:
    if len(line) <= width:
        return [line]
    words = line.split(" ")
    out: List[str] = []
    cur = ""
    for w in words:
        if not cur:
            cur = w
        elif len(cur) + 1 + len(w) <= width:
            cur += " " + w
        else:
            out.append(cur)
            cur = w
    if cur:
        out.append(cur)
    return out


def render_report_pdf(report: Dict[str, Any]) -> bytes:
    """Render a deterministic, self-contained PDF 1.4 document from a report payload."""
    cmp_data = report.get("fixed_vs_variable_comparison", {})
    ids = report.get("source_identifiers", {})
    expl = report.get("explainability", {})
    cur = report.get("currency", "INR")

    raw_lines: List[str] = [
        "CREDORA FlexiCredit - Explainable Affordability & Income Comparison Report",
        "=" * 76,
        f"Generated (UTC): {report.get('generated_at_utc')} | Timezone: {report.get('business_timezone')}",
        f"Applicant Ref: {report.get('applicant_reference')} | Segment: {report.get('applicant_segment')}",
        f"Data Label: {report.get('synthetic_label')}",
        f"Affordability ID: {ids.get('affordability_assessment_id')} | Policy: {ids.get('affordability_policy_version')}",
        f"Simulation ID: {ids.get('simulation_run_id')} | Engine: {ids.get('simulation_engine_version')}",
        "",
        "1. AFFORDABILITY CLASSIFICATION & CAPACITY",
        f"Classification: {expl.get('classification')}",
        f"Proposed EMI: {cur} {cmp_data.get('proposed_emi')}",
        f"Max Sustainable EMI (Expected): {cur} {cmp_data.get('max_sustainable_emi_expected')}",
        f"Max Sustainable EMI (Stress): {cur} {cmp_data.get('max_sustainable_emi_stress')}",
        f"Explanation: {expl.get('classification_explanation')}",
        "",
        "2. FIXED-INCOME BASELINE VS VARIABLE-INCOME COMPARISON",
        f"Fixed Baseline Monthly: {cur} {cmp_data.get('fixed_baseline_monthly')} ({cmp_data.get('fixed_baseline_method')})",
        f"Observed Variable Net Settled: {cur} {cmp_data.get('observed_variable_net_settled')}",
        f"Optimistic Monthly Income: {cur} {cmp_data.get('optimistic_monthly_income')}",
        f"Expected Monthly Income: {cur} {cmp_data.get('expected_monthly_income')}",
        f"Stress Monthly Income: {cur} {cmp_data.get('stress_monthly_income')}",
        "",
        "3. EXPENSES, OBLIGATIONS, LIQUIDITY & RESIDUAL INCOME",
        f"Essential Monthly Expenses: {cur} {cmp_data.get('essential_monthly_expenses')}",
        f"Discretionary Monthly Expenses: {cur} {cmp_data.get('discretionary_monthly_expenses')}",
        f"Existing Monthly Obligations: {cur} {cmp_data.get('existing_monthly_obligations')}",
        f"Eligible Liquid Reserves: {cur} {cmp_data.get('eligible_liquid_reserves')} (Min Required: {cur} {cmp_data.get('required_minimum_liquidity_reserve')})",
        f"Expected Residual Income: {cur} {cmp_data.get('expected_residual_income')}",
        f"Stress Residual Income: {cur} {cmp_data.get('stress_residual_income')}",
        "",
        "4. KEY DRIVERS & LIMITATIONS",
    ]
    for d in expl.get("positive_drivers", []):
        raw_lines.append(f"+ {d}")
    for d in expl.get("negative_drivers", []):
        raw_lines.append(f"- {d}")
    raw_lines.append("")
    raw_lines.append("5. METHODOLOGY & NON-GUARANTEE STATEMENT")
    raw_lines.append(str(report.get("methodology_summary", "")))
    for lim in report.get("limitations", []):
        raw_lines.append(f"* {lim}")

    lines: List[str] = []
    for ln in raw_lines:
        lines.extend(_wrap_line(ln, 88))

    # Paginate at 48 lines per page
    pages_lines = [lines[i : i + 48] for i in range(0, max(1, len(lines)), 48)]
    objects: List[bytes] = []

    # 1: Catalog, 2: Pages, 3: Font
    objects.append(b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n")
    page_obj_nums = [4 + i * 2 for i in range(len(pages_lines))]
    kids = " ".join(f"{n} 0 R" for n in page_obj_nums)
    objects.append(f"2 0 obj << /Type /Pages /Kids [{kids}] /Count {len(page_obj_nums)} >> endobj\n".encode("ascii"))
    objects.append(b"3 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n")

    for idx, plines in enumerate(pages_lines):
        page_num = 4 + idx * 2
        content_num = page_num + 1
        stream_cmds = ["BT", "/F1 9 Tf", "45 755 Td", "13 TL"]
        for pl in plines:
            stream_cmds.append(f"({_escape_pdf_text(pl)}) Tj T*")
        stream_cmds.append("ET")
        stream_bytes = "\n".join(stream_cmds).encode("latin-1")
        objects.append(
            f"{page_num} 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_num} 0 R >> endobj\n".encode("ascii")
        )
        objects.append(
            f"{content_num} 0 obj << /Length {len(stream_bytes)} >> stream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream endobj\n"
        )

    header = b"%PDF-1.4\n"
    offsets: List[int] = []
    body = bytearray()
    pos = len(header)
    for obj in objects:
        offsets.append(pos)
        body.extend(obj)
        pos += len(obj)

    xref_pos = len(header) + len(body)
    xref = [f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii")]
    for off in offsets:
        xref.append(f"{off:010d} 00000 n \n".encode("ascii"))
    trailer = (
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_pos}\n%%EOF\n"
    ).encode("ascii")

    return header + bytes(body) + b"".join(xref) + trailer
