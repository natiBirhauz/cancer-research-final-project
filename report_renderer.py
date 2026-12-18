"""
report_renderer.py
------------------
Presentation & visual report rendering module for the Surprisal Analysis (SA) –
Minimal Exact Sign Signatures (ES) Discovery Platform.

Separated cleanly from the core algorithmic engine (pipeline_engine.py) so all
HTML/CSS/SVG generation lives in one focused module:
1. generate_es_bar_chart_svg()          – Stacked Direct (+)/Inverse (-) bar + cumulative coverage SVG chart
                                          (with B&W-safe diagonal hatching & collision-free top labels).
2. generate_conflict_free_heatmap_html() – Interactive Datasets x ES 1-to-1 allocation heatmap.
3. generate_html_summary_report()        – Standalone Analysis_Summary_Report.html deliverable.
"""

import html


def generate_es_bar_chart_svg(df_es, lang='en'):
    """
    Generates a clean, responsive SVG Bar + Cumulative Line chart for Optimal_ES_SetCover.
    Uses distinct luminance + subtle diagonal hatching on Inverse (-) bars for B&W print readability,
    and reserves top headroom so value labels never collide with bar tops.
    """
    if df_es is None or df_es.empty:
        return ""

    rows = df_es.to_dict('records')
    n = len(rows)
    chart_w = max(680, min(1150, 120 + n * 44))
    chart_h = 356
    pad_l, pad_r, pad_t, pad_b = 58, 58, 52, 78
    plot_w = chart_w - pad_l - pad_r
    plot_h = chart_h - pad_t - pad_b
    bar_area_h = plot_h - 14  # Dedicated headroom above max_g so top labels never touch bars

    max_g = max((int(r['New_Gs_Covered']) for r in rows), default=1)
    max_g = max(max_g, 1)

    if lang == 'he':
        title = "\u202Bחתימות ה-ES שנבחרו: וקטורי G שכוסו, אורך החתימה וכיסוי מצטבר (%)\u202C"
        leg_dir = "\u202Bהתאמה ישרה (+)\u202C"
        leg_inv = "\u202Bהתאמה הפוכה (-)\u202C"
        leg_cum = "\u202Bכיסוי מצטבר (%)\u202C"
        leg_len = "\u202BL = אורך החתימה\u202C"
    else:
        title = "Selected ES Signatures: G-Vectors Covered, Length & Cumulative Coverage (%)"
        leg_dir = "Direct Match (+)"
        leg_inv = "Inverse Match (-)"
        leg_cum = "Cumulative Coverage (%)"
        leg_len = "L = Signature Length"

    svg = [
        '<div style="overflow-x:auto; background:#FFFFFF; border:1px solid #CBD5E1; border-radius:8px; padding:12px; margin:10px 0;">',
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {chart_w} {chart_h}" width="100%" style="max-height:370px; font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;">',
        '<defs>'
        '<pattern id="es-inv-hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
        '<rect width="6" height="6" fill="#E11D48"/>'
        '<line x1="0" y1="0" x2="0" y2="6" stroke="#FFE4E6" stroke-width="2.0"/>'
        '</pattern>'
        '</defs>',
        f'<text x="{chart_w/2}" y="22" text-anchor="middle" font-size="13.5" font-weight="bold" fill="#0F172A">{html.escape(title)}</text>'
    ]

    # Subtle horizontal grid lines (no top border clutter)
    for i in range(5):
        frac = i / 4.0
        y = pad_t + plot_h - frac * bar_area_h
        g_val = int(round(frac * max_g))
        pct_val = int(round(frac * 100))
        svg.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{pad_l + plot_w}" y2="{y:.1f}" stroke="#E2E8F0" stroke-dasharray="3,3" stroke-width="1"/>')
        svg.append(f'<text x="{pad_l - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="10" fill="#334155">{g_val}</text>')
        svg.append(f'<text x="{pad_l + plot_w + 8}" y="{y + 4:.1f}" text-anchor="start" font-size="10" fill="#0369A1">{pct_val}%</text>')

    # Axes lines
    svg.append(f'<line x1="{pad_l}" y1="{pad_t + 14}" x2="{pad_l}" y2="{pad_t + plot_h}" stroke="#475569" stroke-width="1.3"/>')
    svg.append(f'<line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{pad_l + plot_w}" y2="{pad_t + plot_h}" stroke="#475569" stroke-width="1.3"/>')
    svg.append(f'<line x1="{pad_l + plot_w}" y1="{pad_t + 14}" x2="{pad_l + plot_w}" y2="{pad_t + plot_h}" stroke="#0369A1" stroke-width="1.3"/>')

    step_w = plot_w / max(n, 1)
    bar_w = max(10, min(28, step_w * 0.62))

    pts = []
    for idx, r in enumerate(rows):
        cx = pad_l + (idx + 0.5) * step_w
        d_cnt = int(r['Direct (+)'])
        i_cnt = int(r['Inverse (-)'])
        tot_cnt = d_cnt + i_cnt
        seq_len = int(r['Length'])
        cov_str = str(r['Coverage_%']).replace('%', '').strip()
        cov_pct = float(cov_str) if cov_str else 0.0

        h_tot = (tot_cnt / max_g) * bar_area_h
        h_d = (d_cnt / max_g) * bar_area_h
        h_i = (i_cnt / max_g) * bar_area_h

        y_d = pad_t + plot_h - h_d
        y_i = y_d - h_i

        es_lbl = html.escape(str(r['ES_ID']))
        seq_tip = html.escape(str(r['Exact_Sign_Sequence'])[:120])

        # Stacked bars: Direct (+) in deep navy, Inverse (-) in hatched rose (B&W-distinguishable)
        if d_cnt > 0:
            svg.append(f'<rect x="{cx - bar_w/2:.1f}" y="{y_d:.1f}" width="{bar_w:.1f}" height="{max(1.0, h_d):.1f}" fill="#1E3A8A" rx="2"><title>{es_lbl}: {d_cnt} Direct (+) | L={seq_len} | {seq_tip}</title></rect>')
        if i_cnt > 0:
            svg.append(f'<rect x="{cx - bar_w/2:.1f}" y="{y_i:.1f}" width="{bar_w:.1f}" height="{max(1.0, h_i):.1f}" fill="url(#es-inv-hatch)" stroke="#BE123C" stroke-width="0.6" rx="2"><title>{es_lbl}: {i_cnt} Inverse (-) | L={seq_len} | {seq_tip}</title></rect>')

        # Top value label cleanly above the bar (never overlaps bar top)
        top_y = pad_t + plot_h - h_tot - 6
        svg.append(f'<text x="{cx:.1f}" y="{top_y:.1f}" text-anchor="middle" font-size="9.5" font-weight="bold" fill="#0F172A">{tot_cnt}</text>')

        # X-axis ES_ID and Length badge
        svg.append(f'<text x="{cx:.1f}" y="{pad_t + plot_h + 15}" text-anchor="middle" font-size="9.5" font-weight="bold" fill="#0F172A">{es_lbl}</text>')
        svg.append(f'<text x="{cx:.1f}" y="{pad_t + plot_h + 28}" text-anchor="middle" font-size="8.5" fill="#475569">L={seq_len}</text>')

        # Cumulative coverage point
        cy_pct = pad_t + plot_h - (cov_pct / 100.0) * bar_area_h
        pts.append((cx, cy_pct, cov_pct, es_lbl))

    # Cumulative coverage polyline
    if len(pts) > 1:
        poly_str = " ".join(f"{x:.1f},{y:.1f}" for x, y, _, _ in pts)
        svg.append(f'<polyline fill="none" stroke="#0369A1" stroke-width="2.2" points="{poly_str}"/>')
    for x, y, pct, lbl in pts:
        svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="#FFFFFF" stroke="#0369A1" stroke-width="2"><title>{lbl}: {pct:.1f}% Cumulative Coverage</title></circle>')

    # Clean legend at bottom
    leg_y = chart_h - 14
    svg.append(f'<rect x="{pad_l}" y="{leg_y - 9}" width="11" height="11" fill="#1E3A8A" rx="2"/>')
    svg.append(f'<text x="{pad_l + 15}" y="{leg_y}" font-size="10" fill="#0F172A">{html.escape(leg_dir)}</text>')

    svg.append(f'<rect x="{pad_l + 145}" y="{leg_y - 9}" width="11" height="11" fill="url(#es-inv-hatch)" stroke="#BE123C" stroke-width="0.7" rx="2"/>')
    svg.append(f'<text x="{pad_l + 160}" y="{leg_y}" font-size="10" fill="#0F172A">{html.escape(leg_inv)}</text>')

    svg.append(f'<circle cx="{pad_l + 300}" cy="{leg_y - 4}" r="4" fill="#FFFFFF" stroke="#0369A1" stroke-width="2"/>')
    svg.append(f'<text x="{pad_l + 310}" y="{leg_y}" font-size="10" fill="#0369A1" font-weight="bold">{html.escape(leg_cum)}</text>')

    svg.append(f'<text x="{pad_l + 495}" y="{leg_y}" font-size="10" fill="#475569">{html.escape(leg_len)}</text>')

    svg.append('</svg></div>')
    return "\n".join(svg)


def generate_conflict_free_heatmap_html(df_mat, df_es, lang='en'):
    """
    Generates an interactive HTML Heatmap for ES_Conflict_Free_Matrix.
    Color-codes Direct (+) matches in Blue, Inverse (-) matches in Rose/Red, and empty cells in white.
    """
    if df_mat is None or df_mat.empty:
        return ""

    es_seq_map = {}
    if df_es is not None and not df_es.empty:
        for _, r in df_es.iterrows():
            es_seq_map[str(r['ES_ID'])] = f"L={r['Length']} | {r['Exact_Sign_Sequence']}"

    es_cols = [c for c in df_mat.columns if c.startswith('ES_')]
    title = (
        "ES_Conflict_Free_Matrix Heatmap (Datasets × Selected ES Signatures)"
        if lang == 'en'
        else "מפת חום (Heatmap) – מטריצת הקצאה נקייה מסתירות (דאטה-סטים × חתימות ES)"
    )
    sub = (
        "Blue = Direct Match (+)  |  Red = Inverse Match (-)  |  Hover over any cell to inspect the assigned G-vector & ES signature"
        if lang == 'en'
        else "כחול = התאמה ישרה (+)  |  אדום = התאמה הפוכה (-)  |  עבור עם העכבר על כל תא לצפייה בווקטור ה-G ובחתימת ה-ES"
    )

    hdr_dir = 'direction:rtl; text-align:right;' if lang == 'he' else 'direction:ltr; text-align:left;'
    html_parts = [
        '<div style="background:#FFFFFF; border:1px solid #CBD5E1; border-radius:8px; padding:12px; margin:10px 0;">',
        f'<div style="{hdr_dir} font-weight:bold; font-size:0.98rem; color:#0F172A; margin-bottom:4px;">{html.escape(title)}</div>',
        f'<div style="{hdr_dir} font-size:0.82rem; color:#475569; margin-bottom:10px;">{html.escape(sub)}</div>',
        '<div style="max-height:420px; overflow:auto; border:1px solid #E2E8F0; border-radius:6px;">',
        '<table style="border-collapse:collapse; width:100%; font-size:0.78rem; text-align:center;">',
        '<thead style="position:sticky; top:0; background:#F1F5F9; z-index:2;"><tr>',
        '<th style="padding:6px 10px; border:1px solid #CBD5E1; text-align:left; min-width:120px; background:#F1F5F9; color:#0F172A;">Dataset</th>'
    ]

    for col in es_cols:
        tip = html.escape(es_seq_map.get(col, col))
        html_parts.append(f'<th title="{tip}" style="padding:6px 6px; border:1px solid #CBD5E1; min-width:52px; cursor:help; background:#F1F5F9; color:#0F172A;">{html.escape(col)}</th>')
    html_parts.append('</tr></thead><tbody>')

    sample_col = 'Dataset' if 'Dataset' in df_mat.columns else df_mat.columns[0]
    for _, row in df_mat.iterrows():
        ds_name = str(row[sample_col])
        html_parts.append(f'<tr><td style="padding:5px 10px; border:1px solid #E2E8F0; text-align:left; font-weight:600; background:#F8FAFC; color:#0F172A; white-space:nowrap;">{html.escape(ds_name)}</td>')
        for col in es_cols:
            val = str(row.get(col, '')).strip()
            seq_info = es_seq_map.get(col, '')
            if '(+)' in val:
                bg, fg, fw = '#DBEAFE', '#1E3A8A', 'bold'
                tip = html.escape(f"Dataset: {ds_name} | {col} -> {val} [Direct +] | {seq_info}")
            elif '(-)' in val:
                bg, fg, fw = '#FFE4E6', '#9F1239', 'bold'
                tip = html.escape(f"Dataset: {ds_name} | {col} -> {val} [Inverse -] | {seq_info}")
            else:
                bg, fg, fw = '#FFFFFF', '#CBD5E1', 'normal'
                val = '·'
                tip = html.escape(f"Dataset: {ds_name} | {col}: Unassigned")
            html_parts.append(
                f'<td title="{tip}" style="padding:4px 5px; border:1px solid #E2E8F0; background:{bg}; color:{fg}; font-weight:{fw}; white-space:nowrap;">{html.escape(val)}</td>'
            )
        html_parts.append('</tr>')

    html_parts.append('</tbody></table></div></div>')
    return "\n".join(html_parts)


def generate_html_summary_report(output_path, summary, params, df_es, df_mat, df_dataset, df_anc=None):
    """
    Generates a standalone, comprehensive HTML report summarizing the run,
    execution parameters, metrics, visual charts, heatmap, and core tables.
    """
    bar_svg = generate_es_bar_chart_svg(df_es, lang='en')
    heatmap_html = generate_conflict_free_heatmap_html(df_mat, df_es, lang='en')

    def df_to_styled_html(df, max_rows=200):
        if df is None or df.empty:
            return "<p>No data available.</p>"
        return df.head(max_rows).to_html(index=False, border=0, classes="report-table")

    def _fmt_r2(val):
        return f"{val:.4f}" if val is not None else "N/A"

    def _fmt_pct(val):
        return f"{val}%" if val is not None else "N/A"

    min_tp = params.get('min_tail_pct', 0.5)
    max_tp = params.get('max_tail_pct', 20.0)
    param_mode = params.get('param_mode', 'Auto')
    len_mode = params.get('length_mode', param_mode)
    rec_mode = params.get('recurrence_mode', param_mode)
    alpha_l = params.get('alpha_length', params.get('alpha', 0.05))
    alpha_r = params.get('alpha_recurrence', params.get('alpha', 0.05))
    use_bonf = params.get('use_bonferroni', True)
    max_p_ds_val = summary.get('max_p_ds')
    bonf_val = summary.get('bonferroni_threshold')
    stat_note = summary.get('stat_note', '')
    p_ds_str = f"{max_p_ds_val:.5f}" if max_p_ds_val is not None else "N/A"
    bonf_str = f"{bonf_val:.2e}" if bonf_val is not None else "N/A"
    r_min_disp = summary.get('r_min_summary') or f"&ge; {params.get('min_g_recurrence', 2)}"

    if param_mode == "Auto":
        bonf_txt = "Bonf ON" if use_bonf else "Bonf OFF"
        mode_label = f"Auto Statistical (&alpha;<sub>L</sub>={alpha_l}, &alpha;<sub>r</sub>={alpha_r}, {bonf_txt})"
    elif param_mode == "Hybrid":
        mode_label = f"Hybrid (Length={len_mode}, Recurrence={rec_mode})"
    else:
        mode_label = "Manual (Custom Range)"

    stat_note_html = (
        f'<div style="background:#FEF3C7; border:1px solid #F59E0B; color:#92400E; padding:10px 14px; border-radius:6px; margin-bottom:16px; font-size:0.88rem;">'
        f'<strong>Statistical Notice:</strong> {html.escape(str(stat_note))}</div>'
        if stat_note else ""
    )
    ds_cov = summary.get('datasets_covered', 0)
    ds_tot = summary['total_samples']
    ds_cov_pct = summary.get('datasets_covered_pct', 0.0)

    # Only include Anchor Strategies benchmark section if multiple strategies were evaluated
    anc_section_html = ""
    if df_anc is not None and len(df_anc) > 1:
        anc_section_html = (
            "\n  <h2>6. Anchor Strategies Benchmark Overview</h2>\n"
            f"  <div class=\"table-wrap\">{df_to_styled_html(df_anc)}</div>"
        )

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Surprisal Analysis (SA) – Minimal ES Signatures Summary Report</title>
<style>
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    background: #F8FAFC;
    color: #0F172A;
    margin: 0;
    padding: 28px;
    line-height: 1.55;
  }}
  .container {{
    max-width: 1240px;
    margin: 0 auto;
    background: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 10px;
    padding: 28px;
    box-shadow: 0 4px 12px rgba(15, 23, 42, 0.05);
  }}
  h1 {{ margin: 0 0 6px 0; font-size: 1.65rem; color: #0F172A; }}
  h2 {{ margin-top: 28px; font-size: 1.2rem; border-bottom: 2px solid #0F172A; padding-bottom: 6px; color: #0F172A; }}
  .subtitle {{ color: #475569; font-size: 0.95rem; margin-bottom: 20px; }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(155px, 1fr));
    gap: 12px;
    margin: 16px 0 24px 0;
  }}
  .kpi-card {{
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 12px;
    background: #F8FAFC;
  }}
  .kpi-label {{ font-size: 0.75rem; text-transform: uppercase; color: #475569; font-weight: 700; }}
  .kpi-val {{ font-size: 1.45rem; font-weight: 800; color: #0F172A; margin-top: 4px; }}
  .params-box {{
    background: #F1F5F9;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 12px 16px;
    font-size: 0.88rem;
    margin-bottom: 18px;
  }}
  .table-wrap {{ overflow-x: auto; margin: 12px 0 24px 0; border: 1px solid #E2E8F0; border-radius: 6px; }}
  table.report-table {{ width: 100%; border-collapse: collapse; font-size: 0.83rem; text-align: left; }}
  table.report-table th {{ background: #F1F5F9; color: #0F172A; padding: 8px 10px; border-bottom: 2px solid #CBD5E1; white-space: nowrap; }}
  table.report-table td {{ padding: 7px 10px; border-bottom: 1px solid #E2E8F0; color: #1E293B; }}
  table.report-table tr:nth-child(even) {{ background: #F8FAFC; }}
</style>
</head>
<body>
<div class="container">
  <h1>Surprisal Analysis (SA) – Minimal Exact Sign Signatures (ES) Report</h1>
  <div class="subtitle">Automatic Geometric Elbow Tails &bull; Strict 1-to-1 Orthogonal Best-Fit Matching &bull; Representative-Only Coverage, Variance &amp; R²</div>

  <div class="params-box">
    <strong>Execution Parameters:</strong>
    Parameter Mode = <code>{mode_label}</code> &bull;
    Sequence Length = <code>{params['min_es_length']}&ndash;{params['max_es_length']}</code> &bull;
    Min Dataset Recurrence = <code>{html.escape(str(r_min_disp))}</code> &bull;
    max P<sub>ds</sub>(L<sub>min</sub>) = <code>{p_ds_str}</code> &bull;
    Threshold (&alpha;<sub>r</sub>/M) = <code>{bonf_str}</code> &bull;
    Tail Detection = <code>Geometric Elbow ({min_tp}%&ndash;{max_tp}%)</code> &bull;
    Representative Rule = <code>Best-Fit to ES (1:1 per Dataset)</code> &bull;
    Mining Mode = <code>{html.escape(str(summary.get('mining_mode', 'Standard')))}</code> &bull;
    Runtime = <code>{summary['duration_sec']}s</code>
  </div>
  {stat_note_html}

  <h2>1. Executive Summary Metrics (Representative G-Vectors Only)</h2>
  <div class="kpi-grid">
    <div class="kpi-card"><div class="kpi-label">Datasets Covered</div><div class="kpi-val">{ds_cov}/{ds_tot} ({ds_cov_pct}%)</div></div>
    <div class="kpi-card"><div class="kpi-label">Total G-Vectors</div><div class="kpi-val">{summary['total_g']:,}</div></div>
    <div class="kpi-card"><div class="kpi-label">Unique Genes/Proteins</div><div class="kpi-val">{summary.get('total_unique_features', 0):,}</div></div>
    <div class="kpi-card"><div class="kpi-label">Shared Across Datasets</div><div class="kpi-val">{summary.get('shared_all_datasets', 0):,}</div></div>
    <div class="kpi-card"><div class="kpi-label">Minimal ES Signatures</div><div class="kpi-val">{summary['es_count']}</div></div>
    <div class="kpi-card"><div class="kpi-label">Representative G Coverage</div><div class="kpi-val">{summary['coverage_pct']}%</div></div>
    <div class="kpi-card"><div class="kpi-label">Explained Variance</div><div class="kpi-val">{summary['variance_explained_pct']}%</div></div>
    <div class="kpi-card"><div class="kpi-label">Mean Optimal R²</div><div class="kpi-val">{_fmt_r2(summary['avg_r2_optimal'])}</div></div>
    <div class="kpi-card"><div class="kpi-label">Compression Loss (ΔR²)</div><div class="kpi-val">{_fmt_r2(summary['avg_delta_r2'])}</div></div>
    <div class="kpi-card"><div class="kpi-label">High Fidelity Rate</div><div class="kpi-val">{_fmt_pct(summary['high_fidelity_pct'])}</div></div>
  </div>

  <h2>2. Visual Overview: Selected ES Signatures &amp; Cumulative Coverage</h2>
  {bar_svg}

  <h2>3. Conflict-Free Allocation Heatmap (Datasets &times; ES Signatures)</h2>
  {heatmap_html}

  <h2>4. Optimal ES Set Cover Table (Optimal_ES_SetCover)</h2>
  <div class="table-wrap">{df_to_styled_html(df_es)}</div>

  <h2>5. Unified Per-Dataset Coverage &amp; R² Fidelity (Per_Dataset_Coverage_and_R2)</h2>
  <div class="table-wrap">{df_to_styled_html(df_dataset)}</div>{anc_section_html}
</div>
</body>
</html>"""

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_doc)
    return output_path
