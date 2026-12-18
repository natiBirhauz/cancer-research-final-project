"""
web_gui.py
----------
Browser-based Web GUI for the Surprisal Analysis (SA) – Minimal Exact Sign
Signatures (ES) Discovery Platform.

Key Features:
- General SA Platform framing (supports any collection of Surprisal Analysis
  datasets sharing common proteins or genes).
- Full Bilingual Support (English default, switchable to Hebrew / עברית).
- 2-Step Guided Workflow:
  Step 1: Platform Overview, Visual SA -> ES Illustration, User Guide & Templates,
          followed by a "Start Analysis" button at the bottom.
  Step 2: Data Upload -> Automatic Pre-Flight Dataset Check (counts of datasets,
          G-vectors, total & shared genes/proteins, and runtime estimate) ->
          Execution Parameters (supporting up to 50,000+ genes & sequence lengths 1,000+) ->
          Greedy Set Cover Analysis -> Interactive Visual Charts, Conflict-Free Heatmap,
          HTML Summary Report & Streamlined Excel Deliverables.
- Hover Information Tooltips (ⓘ) on all Execution Parameters, Summary Metrics,
  and Output Deliverables.
"""

import os
import time
import html
import gradio as gr
import pandas as pd

try:
    import spaces
    _hf_gpu_decorator = spaces.GPU(duration=120) if os.environ.get("SPACE_ID") else (lambda fn: fn)
except Exception:
    _hf_gpu_decorator = lambda fn: fn

from pipeline_engine import (
    inspect_user_data,
    run_user_pipeline,
    generate_es_bar_chart_svg,
    generate_conflict_free_heatmap_html,
)

TEMPLATE_FILE = "Sample_Input_Template.xlsx"
if not os.path.exists(TEMPLATE_FILE):
    TEMPLATE_FILE = os.path.join("Docs", "Sample_Input_Template.xlsx")

DICT_FILE = os.path.join("Docs", "Deliverables_Data_Dictionary.xlsx")
if not os.path.exists(DICT_FILE):
    DICT_FILE = os.path.join("Docs", "Demo_Deliverables", "Deliverables_Data_Dictionary.xlsx")

HEAD_SCRIPT = """
<script>
    if (window.location.search.indexOf('__theme=light') === -1) {
        const url = new URL(window.location);
        url.searchParams.set('__theme', 'light');
        window.location.replace(url.href);
    }
    document.documentElement.classList.remove('dark');
    document.documentElement.classList.add('light');
    if (document.body) {
        document.body.classList.remove('dark');
        document.body.classList.add('light');
    }
</script>
"""

CUSTOM_CSS = """
:root, html, body, .gradio-container, gradio-app, .dark, .light {
    background-color: #F8FAFC !important;
    color: #0F172A !important;
    --body-text-color: #0F172A !important;
    --block-label-text-color: #0F172A !important;
    --block-title-text-color: #0F172A !important;
    --body-text-color-subdued: #334155 !important;
    --background-fill-primary: #FFFFFF !important;
    --background-fill-secondary: #F8FAFC !important;
    --block-background-fill: #FFFFFF !important;
    --border-color-primary: #CBD5E1 !important;
    --input-background-fill: #FFFFFF !important;
    --input-text-color: #0F172A !important;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif !important;
}

.gradio-container {
    max-width: 1220px !important;
    margin: 0 auto !important;
    padding: 20px !important;
}

/* Header Banner */
.sa-header {
    background: linear-gradient(135deg, #0F172A 0%, #1E3A8A 100%) !important;
    border-radius: 10px;
    padding: 22px 26px;
    margin-bottom: 16px;
    color: #FFFFFF !important;
    box-shadow: 0 4px 12px rgba(15, 23, 42, 0.12);
}
.sa-header h1 {
    margin: 0 0 8px 0 !important;
    font-size: 1.65rem !important;
    font-weight: 800 !important;
    color: #FFFFFF !important;
}
.sa-header p {
    margin: 0 !important;
    font-size: 0.96rem !important;
    color: #E2E8F0 !important;
    line-height: 1.5 !important;
}

/* Hover Tooltip (ⓘ) Styling */
.info-badge {
    position: relative;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 18px;
    height: 18px;
    border-radius: 50%;
    background: #E0F2FE;
    color: #0369A1 !important;
    font-size: 12px;
    font-weight: bold;
    cursor: help;
    margin: 0 5px;
    border: 1px solid #7DD3FC;
    vertical-align: middle;
}
.info-badge:hover {
    background: #0284C7;
    color: #FFFFFF !important;
}
.info-badge .tooltip-box {
    visibility: hidden;
    opacity: 0;
    width: 270px;
    background-color: #0F172A !important;
    color: #FFFFFF !important;
    text-align: left;
    border-radius: 6px;
    padding: 9px 12px;
    position: absolute;
    z-index: 9999;
    bottom: 130%;
    left: 50%;
    transform: translateX(-50%);
    transition: opacity 0.18s ease-in-out;
    font-size: 0.8rem !important;
    font-weight: normal !important;
    line-height: 1.45 !important;
    box-shadow: 0 6px 16px rgba(0, 0, 0, 0.25);
    pointer-events: none;
    text-transform: none !important;
}
.rtl-box .info-badge .tooltip-box {
    text-align: right;
    direction: rtl;
}
.info-badge .tooltip-box::after {
    content: "";
    position: absolute;
    top: 100%;
    left: 50%;
    margin-left: -5px;
    border-width: 5px;
    border-style: solid;
    border-color: #0F172A transparent transparent transparent;
}
.info-badge:hover .tooltip-box {
    visibility: visible;
    opacity: 1;
}

/* Primary Action Buttons */
button.btn-primary-action {
    background: #1E3A8A !important;
    color: #FFFFFF !important;
    border: 2px solid #1E3A8A !important;
    font-weight: 700 !important;
    font-size: 1.08rem !important;
    padding: 12px 24px !important;
    border-radius: 8px !important;
    cursor: pointer !important;
    transition: background 0.15s ease !important;
}
button.btn-primary-action * {
    color: #FFFFFF !important;
}
button.btn-primary-action:hover {
    background: #1D4ED8 !important;
}

button.btn-secondary-nav {
    background: #FFFFFF !important;
    color: #0F172A !important;
    border: 1px solid #94A3B8 !important;
    font-weight: 600 !important;
    border-radius: 6px !important;
}

/* Parameter label header cards */
.param-header {
    font-size: 0.9rem;
    font-weight: 700;
    color: #0F172A;
    margin-bottom: 2px;
    display: flex;
    align-items: center;
}
"""


def build_illustration_svg(lang='en'):
    """
    Returns an inline SVG illustration demonstrating how multiple SA datasets
    with shared genes/proteins are compressed into a minimal set of Exact Sign Signatures (ES).
    """
    if lang == 'he':
        t_title = "המחשת האנליזה: מדאטה-סטים של Surprisal Analysis (SA) לסט חתימות ES מינימלי"
        b1_title = "1. אוסף דאטה-סטים לאחר SA"
        b1_sub = "גנים / חלבונים משותפים ווקטורי G"
        b2_title = "2. כריית חתימות וסינון סתירות"
        b2_sub = "אינווריאנטיות להיפוך סימן (ES ≡ -ES)"
        b3_title = "3. אלגוריתם Set Cover חמדן"
        b3_sub = "סט מינימלי של חתימות ES ושחזור R²"
        m_direct = "התאמה ישרה (+): אותו כיוון סימנים"
        m_inv = "התאמה הפוכה (-): כל הסימנים הפוכים"
        m_zero = "הכלה מלאה + 0 סתירות + 1 לדאטה-סט"
    else:
        t_title = "Analytical Overview: From Surprisal Analysis (SA) Datasets to Minimal ES Signatures"
        b1_title = "1. Collection of SA Datasets"
        b1_sub = "Shared Genes / Proteins & G-Vectors"
        b2_title = "2. Sign-Consistent ES Mining"
        b2_sub = "Sign-Inversion Invariance (ES ≡ -ES)"
        b3_title = "3. Greedy Set Cover & R²"
        b3_sub = "Minimal ES Signature Set & Allocation"
        m_direct = "Direct Match (+): Identical signs"
        m_inv = "Inverse Match (-): Opposite signs"
        m_zero = "Full ES containment + 0 contradictions"

    return f"""
    <div style="background:#FFFFFF; border:1px solid #CBD5E1; border-radius:10px; padding:14px; margin:14px 0; text-align:center; direction:ltr !important;">
      <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 980 275" width="100%" direction="ltr" style="max-width:980px; height:auto; direction:ltr !important; unicode-bidi:isolate; font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;">
        <defs>
          <marker id="arr" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#2563EB"/>
          </marker>
        </defs>
        <text x="490" y="24" text-anchor="middle" font-size="14.5" font-weight="bold" fill="#0F172A">{t_title}</text>

        <!-- Box 1: Input SA Datasets -->
        <rect x="18" y="42" width="285" height="215" rx="8" fill="#F8FAFC" stroke="#94A3B8" stroke-width="1.5"/>
        <rect x="18" y="42" width="285" height="32" rx="8" fill="#1E3A8A"/>
        <text x="160" y="63" text-anchor="middle" font-size="12.5" font-weight="bold" fill="#FFFFFF">{b1_title}</text>
        <text x="160" y="90" text-anchor="middle" font-size="11" fill="#475569">{b1_sub}</text>

        <!-- Dataset cards inside Box 1 -->
        <rect x="32" y="102" width="256" height="42" rx="5" fill="#FFFFFF" stroke="#CBD5E1"/>
        <text x="42" y="120" font-size="10.5" font-weight="bold" fill="#0F172A">Dataset 1 (G1):</text>
        <text x="132" y="120" font-size="10" fill="#1D4ED8" font-family="monospace">GeneA(+) GeneB(-) GeneC(+)</text>
        <text x="42" y="136" font-size="10" fill="#64748B">Dataset 1 (G2): GeneD(+) GeneE(+) GeneF(-)</text>

        <rect x="32" y="152" width="256" height="42" rx="5" fill="#FFFFFF" stroke="#CBD5E1"/>
        <text x="42" y="170" font-size="10.5" font-weight="bold" fill="#0F172A">Dataset 2 (G1):</text>
        <text x="132" y="170" font-size="10" fill="#DC2626" font-family="monospace">GeneA(-) GeneB(+) GeneC(-)</text>
        <text x="42" y="186" font-size="10" fill="#64748B">Dataset 2 (G3): GeneD(+) GeneE(+) GeneG(+)</text>

        <rect x="32" y="202" width="256" height="42" rx="5" fill="#FFFFFF" stroke="#CBD5E1"/>
        <text x="42" y="220" font-size="10.5" font-weight="bold" fill="#0F172A">Dataset N (G2):</text>
        <text x="132" y="220" font-size="10" fill="#1D4ED8" font-family="monospace">GeneA(+) GeneB(-) GeneC(+)</text>
        <text x="42" y="236" font-size="10" fill="#64748B">ln(X) = G × Lᵀ (Weights w(g))</text>

        <!-- Arrow 1 -> 2 -->
        <line x1="305" y1="150" x2="342" y2="150" stroke="#2563EB" stroke-width="2.5" marker-end="url(#arr)"/>

        <!-- Box 2: Sign-Consistent Matching -->
        <rect x="348" y="42" width="284" height="215" rx="8" fill="#F8FAFC" stroke="#94A3B8" stroke-width="1.5"/>
        <rect x="348" y="42" width="284" height="32" rx="8" fill="#0284C7"/>
        <text x="490" y="63" text-anchor="middle" font-size="12.5" font-weight="bold" fill="#FFFFFF">{b2_title}</text>
        <text x="490" y="90" text-anchor="middle" font-size="11" fill="#475569">{b2_sub}</text>

        <rect x="364" y="104" width="252" height="36" rx="5" fill="#DBEAFE" stroke="#60A5FA"/>
        <text x="490" y="126" text-anchor="middle" font-size="10.5" font-weight="bold" fill="#1E40AF">{m_direct}</text>

        <rect x="364" y="148" width="252" height="36" rx="5" fill="#FEE2E2" stroke="#F87171"/>
        <text x="490" y="170" text-anchor="middle" font-size="10.5" font-weight="bold" fill="#991B1B">{m_inv}</text>

        <rect x="364" y="192" width="252" height="50" rx="5" fill="#F1F5F9" stroke="#CBD5E1"/>
        <text x="490" y="213" text-anchor="middle" font-size="10.5" font-weight="bold" fill="#0F172A">{m_zero}</text>
        <text x="490" y="231" text-anchor="middle" font-size="10" fill="#0369A1" font-family="monospace">Score(ES) = Σ w(g) × √|New_Gs|</text>

        <!-- Arrow 2 -> 3 -->
        <line x1="634" y1="150" x2="671" y2="150" stroke="#2563EB" stroke-width="2.5" marker-end="url(#arr)"/>

        <!-- Box 3: Minimal ES Set Cover & Heatmap -->
        <rect x="677" y="42" width="285" height="215" rx="8" fill="#F8FAFC" stroke="#94A3B8" stroke-width="1.5"/>
        <rect x="677" y="42" width="285" height="32" rx="8" fill="#059669"/>
        <text x="820" y="63" text-anchor="middle" font-size="12.5" font-weight="bold" fill="#FFFFFF">{b3_title}</text>
        <text x="820" y="90" text-anchor="middle" font-size="11" fill="#475569">{b3_sub}</text>

        <rect x="692" y="102" width="255" height="46" rx="5" fill="#ECFDF5" stroke="#6EE7B7"/>
        <text x="702" y="120" font-size="10.5" font-weight="bold" fill="#065F46">ES_1: GeneA(+) | GeneB(-) | GeneC(+)</text>
        <text x="702" y="138" font-size="10" font-weight="bold" fill="#065F46">ES_2: GeneD(+) | GeneE(+)</text>

        <!-- Mini Matrix representation -->
        <rect x="692" y="156" width="255" height="88" rx="5" fill="#FFFFFF" stroke="#CBD5E1"/>
        <text x="820" y="172" text-anchor="middle" font-size="10" font-weight="bold" fill="#0F172A">Conflict-Free Matrix &amp; R² Fidelity</text>
        <rect x="705" y="180" width="70" height="22" fill="#F1F5F9" stroke="#CBD5E1"/><text x="740" y="195" text-anchor="middle" font-size="9.5" fill="#0F172A">Dataset 1</text>
        <rect x="775" y="180" width="80" height="22" fill="#DBEAFE" stroke="#CBD5E1"/><text x="815" y="195" text-anchor="middle" font-size="9.5" font-weight="bold" fill="#1E40AF">ES_1: G1(+)</text>
        <rect x="855" y="180" width="80" height="22" fill="#DBEAFE" stroke="#CBD5E1"/><text x="895" y="195" text-anchor="middle" font-size="9.5" font-weight="bold" fill="#1E40AF">ES_2: G2(+)</text>

        <rect x="705" y="202" width="70" height="22" fill="#F1F5F9" stroke="#CBD5E1"/><text x="740" y="217" text-anchor="middle" font-size="9.5" fill="#0F172A">Dataset 2</text>
        <rect x="775" y="202" width="80" height="22" fill="#FEE2E2" stroke="#CBD5E1"/><text x="815" y="217" text-anchor="middle" font-size="9.5" font-weight="bold" fill="#991B1B">ES_1: G1(-)</text>
        <rect x="855" y="202" width="80" height="22" fill="#DBEAFE" stroke="#CBD5E1"/><text x="895" y="217" text-anchor="middle" font-size="9.5" font-weight="bold" fill="#1E40AF">ES_2: G3(+)</text>
      </svg>
    </div>
    """


def info_icon(tooltip_text):
    """Renders an ⓘ icon with a CSS hover popup."""
    safe_tip = html.escape(tooltip_text)
    return f'<span class="info-badge">i<span class="tooltip-box">{safe_tip}</span></span>'


def get_header_html(lang='en'):
    if lang == 'he':
        return """
        <div class="sa-header" style="direction:rtl; text-align:right;">
            <h1>פלטפורמת Surprisal Analysis (SA) לזיהוי סט מינימלי של חתימות (ES)</h1>
            <p>
                פלטפורמה חישובית המקבלת כל אוסף של דאטה-סטים שעברו Surprisal Analysis (SA) ויש להם חלבונים או גנים משותפים,
                ומוצאת סט מינימלי ונקי מסתירות של חתימות כיווניות (Exact Sign Signatures - ES) המתאר ומשחזר את וקטורי ה-G שלהם.
            </p>
        </div>
        """
    return """
    <div class="sa-header">
        <h1>Surprisal Analysis (SA) &ndash; Minimal Exact Sign Signatures (ES) Discovery Platform</h1>
        <p>
            A general computational platform for any collection of datasets analyzed via Surprisal Analysis (SA) that share common proteins or genes.
            Identifies a minimal, conflict-free set of Exact Sign Signatures (ES) that describes and reconstructs their G-vectors with high R² fidelity.
        </p>
    </div>
    """


def get_step1_guide_html(lang='en'):
    svg_illust = build_illustration_svg(lang=lang)
    if lang == 'he':
        return f"""
        <div class="rtl-box" style="direction:rtl; text-align:right; background:#FFFFFF; border:1px solid #CBD5E1; border-radius:10px; padding:22px; margin-bottom:14px;">
            <h2 style="margin-top:0; color:#0F172A; border-bottom:2px solid #0F172A; padding-bottom:8px;">
                שלב 1: מדריך מתודולוגי מלא והכרת תהליך האלגוריתם
            </h2>
            <p style="font-size:0.96rem; line-height:1.7; color:#1E293B;">
                פלטפורמה זו מנתחת אוסף דאטה-סטים שעברו פירוק <strong>Surprisal Analysis (SA)</strong> ומכילים סמנים משותפים.
                בכל דגימה, וקטורי ה-<strong>G (G1, G2, ..., Gk)</strong> הם תהליכים ביולוגיים בלתי תלויים ואורתוגונליים זה לזה.
                האלגוריתם מאתר אוטומטית את חלבוני הזנב בכל וקטור באמצעות <strong>זיהוי מרפק גיאומטרי (Geometric Elbow)</strong>,
                גוזר באופן סטטיסטי מהדאטה עצמו את אורך החתימה המינימלי (<strong>L<sub>min</sub></strong>), האורך המקסימלי (<strong>L<sub>max</sub> = max tail</strong>) וסף החזרתיות המינימלי המתוקן לריבוי השוואות (<strong>r<sub>min</sub></strong>, בונפרוני) — עם אפשרות לעקיפה ידנית —
                ומוצא <strong>סט מינימלי של חתימות כיווניות מדויקות (ES)</strong> בהתאמה חד-חד-ערכית (1-ל-1) לפי <strong>טיב ההתאמה הטוב ביותר (Best-Fit)</strong>, תוך חישוב הכיסוי, השונות וה-<strong>R²</strong> אך ורק על הווקטורים המייצגים שזוהו.
            </p>

            {svg_illust}

            <!-- פירוט מעמיק ומלא של כל שלבי האלגוריתם -->
            <div style="margin:20px 0; border:1px solid #E2E8F0; border-radius:8px; padding:16px; background:#F8FAFC;">
                <h3 style="margin:0 0 14px 0; font-size:1.1rem; color:#0F172A; border-bottom:1px solid #CBD5E1; padding-bottom:6px;">
                    🔬 פירוט מלא של שלבי הפעולה של האלגוריתם
                </h3>

                <div style="display:grid; grid-template-columns:1fr; gap:12px;">
                    <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                        <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#1E3A8A;">
                            1. זיהוי זנבות אוטומטי בשיטת מרפק גיאומטרי (Geometric Elbow) וחישוב משקלי שונות w(g)
                        </h4>
                        <p style="margin:0; font-size:0.88rem; line-height:1.6; color:#334155;">
                            במקום סף טעינה קבוע, לכל וקטור G מתבצע מיון ערכים, איתור נקודת חציית האפס, ומציאת <strong>נקודת המרפק (Elbow)</strong> הרחוקה ביותר מהישר המחבר את הקצוות בכל חצי (זנב שלילי <code>G-</code> וזנב חיובי <code>G+</code>), בגבולות <code>min_tail_pct</code>–<code>max_tail_pct</code> (ברירת מחדל: 0.5%–20%). כך גודל הזנב נקבע אדפטיבית מהדאטה עצמו. לכל וקטור מחושב משקל השונות היחסי: <code>w(g) = ||L||² / &Sigma;||L||²</code>.
                        </p>
                    </div>

                    <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                        <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#0284C7;">
                            2. נרמול לצורה קנונית אחידה (Canonical Inversion Invariance)
                        </h4>
                        <p style="margin:0; font-size:0.88rem; line-height:1.6; color:#334155;">
                            בפירוק SVD מתקיים השוויון <code>G &times; Lᵀ = (-G) &times; (-L)ᵀ</code>, ולכן חתימה הפוכה בסימניה שקולה לחלוטין לחתימה המקורית. כל חתימה מנורמלת לצורה קנונית: הסמנים ממוינים אלפביתית, ואם הסמן הראשון שלילי, כל הסימנים מתהפכים. צעד זה מונע כפילויות ומאחד כיוונים ביולוגיים זהים.
                        </p>
                    </div>

                    <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                        <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#475569;">
                            3. מנוע כריית חתימות מותאם עומס חישובי (Adaptive Mining Engine)
                        </h4>
                        <p style="margin:0; font-size:0.88rem; line-height:1.6; color:#334155;">
                            המשתמש שולט במצב הכרייה: <strong>Auto</strong> (חישוב העומס הקומבינטורי &Sigma;C(|G|, k); עד 3.5 מיליון צירופים מתבצעת מנייה מלאה מדויקת בשניות בודדות, ובמערכות ענק של אלפי גנים המערכת עוברת אוטומטית לכריית חיתוכים מהירה), <strong>Force Exact Combinatorial</strong> (כפיית מנייה מלאה), או <strong>Force Fast Intersection Mining</strong> (כפיית כריית חיתוכים עקבית-סימן).
                        </p>
                    </div>

                    <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                        <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#DC2626;">
                            4. כלל אורתוגונליות, הכלה מלאה ואפס סתירות (Orthogonal 1-to-1 Full Containment)
                        </h4>
                        <p style="margin:0; font-size:0.88rem; line-height:1.6; color:#334155;">
                            כל סמני ה-ES חייבים להופיע יחד <strong>באותו וקטור G בודד</strong> בדגימה (לא ניתן לערבב סמנים מ-G1 ו-G3 באותה דגימה, אך מותר שה-ES יופיע ב-G1 בדגימה אחת וב-G3 בדגימה אחרת), בהכלה מלאה של 100% ובסימן עקבי ישר (<code>+</code>) או הפוך (<code>-</code>). כל ES משויך לווקטור G <strong>אחד לכל היותר</strong> בכל דגימה, וכל וקטור G משויך ל-ES <strong>אחד לכל היותר</strong>.
                        </p>
                    </div>

                    <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                        <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#059669;">
                            5. קביעה סטטיסטית של L<sub>min</sub> ו-r<sub>min</sub>, בחירת נציג Best-Fit וכיסוי חמדן
                        </h4>
                        <p style="margin:0; font-size:0.88rem; line-height:1.6; color:#334155;">
                            במצב <strong>Auto (ברירת מחדל)</strong>, האלגוריתם קובע אוטומטית את <code>L<sub>min</sub></code> כאורך הקצר ביותר שבו הסתברות התאמה מקרית לדגימה נמוכה מ-<code>&alpha;</code> (<code>max P<sub>ds</sub> &le; &alpha;</code>), קובע <code>L<sub>max</sub> = max_tail</code>, ומחשב באמצעות תכנות דינמי פואסון-בינומי ותיקון בונפרוני (<code>&alpha;/M</code>) את סף החזרתיות <code>r<sub>min</sub></code>. ניתן גם לבחור מצב <strong>Manual</strong> ולהזין טווח מותאם אישית. במהלך האלגוריתם, נציג לכל דגימה נבחר לפי <strong>טיב ההתאמה הגבוה ביותר</strong> (יחס חפיפה <code>|P_e|/|P_g|</code>, יחס אנרגיית הזנב ועוצמת הטעינה), והפתרון עוצר כאשר אין עוד ES החוזר בלפחות <code>r<sub>min</sub></code> דגימות.
                        </p>
                    </div>

                    <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                        <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#7C3AED;">
                            6. מדדים מדויקים על הווקטורים המייצגים בלבד (Coverage, Variance &amp; R²)
                        </h4>
                        <p style="margin:0; font-size:0.88rem; line-height:1.6; color:#334155;">
                            אחוז הכיסוי, השונות המוסברת ומדד השחזור <code>R²</code> מחושבים אך ורק על <strong>הווקטורים המייצגים</strong> שהאלגוריתם הקצה בפועל (בהתאמה מלאה 1-ל-1 למטריצת ההקצאה). אם הועלו קובצי זנבות בלבד ללא מטריצת <code>L</code>, מדדי ה-<code>R²</code> מוצגים בשקיפות כ-<code>N/A</code>.
                        </p>
                    </div>
                </div>
            </div>

            <div style="display:grid; grid-template-columns:1fr 1fr; gap:16px; margin-top:16px;">
                <div style="border:1px solid #CBD5E1; border-radius:8px; padding:14px; background:#F8FAFC;">
                    <h3 style="margin:0 0 8px 0; font-size:1.05rem; color:#0F172A;">📂 אילו קבצי קלט נתמכים?</h3>
                    <ul style="padding-right:18px; margin:0; font-size:0.9rem; line-height:1.65;">
                        <li><strong>פורמט א' (מטריצות SA מלאות – Gvalues/Lambavalues או זוגות G.xlsx + L.xlsx):</strong> מפעיל זיהוי זנבות אוטומטי בשיטת המרפק הגיאומטרי ומחשב במדויק משקלי שונות ו-R².</li>
                        <li><strong>פורמט ב' (טבלאות זנבות – Tail Tables):</strong> קובץ Excel עם עמודות <code>G1+, G1-, G2+, G2-...</code> המפרטות את הסמנים הפעילים בכל זנב.</li>
                        <li>ניתן להעלות מספר קבצי Excel יחד או קובץ <code>.zip</code> המכיל תיקיות של דאטה-סטים (קבצים לא רלוונטיים מדולגים אוטומטית).</li>
                    </ul>
                </div>
                <div style="border:1px solid #CBD5E1; border-radius:8px; padding:14px; background:#F8FAFC;">
                    <h3 style="margin:0 0 8px 0; font-size:1.05rem; color:#0F172A;">🚀 מהלך העבודה בשלב הבא (שלב 2)</h3>
                    <ol style="padding-right:18px; margin:0; font-size:0.9rem; line-height:1.65;">
                        <li><strong>העלאת הקבצים ובדיקה מקדימה אוטומטית (Pre-Check):</strong> סקירה מיידית של מספר הדאטה-סטים, וקטורי ה-G, מספר הסמנים הכולל והמשותף, והערכת זמן ריצה.</li>
                        <li><strong>הגדרת פרמטרים והרצה:</strong> הגדרת אורך חתימה מינימלי/מקסימלי, גבולות זנב גיאומטרי (Min/Max Tail %), חזרתיות מינימלית ומצב כרייה.</li>
                        <li><strong>תוצאות ויזואליות ודוחות:</strong> גרף כיסוי חתימות ES, מפת חום (Heatmap) של מטריצת ההקצאה, והורדת דוח HTML מסכם וקובץ Excel מרוכז.</li>
                    </ol>
                </div>
            </div>
        </div>
        """

    return f"""
    <div style="background:#FFFFFF; border:1px solid #CBD5E1; border-radius:10px; padding:22px; margin-bottom:14px;">
        <h2 style="margin-top:0; color:#0F172A; border-bottom:2px solid #0F172A; padding-bottom:8px;">
            Step 1: Platform Methodology &amp; Comprehensive Algorithmic Process
        </h2>
        <p style="font-size:0.96rem; line-height:1.7; color:#1E293B;">
            This platform analyzes collections of datasets decomposed via <strong>Surprisal Analysis (SA)</strong> that share common markers.
            Within each sample, <strong>G-vectors (G1, G2, ..., Gk)</strong> are mutually orthogonal biological processes.
            The algorithm automatically detects tail features per vector using the lab's <strong>Geometric Elbow algorithm</strong>,
            statistically derives the minimal ES length (<strong>L<sub>min</sub></strong>), upper bound (<strong>L<sub>max</sub> = max tail</strong>), and Bonferroni-corrected minimal recurrence (<strong>r<sub>min</sub></strong>) directly from the data (with an optional Manual override),
            discovers a <strong>minimal set of Exact Sign Signatures (ES)</strong> under strict 1-to-1 per-sample matching with <strong>Best-Fit representative selection</strong>, and reports Coverage, Variance, and <strong>R²</strong> strictly on the identified representative G-vectors.
        </p>

        {svg_illust}

        <!-- Comprehensive Step-by-Step Algorithmic Process -->
        <div style="margin:20px 0; border:1px solid #E2E8F0; border-radius:8px; padding:16px; background:#F8FAFC;">
            <h3 style="margin:0 0 14px 0; font-size:1.1rem; color:#0F172A; border-bottom:1px solid #CBD5E1; padding-bottom:6px;">
                🔬 Full Step-by-Step Algorithmic Methodology
            </h3>

            <div style="display:grid; grid-template-columns:1fr; gap:12px;">
                <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                    <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#1E3A8A;">
                        1. Automatic Geometric Elbow Tail Detection &amp; Variance Weighting w(g)
                    </h4>
                    <p style="margin:0; font-size:0.88rem; line-height:1.6; color:#334155;">
                        Instead of a fixed loading cutoff, each continuous G-vector is sorted around its zero-crossing and partitioned by the <strong>geometric elbow point</strong> furthest from the chord on each side (negative tail <code>G-</code> and positive tail <code>G+</code>), bounded by <code>min_tail_pct</code>–<code>max_tail_pct</code> (default 0.5%–20%). Tail size adapts automatically to every vector's data distribution. Each vector receives its relative variance weight: <code>w(g) = ||L||² / &Sigma;||L||²</code>.
                    </p>
                </div>

                <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                    <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#0284C7;">
                        2. Canonical Normalization (Sign-Inversion Invariance ES &equiv; -ES)
                    </h4>
                    <p style="margin:0; font-size:0.88rem; line-height:1.6; color:#334155;">
                        In SVD decomposition, <code>G &times; Lᵀ = (-G) &times; (-L)ᵀ</code>, meaning inverted sign signatures are physically identical. All signatures are normalized to canonical form: features are sorted alphabetically, and if the first feature is negative, all signs invert. This eliminates redundancies and unifies identical biological directions.
                    </p>
                </div>

                <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                    <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#475569;">
                        3. Adaptive Mining Engine (Exact Combinatorics vs Fast Intersection)
                    </h4>
                    <p style="margin:0; font-size:0.88rem; line-height:1.6; color:#334155;">
                        User-controllable mining mode: <strong>Auto</strong> (computes exact combinatorial load &Sigma;C(|G|, k); performs exact exhaustive enumeration in seconds up to 3,500,000 subsets, and automatically engages sign-consistent intersection mining on high-dimensional omics to prevent memory freeze), <strong>Force Exact Combinatorial</strong>, or <strong>Force Fast Intersection Mining</strong>.
                    </p>
                </div>

                <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                    <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#DC2626;">
                        4. Strict Orthogonal 1-to-1 Full-ES Containment Rule
                    </h4>
                    <p style="margin:0; font-size:0.88rem; line-height:1.6; color:#334155;">
                        All markers of an ES must appear together in a <strong>single G-vector</strong> within a sample (never split across orthogonal vectors like G1 and G3 inside the same sample, while allowing G1 in one sample and G3 in another), with 100% containment and consistent Direct (<code>+</code>) or Inverse (<code>-</code>) orientation. Within every sample, each ES maps to <strong>at most one G-vector</strong> and each G-vector maps to <strong>at most one ES</strong>.
                    </p>
                </div>

                <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                    <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#059669;">
                        5. Statistical L<sub>min</sub> &amp; r<sub>min</sub> Derivation, Best-Fit Selection &amp; Greedy Set Cover
                    </h4>
                    <p style="margin:0; font-size:0.88rem; line-height:1.6; color:#334155;">
                        In <strong>Auto mode (default)</strong>, the algorithm automatically determines <code>L<sub>min</sub></code> as the shortest length with worst-case chance match per dataset <code>max P<sub>ds</sub> &le; &alpha;</code>, sets <code>L<sub>max</sub> = max_tail</code>, and computes the exact Poisson-Binomial + Bonferroni (<code>&alpha;/M</code>) recurrence threshold <code>r<sub>min</sub></code>. Users can also switch to <strong>Manual mode</strong> to set custom bounds. During solving, each sample's representative is chosen by <strong>highest Best-Fit</strong> (overlap ratio <code>|P_e|/|P_g|</code>, tail energy alignment, and loading magnitude), stopping cleanly once no remaining ES recurs in at least <code>r<sub>min</sub></code> distinct samples.
                    </p>
                </div>

                <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                    <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#7C3AED;">
                        6. Accurate Representative-Only Metrics (Coverage, Variance &amp; R²)
                    </h4>
                    <p style="margin:0; font-size:0.88rem; line-height:1.6; color:#334155;">
                        Coverage, Explained Variance, and reconstruction fidelity <code>R²</code> are computed strictly over the <strong>representative G-vectors</strong> actually assigned by the algorithm (1-to-1 parity with the allocation matrix). When tail-only tables without an <code>L</code>-matrix are uploaded, <code>R²</code> metrics are transparently reported as <code>N/A</code>.
                    </p>
                </div>
            </div>
        </div>

        <div style="display:grid; grid-template-columns:1fr 1fr; gap:16px; margin-top:16px;">
            <div style="border:1px solid #CBD5E1; border-radius:8px; padding:14px; background:#F8FAFC;">
                <h3 style="margin:0 0 8px 0; font-size:1.05rem; color:#0F172A;">📂 Supported Input Formats</h3>
                <ul style="padding-left:18px; margin:0; font-size:0.9rem; line-height:1.65;">
                    <li><strong>Format A (Full SA Matrices &ndash; Gvalues/Lambavalues or paired G.xlsx + L.xlsx):</strong> Applies automatic Geometric Elbow tail detection and computes exact variance weights and R² reconstruction.</li>
                    <li><strong>Format B (Pre-Extracted Tail Tables):</strong> Excel file(s) with columns named <code>G1+, G1-, G2+, G2-...</code> listing active tail features.</li>
                    <li>Upload multiple <code>.xlsx</code> files directly or a single <code>.zip</code> archive containing dataset folders (non-SA auxiliary spreadsheets are skipped automatically).</li>
                </ul>
            </div>
            <div style="border:1px solid #CBD5E1; border-radius:8px; padding:14px; background:#F8FAFC;">
                <h3 style="margin:0 0 8px 0; font-size:1.05rem; color:#0F172A;">🚀 Workflow in Step 2 (Analysis Workbench)</h3>
                <ol style="padding-left:18px; margin:0; font-size:0.9rem; line-height:1.65;">
                    <li><strong>Upload &amp; Pre-Flight Dataset Check:</strong> Automatically inspects uploaded files and reports detected datasets, G-vectors, total &amp; shared features across datasets, and estimated runtime before execution.</li>
                    <li><strong>Configure Parameters &amp; Run:</strong> Set sequence length bounds, Geometric Elbow tail bounds (Min/Max Tail %), minimum dataset recurrence, and mining mode.</li>
                    <li><strong>Interactive Visualizations &amp; Streamlined Deliverables:</strong> View ES coverage bar charts, Conflict-Free Allocation Heatmaps, download the standalone HTML Summary Report, and export the streamlined Master Excel workbook.</li>
                </ol>
            </div>
        </div>
    </div>
    """


def get_param_headers_html(lang='en'):
    """Returns rich HTML labels with detailed ⓘ hover tooltips for every controllable threshold."""
    if lang == 'he':
        p_len_alpha = f'<div class="param-header rtl-box" style="direction:rtl;">רמת מובהקות לאורך חתימה (&alpha;<sub>L</sub>) {info_icon("קובע את האורך המינימלי L_min במצב אוטומטי: האורך הקצר ביותר שבו ההסתברות שחתימה אקראית תתאים לדגימה סתם במקרה קטנה או שווה ל-alpha_L (max P_ds <= alpha_L). ערך קטן יותר (למשל 0.01) מחמיר ודורש חתימות ארוכות יותר; ערך אופטימלי מומלץ: 0.05.")}</div>'
        p_min_len = f'<div class="param-header rtl-box" style="direction:rtl;">אורך חתימה מינימלי (Min Length / L<sub>min</sub>) {info_icon("מספר החלבונים או הגנים המינימלי בחתימת ES אחת (במצב ידני). חתימה קצרה מדי (למשל 2) עלולה להיווצר במקרה; חתימה ארוכה מדי מקטינה כיסוי. לחיצה על הצב ערכים אופטימליים ממלאת כאן אוטומטית את הערך המומלץ לדאטה שלך.")}</div>'
        p_max_len = f'<div class="param-header rtl-box" style="direction:rtl;">אורך חתימה מקסימלי (Max Length / L<sub>max</sub>) {info_icon("מספר החלבונים או הגנים המקסימלי בחתימת ES אחת (במצב ידני). במצב אוטומטי נקבע לבד לגודל הזנב הכי גדול בדאטה (max_tail) ללא חיתוך שרירותי.")}</div>'
        p_rec_alpha = f'<div class="param-header rtl-box" style="direction:rtl;">רמת מובהקות לחזרתיות (&alpha;<sub>r</sub>) {info_icon("קובע את סף החזרתיות המינימלי r_min במצב אוטומטי: מספר הדגימות הקטן ביותר שבו ההסתברות שחתימה אקראית תופיע במקרה קטנה או שווה לסף (alpha_r / M עם בונפרוני, או alpha_r בלי בונפרוני). ערך קטן יותר מחמיר ודורש יותר דגימות; ערך אופטימלי מומלץ: 0.05.")}</div>'
        p_bonf = f'<div class="param-header rtl-box" style="direction:rtl;">תיקון בונפרוני לריבוי בדיקות (Bonferroni &divide; M) {info_icon("כשמסומן (מומלץ ואופטימלי): מחלק את alpha_r במספר החתימות המועמדות שנבדקו (M) כדי למנוע צירופי מקרים כשבודקים אלפי או מיליוני חתימות. כשכבוי: בודק מול alpha_r ישירות ללא חלוקה ב-M — מקל את הסף ומאפשר לזהות יותר דפוסים גישושיים.")}</div>'
        p_min_rec = f'<div class="param-header rtl-box" style="direction:rtl;">חזרתיות מינימלית בין דגימות (Min Recurrence / r<sub>min</sub>) {info_icon("מספר הדגימות השונות המינימלי שבהן חתימת ES חייבת להופיע (במצב ידני, לכל היותר וקטור G אחד לכל דגימה). האלגוריתם עוצר ברגע שאין עוד חתימה שמופיעה בלפחות r_min דגימות. ערך נמוך (2) נותן כיסוי גישושי מקסימלי; ערך גבוה משאיר רק דפוסי ליבה אוניברסליים.")}</div>'
        p_min_tail = f'<div class="param-header rtl-box" style="direction:rtl;">אחוז זנב מינימלי (Min Tail %) {info_icon("חסם תחתון (באחוזים) לגודל כל צד של הזנב (חיובי ושלילי בנפרד) באלגוריתם המרפק הגיאומטרי האוטומטי (find_tails_geometric). מבטיח שלכל וקטור G יזוהו לפחות הסמנים הקיצוניים ביותר. ערך אופטימלי של המעבדה: 0.5%.")}</div>'
        p_max_tail = f'<div class="param-header rtl-box" style="direction:rtl;">אחוז זנב מקסימלי (Max Tail %) {info_icon("חסם עליון (באחוזים) לגודל כל צד של הזנב באלגוריתם המרפק הגיאומטרי (find_tails_geometric). מונע מזנב להתרחב יתר על המידה לתוך רעש הרקע. ערך נמוך יותר יוצר זנבות קצרים וממוקדים יותר; ערך אופטימלי של המעבדה: 20.0%.")}</div>'
        p_mining = f'<div class="param-header rtl-box" style="direction:rtl;">אסטרטגיית כריית חתימות (Mining Strategy) {info_icon("Auto (מומלץ): מחשב את מספר הצירופים הכולל sum C(|G|, k); עד סף הצירופים שמימין מריץ מנייה מלאה מדויקת, ומעליו עובר אוטומטית לכריית חיתוכים מהירה. Force Exact: כופה מנייה מלאה תמיד. Force Intersection: כופה כריית חיתוכים מהירה תמיד.")}</div>'
        p_exact_lim = f'<div class="param-header rtl-box" style="direction:rtl;">סף מעבר למנייה מדויקת (Exact Max Subsets) {info_icon("רלוונטי למצב כרייה Auto: מספר הצירופים המקסימלי שמתחתיו המנוע יריץ מנייה קומבינטורית מלאה (Exact) ומעליו יעבור אוטומטית לכריית חיתוכים (Intersection) כדי למנוע איטיות או חריגת זיכרון. ערך אופטימלי מומלץ: 3,500,000.")}</div>'
    else:
        p_len_alpha = f'<div class="param-header">Length Significance Level (&alpha;<sub>L</sub>) {info_icon("Controls automatic L_min derivation: picks the shortest signature length L where the worst-case chance match per dataset satisfies max P_ds(L) <= alpha_L. Smaller values (e.g. 0.01) enforce longer, stricter signatures. Optimal default: 0.05.")}</div>'
        p_min_len = f'<div class="param-header">Min Sequence Length (L<sub>min</sub>) {info_icon("Minimum number of proteins/genes required in an ES signature (Manual mode). Too short (e.g. 2) risks chance matches; too long reduces coverage. Clicking Apply Optimal Values pre-fills the data-driven optimal L_min here.")}</div>'
        p_max_len = f'<div class="param-header">Max Sequence Length (L<sub>max</sub>) {info_icon("Maximum number of proteins/genes allowed in a single ES signature (Manual mode). In Auto mode, set automatically to the largest tail in your data (max_tail).")}</div>'
        p_rec_alpha = f'<div class="param-header">Recurrence Significance Level (&alpha;<sub>r</sub>) {info_icon("Controls automatic r_min derivation via exact Poisson-Binomial DP: picks the smallest dataset recurrence r where P(X >= r) <= threshold (alpha_r / M with Bonferroni, or alpha_r unadjusted). Smaller values require higher recurrence. Optimal default: 0.05.")}</div>'
        p_bonf = f'<div class="param-header">Bonferroni Correction (&divide; M) {info_icon("When enabled (recommended/optimal): divides alpha_r by M (total candidate signatures tested) to strictly control false positives across large search spaces. When disabled: tests against alpha_r directly without dividing by M, yielding a more relaxed exploratory threshold.")}</div>'
        p_min_rec = f'<div class="param-header">Min Dataset Recurrence (r<sub>min</sub>) {info_icon("Minimum number of distinct datasets an ES must match (Manual mode, at most 1 G-vector per sample). Solver stops cleanly once no ES reaches r_min. Lower values (2) maximize exploratory coverage; higher values isolate universal core signatures.")}</div>'
        p_min_tail = f'<div class="param-header">Min Tail % (Geometric Elbow) {info_icon("Lower bound (%) per side (positive and negative separately) for the automatic Geometric Elbow tail detector (find_tails_geometric). Ensures extreme markers are always retained. Optimal lab default: 0.5%.")}</div>'
        p_max_tail = f'<div class="param-header">Max Tail % (Geometric Elbow) {info_icon("Upper bound (%) per side for the automatic Geometric Elbow tail detector (find_tails_geometric). Prevents tails from bleeding into background noise. Optimal lab default: 20.0%.")}</div>'
        p_mining = f'<div class="param-header">Candidate Mining Strategy {info_icon("Auto (recommended): computes total combinatorial load sum C(|G|, k); runs Exact Enumeration up to Exact Max Subsets, otherwise engages fast Sign-Consistent Intersection Mining. Force Exact / Force Intersection override this decision.")}</div>'
        p_exact_lim = f'<div class="param-header">Exact Mining Max Subsets (Auto Limit) {info_icon("Used in Auto mining mode: maximum combinatorial subset count evaluated via Exact Enumeration before automatically switching to Fast Intersection Mining to prevent memory exhaustion. Optimal default: 3,500,000.")}</div>'
    return (
        p_len_alpha, p_min_len, p_max_len,
        p_rec_alpha, p_bonf, p_min_rec,
        p_min_tail, p_max_tail, p_mining, p_exact_lim
    )


def get_deliverables_info_html(lang='en'):
    """Returns explanatory header with ⓘ tooltips for each streamlined output deliverable."""
    if lang == 'he':
        return f"""
        <div class="rtl-box" style="direction:rtl; text-align:right; background:#FFFFFF; border:1px solid #CBD5E1; border-radius:8px; padding:14px; margin:12px 0;">
            <div style="font-weight:bold; font-size:1.02rem; margin-bottom:8px; color:#0F172A;">
                📥 קבצי הפלט המסכמים להורדה (לחץ או עבור עם העכבר על ⓘ להסבר על כל קובץ):
            </div>
            <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(230px, 1fr)); gap:10px; font-size:0.86rem;">
                <div style="border:1px solid #E2E8F0; padding:8px 10px; border-radius:6px; background:#F8FAFC;">
                    <strong>1. Optimal_ES_Result.xlsx</strong> {info_icon("קובץ האקסל המרכזי המאוחד (5 גיליונות ממוקדים ללא כפילויות): Summary, Optimal_ES_SetCover, ES_Conflict_Free_Matrix, Per_Dataset_Coverage_and_R2, ו-Per_G_Coverage_Detail.")}
                </div>
                <div style="border:1px solid #E2E8F0; padding:8px 10px; border-radius:6px; background:#F8FAFC;">
                    <strong>2. Analysis_Summary_Report.html</strong> {info_icon("דוח HTML חזותי עצמאי המסכם את הריצה: כולל את פרמטרי ההרצה, מדדי הכיסוי וה-R², גרף עמודות של ה-ES, מפת חום (Heatmap) ואת הטבלאות המרכזיות.")}
                </div>
                <div style="border:1px solid #E2E8F0; padding:8px 10px; border-radius:6px; background:#F8FAFC;">
                    <strong>3. Deliverables_Bundle.zip</strong> {info_icon("ארכיון ZIP מרוכז הכולל את כל קבצי הפלט והדוח המסכם להורדה בלחיצה אחת.")}
                </div>
                <div style="border:1px solid #E2E8F0; padding:8px 10px; border-radius:6px; background:#F8FAFC;">
                    <strong>4. קבצים משלימים (אופציונלי)</strong> {info_icon("Anchor_Strategies_Comparison.xlsx (גיליון השוואה בין 5 אסטרטגיות עוגן) ו-ES_Combinations.csv (רשימת הצירופים החוזרים ב-2 וקטורים ומעלה, ללא רעש של וקטור בודד).")}
                </div>
            </div>
        </div>
        """
    return f"""
    <div style="background:#FFFFFF; border:1px solid #CBD5E1; border-radius:8px; padding:14px; margin:12px 0;">
        <div style="font-weight:bold; font-size:1.02rem; margin-bottom:8px; color:#0F172A;">
            📥 Streamlined Output Deliverables (Hover over ⓘ to inspect what each file contains):
        </div>
        <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(230px, 1fr)); gap:10px; font-size:0.86rem;">
            <div style="border:1px solid #E2E8F0; padding:8px 10px; border-radius:6px; background:#F8FAFC;">
                <strong>1. Optimal_ES_Result.xlsx</strong> {info_icon("Unified Master Excel Workbook with 5 non-redundant sheets: Summary, Optimal_ES_SetCover, ES_Conflict_Free_Matrix, Per_Dataset_Coverage_and_R2 (merged), and Per_G_Coverage_Detail.")}
            </div>
            <div style="border:1px solid #E2E8F0; padding:8px 10px; border-radius:6px; background:#F8FAFC;">
                <strong>2. Analysis_Summary_Report.html</strong> {info_icon("Standalone visual HTML report containing execution parameters, KPI summary cards, interactive ES bar chart, Conflict-Free Heatmap, and core tables.")}
            </div>
            <div style="border:1px solid #E2E8F0; padding:8px 10px; border-radius:6px; background:#F8FAFC;">
                <strong>3. Deliverables_Bundle.zip</strong> {info_icon("Consolidated ZIP archive containing the Master Excel workbook, HTML summary report, and supplementary tables.")}
            </div>
            <div style="border:1px solid #E2E8F0; padding:8px 10px; border-radius:6px; background:#F8FAFC;">
                <strong>4. Advanced / Optional Files</strong> {info_icon("Anchor_Strategies_Comparison.xlsx (benchmark table comparing 5 greedy anchor objectives) and ES_Combinations.csv (filtered to recurring signatures in 2+ G-vectors).")}
            </div>
        </div>
    </div>
    """


def run_precheck_job(
    uploaded_files,
    min_tail_pct=0.5,
    max_tail_pct=20.0,
    alpha_length=0.05,
    alpha_recurrence=0.05,
    use_bonferroni=True,
    lang='en'
):
    """
    Runs immediately after file upload (before running the main greedy algorithm)
    to show:
    1. Number of datasets, G-vectors, and unique genes/proteins detected.
    2. Number of genes/proteins shared across all datasets (and across 2+ datasets).
    3. Statistically derived Auto parameters (L_min, L_max, max P_ds, est. r_min) & estimated runtime.
    """
    if not uploaded_files:
        if lang == 'he':
            return '<div class="rtl-box" style="direction:rtl; text-align:right; padding:12px; border:1px dashed #94A3B8; border-radius:8px; background:#F8FAFC; color:#475569;">העלה קבצי Excel (.xlsx/.xls) או ארכיון .zip כדי לבצע בדיקה מקדימה אוטומטית של הדאטה-סטים לפני ההרצה.</div>'
        return '<div style="padding:12px; border:1px dashed #94A3B8; border-radius:8px; background:#F8FAFC; color:#475569;">Upload Excel file(s) (.xlsx/.xls) or a .zip archive above to run the automatic Pre-Flight Dataset Check prior to analysis.</div>'

    file_list = [f.name if hasattr(f, 'name') else str(f) for f in (uploaded_files if isinstance(uploaded_files, list) else [uploaded_files])]

    try:
        info = inspect_user_data(
            file_paths=file_list,
            min_tail_pct=float(min_tail_pct),
            max_tail_pct=float(max_tail_pct),
            alpha_length=float(alpha_length),
            alpha_recurrence=float(alpha_recurrence),
            use_bonferroni=bool(use_bonferroni)
        )
        auto_l_min_str = str(info['auto_l_min']) if info.get('auto_l_min') is not None else f"{info['suggested_min_len']}*"
        auto_r_min_str = f"&ge;{info['auto_r_min_est']}" if info.get('auto_r_min_est') is not None else "N/A"
        auto_p_str = f"{info['auto_max_p_ds']:.4f}" if info.get('auto_max_p_ds') is not None else "N/A"
        bonf_tag = "Bonf ON" if bool(use_bonferroni) else "Bonf OFF"
        if lang == 'he':
            return f"""
            <div class="rtl-box" style="direction:rtl; text-align:right; background:#F0FDF4; border:2px solid #16A34A; border-radius:10px; padding:16px; margin:10px 0;">
                <div style="font-weight:800; font-size:1.08rem; color:#14532D; margin-bottom:10px;">
                    ✅ בדיקה מקדימה הושלמה בהצלחה (Pre-Flight Check &ndash; זנבות {min_tail_pct}%&ndash;{max_tail_pct}%, &alpha;<sub>L</sub>={alpha_length}, &alpha;<sub>r</sub>={alpha_recurrence}, {bonf_tag})
                </div>
                <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(185px, 1fr)); gap:12px;">
                    <div style="background:#FFFFFF; border:1px solid #BBF7D0; border-radius:8px; padding:10px;">
                        <div style="font-size:0.78rem; color:#475569; font-weight:bold;">1. דאטה-סטים ווקטורים שזוהו {info_icon("מספר הדאטה-סטים התקינים שנקראו ומספר וקטורי ה-G הפעילים הכולל בהם.")}</div>
                        <div style="font-size:1.25rem; font-weight:800; color:#0F172A; margin-top:4px;">{info['num_datasets']} דאטה-סטים | {info['total_g_vectors']:,} וקטורי G</div>
                    </div>
                    <div style="background:#FFFFFF; border:1px solid #BBF7D0; border-radius:8px; padding:10px;">
                        <div style="font-size:0.78rem; color:#475569; font-weight:bold;">סה"כ חלבונים / גנים ייחודיים {info_icon("מספר החלבונים או הגנים הייחודיים הכולל שזוהו על פני כל הדאטה-סטים שהועלו.")}</div>
                        <div style="font-size:1.25rem; font-weight:800; color:#0F172A; margin-top:4px;">{info['total_unique_features']:,} (פעילים בזנבות: {info['active_tail_features']:,})</div>
                    </div>
                    <div style="background:#FFFFFF; border:1px solid #BBF7D0; border-radius:8px; padding:10px;">
                        <div style="font-size:0.78rem; color:#475569; font-weight:bold;">2. חלבונים / גנים משותפים {info_icon("כמה חלבונים/גנים משותפים לכל הדאטה-סטים (100%), וכמה משותפים ללפחות 2 דאטה-סטים.")}</div>
                        <div style="font-size:1.25rem; font-weight:800; color:#0369A1; margin-top:4px;">{info['shared_all_datasets']:,} בכל הדאטה-סטים ({info['shared_2plus_datasets']:,} ב-2+)</div>
                    </div>
                    <div style="background:#FFFFFF; border:1px solid #BBF7D0; border-radius:8px; padding:10px;">
                        <div style="font-size:0.78rem; color:#475569; font-weight:bold;">גודל זנב וקטור G (מינ' / חציון / מקס') {info_icon("מספר החלבונים/גנים הפעילים בכל וקטור G לאחר זיהוי המרפק הגיאומטרי.")}</div>
                        <div style="font-size:1.2rem; font-weight:800; color:#0F172A; margin-top:4px;">{info['min_tail_len']} / {info['median_tail_len']} / {info['max_tail_len']}</div>
                    </div>
                    <div style="background:#FFFFFF; border:1px solid #93C5FD; border-radius:8px; padding:10px;">
                        <div style="font-size:0.78rem; color:#1E40AF; font-weight:bold;">פרמטרים סטטיסטיים (Auto) {info_icon("ערכי L_min, L_max ו-r_min משוער שנגזרו אוטומטית מהדאטה ברמת מובהקות alpha. r_min הסופי מחושב בדיוק לאחר כריית המועמדים M.")}</div>
                        <div style="font-size:1.15rem; font-weight:800; color:#1D4ED8; margin-top:4px;">L={auto_l_min_str}&ndash;{info['auto_l_max']} | r{auto_r_min_str} (P<sub>ds</sub>={auto_p_str})</div>
                    </div>
                    <div style="background:#FFFFFF; border:1px solid #BBF7D0; border-radius:8px; padding:10px;">
                        <div style="font-size:0.78rem; color:#475569; font-weight:bold;">3. הערכת זמן ריצה צפוי {info_icon("הערכת זמן הריצה של אלגוריתם הכרייה וה-Greedy Set Cover על בסיס כמות הדאטה-סטים ווקטורי ה-G.")}</div>
                        <div style="font-size:1.25rem; font-weight:800; color:#15803D; margin-top:4px;">~{info['estimated_time_sec']} שניות</div>
                    </div>
                </div>
            </div>
            """
        return f"""
        <div style="background:#F0FDF4; border:2px solid #16A34A; border-radius:10px; padding:16px; margin:10px 0;">
            <div style="font-weight:800; font-size:1.08rem; color:#14532D; margin-bottom:10px;">
                ✅ Pre-Flight Dataset Inspection Complete (Geometric Elbow Tails: {min_tail_pct}%&ndash;{max_tail_pct}%, &alpha;<sub>L</sub>={alpha_length}, &alpha;<sub>r</sub>={alpha_recurrence}, {bonf_tag})
            </div>
            <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(185px, 1fr)); gap:12px;">
                <div style="background:#FFFFFF; border:1px solid #BBF7D0; border-radius:8px; padding:10px;">
                    <div style="font-size:0.78rem; color:#475569; font-weight:bold;">1. Detected Datasets &amp; G-Vectors {info_icon("Total valid SA datasets parsed and the total number of active G-vectors extracted across them.")}</div>
                    <div style="font-size:1.25rem; font-weight:800; color:#0F172A; margin-top:4px;">{info['num_datasets']} Datasets | {info['total_g_vectors']:,} Gs</div>
                </div>
                <div style="background:#FFFFFF; border:1px solid #BBF7D0; border-radius:8px; padding:10px;">
                    <div style="font-size:0.78rem; color:#475569; font-weight:bold;">Total Unique Genes / Proteins {info_icon("Total distinct genes/proteins detected across the uploaded datasets, and how many participate in active Geometric Elbow tails.")}</div>
                    <div style="font-size:1.25rem; font-weight:800; color:#0F172A; margin-top:4px;">{info['total_unique_features']:,} ({info['active_tail_features']:,} active)</div>
                </div>
                <div style="background:#FFFFFF; border:1px solid #BBF7D0; border-radius:8px; padding:10px;">
                    <div style="font-size:0.78rem; color:#475569; font-weight:bold;">2. Shared Genes / Proteins {info_icon("Number of genes/proteins present across ALL uploaded datasets (100% intersection), and across at least 2 datasets.")}</div>
                    <div style="font-size:1.25rem; font-weight:800; color:#0369A1; margin-top:4px;">{info['shared_all_datasets']:,} in All ({info['shared_2plus_datasets']:,} in 2+)</div>
                </div>
                <div style="background:#FFFFFF; border:1px solid #BBF7D0; border-radius:8px; padding:10px;">
                    <div style="font-size:0.78rem; color:#475569; font-weight:bold;">G-Tail Size (Min / Median / Max) {info_icon("Distribution of active genes/proteins per G-vector after automatic Geometric Elbow detection.")}</div>
                    <div style="font-size:1.2rem; font-weight:800; color:#0F172A; margin-top:4px;">{info['min_tail_len']} / {info['median_tail_len']} / {info['max_tail_len']}</div>
                </div>
                <div style="background:#FFFFFF; border:1px solid #93C5FD; border-radius:8px; padding:10px;">
                    <div style="font-size:0.78rem; color:#1E40AF; font-weight:bold;">Auto Statistical Preview {info_icon("Data-driven L_min, L_max (= max tail), and estimated Bonferroni r_min at the selected alpha. Exact r_min is finalized after mining M candidates.")}</div>
                    <div style="font-size:1.15rem; font-weight:800; color:#1D4ED8; margin-top:4px;">L={auto_l_min_str}&ndash;{info['auto_l_max']} | r{auto_r_min_str} (P<sub>ds</sub>={auto_p_str})</div>
                </div>
                <div style="background:#FFFFFF; border:1px solid #BBF7D0; border-radius:8px; padding:10px;">
                    <div style="font-size:0.78rem; color:#475569; font-weight:bold;">3. Estimated Runtime {info_icon("Estimated wall-clock time to complete candidate ES mining, greedy Set Cover optimization, and R² evaluation.")}</div>
                    <div style="font-size:1.25rem; font-weight:800; color:#15803D; margin-top:4px;">~{info['estimated_time_sec']} sec</div>
                </div>
            </div>
        </div>
        """
    except Exception as e:
        return f"""
        <div style="background:#FEF2F2; border:2px solid #DC2626; border-radius:8px; padding:14px; color:#991B1B; font-weight:bold;">
            [Pre-Check Warning] {html.escape(str(e))}
        </div>
        """


def format_summary_cards_html(summary, min_len, max_len, min_tail_pct=0.5, max_tail_pct=20.0, lang='en'):
    """Builds the KPI summary cards with ⓘ hover tooltips on every metric (representative-only & honest N/A R²)."""
    r2_opt_str = f"{summary['avg_r2_optimal']:.4f}" if summary.get('avg_r2_optimal') is not None else "N/A"
    dr2_str = f"{summary['avg_delta_r2']:.4f}" if summary.get('avg_delta_r2') is not None else "N/A"
    hf_str = f"{summary['high_fidelity_pct']}%" if summary.get('high_fidelity_pct') is not None else "N/A"
    ds_cov = summary.get('datasets_covered', 0)
    ds_tot = summary['total_samples']
    ds_cov_pct = summary.get('datasets_covered_pct', 0.0)
    eff_min_l = summary.get('min_es_length', int(min_len))
    eff_max_l = summary.get('max_es_length', int(max_len))
    eff_r_min = summary.get('min_g_recurrence')
    r_min_str = summary.get('r_min_summary') or (f"&ge;{eff_r_min}" if eff_r_min is not None else "None")
    pmode = summary.get('param_mode', 'Auto')
    lmode = summary.get('length_mode', pmode)
    rmode = summary.get('recurrence_mode', pmode)
    alpha_l = summary.get('alpha_length', summary.get('alpha', 0.05))
    alpha_r = summary.get('alpha_recurrence', summary.get('alpha', 0.05))
    bonf_on = summary.get('use_bonferroni', True)
    bonf_str = "Bonf ON" if bonf_on else "Bonf OFF"
    max_p_ds = summary.get('max_p_ds')
    p_ds_str = f"{max_p_ds:.5f}" if max_p_ds is not None else "N/A"
    stat_note = summary.get('stat_note', '')
    stat_banner_he = f'<div style="background:#FEF3C7; border:1px solid #F59E0B; color:#92400E; padding:9px 12px; border-radius:6px; margin-bottom:12px; font-size:0.86rem;"><strong>הערה סטטיסטית:</strong> {html.escape(stat_note)}</div>' if stat_note else ""
    stat_banner_en = f'<div style="background:#FEF3C7; border:1px solid #F59E0B; color:#92400E; padding:9px 12px; border-radius:6px; margin-bottom:12px; font-size:0.86rem;"><strong>Statistical Notice:</strong> {html.escape(stat_note)}</div>' if stat_note else ""
    if pmode == 'Auto':
        mode_tag_he = f"Auto סטטיסטי (&alpha;<sub>L</sub>={alpha_l}, &alpha;<sub>r</sub>={alpha_r}, {bonf_str})"
        mode_tag_en = f"Auto Statistical (&alpha;<sub>L</sub>={alpha_l}, &alpha;<sub>r</sub>={alpha_r}, {bonf_str})"
    elif pmode == 'Hybrid':
        mode_tag_he = f"משולב (אורך={lmode}, חזרתיות={rmode}, {bonf_str})"
        mode_tag_en = f"Hybrid (Length={lmode}, Recurrence={rmode}, {bonf_str})"
    else:
        mode_tag_he = "Manual (ידני)"
        mode_tag_en = "Manual"

    if lang == 'he':
        return f"""
        <div class="rtl-box" style="direction:rtl; text-align:right; background:#FFFFFF; border:2px solid #0F172A; border-radius:10px; padding:18px; margin:14px 0;">
            <div style="border-bottom:2px solid #CBD5E1; padding-bottom:8px; margin-bottom:14px;">
                <h3 style="margin:0; color:#0F172A; font-size:1.25rem; font-weight:800;">
                    האנליזה הושלמה בהצלחה ({summary['duration_sec']} שניות)
                </h3>
                <p style="margin:4px 0 0 0; color:#334155; font-size:0.88rem;">
                    מצב פרמטרים: <strong>{mode_tag_he}</strong> | טווח אורך ES: <strong>{eff_min_l}&ndash;{eff_max_l}</strong> | סף חזרתיות: <strong>{r_min_str}</strong> | max P<sub>ds</sub>: <strong>{p_ds_str}</strong> | זנבות מרפק גיאומטרי: <strong>{min_tail_pct}%&ndash;{max_tail_pct}%</strong> | מצב כרייה: <strong>{summary.get('mining_mode', 'Standard')}</strong>
                </p>
            </div>
            {stat_banner_he}
            <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(165px, 1fr)); gap:12px;">
                <div style="border:1px solid #CBD5E1; padding:10px; border-radius:8px; background:#F8FAFC;">
                    <div style="font-size:0.76rem; font-weight:bold; color:#475569;">דגימות שכוסו (&ge;1 ES) {info_icon("מספר הדגימות שבהן זוהה לפחות וקטור G מייצג אחד המשויך לחתימת ES מובהקת.")}</div>
                    <div style="font-size:1.35rem; font-weight:800; color:#0F172A;">{ds_cov}/{ds_tot} ({ds_cov_pct}%)</div>
                </div>
                <div style="border:1px solid #CBD5E1; padding:10px; border-radius:8px; background:#F8FAFC;">
                    <div style="font-size:0.76rem; font-weight:bold; color:#475569;">סה"כ וקטורי G {info_icon("סך כל וקטורי התהליכים (G1..Gk) שחולצו מכל הדאטה-סטים.")}</div>
                    <div style="font-size:1.4rem; font-weight:800; color:#0F172A;">{summary['total_g']:,}</div>
                </div>
                <div style="border:1px solid #CBD5E1; padding:10px; border-radius:8px; background:#F8FAFC;">
                    <div style="font-size:0.76rem; font-weight:bold; color:#475569;">חתימות ES מינימליות {info_icon("גודל הסט המינימלי של חתימות סימנים מדויקות (ES) שעמדו בסף החזרתיות r_min.")}</div>
                    <div style="font-size:1.4rem; font-weight:800; color:#1D4ED8;">{summary['es_count']}</div>
                </div>
                <div style="border:1px solid #CBD5E1; padding:10px; border-radius:8px; background:#F8FAFC;">
                    <div style="font-size:0.76rem; font-weight:bold; color:#475569;">כיסוי וקטורים מייצגים {info_icon("אחוז וקטורי ה-G המייצגים שהוקצו בפועל (1:1 ללא סתירות) מתוך סך וקטורי ה-G.")}</div>
                    <div style="font-size:1.4rem; font-weight:800; color:#0F172A;">{summary['coverage_pct']}%</div>
                </div>
                <div style="border:1px solid #CBD5E1; padding:10px; border-radius:8px; background:#F8FAFC;">
                    <div style="font-size:0.76rem; font-weight:bold; color:#475569;">שונות מוסברת (מייצגים) {info_icon("אחוז השונות/האנרגיה המשוקללת המחושבת אך ורק על הווקטורים המייצגים שהוקצו על ידי האלגוריתם.")}</div>
                    <div style="font-size:1.4rem; font-weight:800; color:#0F172A;">{summary['variance_explained_pct']}%</div>
                </div>
                <div style="border:1px solid #CBD5E1; padding:10px; border-radius:8px; background:#F8FAFC;">
                    <div style="font-size:0.76rem; font-weight:bold; color:#475569;">ממוצע R² (מייצגים בלבד) {info_icon("מקדם ההסבר (R²) הממוצע בשחזור הדאטה המקורי תוך שימוש בווקטורי ה-G המייצגים בלבד (N/A אם אין מטריצת L).")}</div>
                    <div style="font-size:1.4rem; font-weight:800; color:#0F172A;">{r2_opt_str}</div>
                </div>
                <div style="border:1px solid #CBD5E1; padding:10px; border-radius:8px; background:#F8FAFC;">
                    <div style="font-size:0.76rem; font-weight:bold; color:#475569;">אובדן דחיסה (ΔR²) {info_icon("ההפרש בין R² מלא לבין R² על הווקטורים המייצגים בלבד. ערך נמוך מ-0.05 מעיד על שחזור באיכות גבוהה.")}</div>
                    <div style="font-size:1.4rem; font-weight:800; color:#0F172A;">{dr2_str}</div>
                </div>
                <div style="border:1px solid #CBD5E1; padding:10px; border-radius:8px; background:#F8FAFC;">
                    <div style="font-size:0.76rem; font-weight:bold; color:#475569;">שיעור שחזור באיכות גבוהה {info_icon("אחוז הדאטה-סטים בעלי מטריצת L שבהם אובדן השחזור (ΔR²) קטן מ-0.05.")}</div>
                    <div style="font-size:1.4rem; font-weight:800; color:#15803D;">{hf_str}</div>
                </div>
            </div>
        </div>
        """

    return f"""
    <div style="background:#FFFFFF; border:2px solid #0F172A; border-radius:10px; padding:18px; margin:14px 0;">
        <div style="border-bottom:2px solid #CBD5E1; padding-bottom:8px; margin-bottom:14px;">
            <h3 style="margin:0; color:#0F172A; font-size:1.25rem; font-weight:800;">
                Execution Complete ({summary['duration_sec']} seconds)
            </h3>
            <p style="margin:4px 0 0 0; color:#334155; font-size:0.88rem;">
                Parameter Mode: <strong>{mode_tag_en}</strong> | ES Length: <strong>{eff_min_l}&ndash;{eff_max_l}</strong> | Recurrence: <strong>{r_min_str}</strong> | max P<sub>ds</sub>: <strong>{p_ds_str}</strong> | Geometric Elbow Tails: <strong>{min_tail_pct}%&ndash;{max_tail_pct}%</strong> | Mining: <strong>{summary.get('mining_mode', 'Standard')}</strong>
            </p>
        </div>
        {stat_banner_en}
        <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(165px, 1fr)); gap:12px;">
            <div style="border:1px solid #CBD5E1; padding:10px; border-radius:8px; background:#F8FAFC;">
                <div style="font-size:0.75rem; font-weight:bold; color:#475569;">DATASETS COVERED (&ge;1 ES) {info_icon("Number of samples with at least one representative G-vector assigned to a recurring ES.")}</div>
                <div style="font-size:1.35rem; font-weight:800; color:#0F172A;">{ds_cov}/{ds_tot} ({ds_cov_pct}%)</div>
            </div>
            <div style="border:1px solid #CBD5E1; padding:10px; border-radius:8px; background:#F8FAFC;">
                <div style="font-size:0.75rem; font-weight:bold; color:#475569;">TOTAL G-VECTORS {info_icon("Total unbalanced biological process vectors (G1..Gk) across all datasets.")}</div>
                <div style="font-size:1.4rem; font-weight:800; color:#0F172A;">{summary['total_g']:,}</div>
            </div>
            <div style="border:1px solid #CBD5E1; padding:10px; border-radius:8px; background:#F8FAFC;">
                <div style="font-size:0.75rem; font-weight:bold; color:#475569;">MINIMAL ES SIGNATURES {info_icon("Number of Exact Sign Signatures (ES) meeting the recurrence threshold r_min selected by the greedy solver.")}</div>
                <div style="font-size:1.4rem; font-weight:800; color:#1D4ED8;">{summary['es_count']}</div>
            </div>
            <div style="border:1px solid #CBD5E1; padding:10px; border-radius:8px; background:#F8FAFC;">
                <div style="font-size:0.75rem; font-weight:bold; color:#475569;">REPRESENTATIVE G COVERAGE {info_icon("Percentage of all G-vectors represented strictly by the 1-to-1 Best-Fit ES assignments.")}</div>
                <div style="font-size:1.4rem; font-weight:800; color:#0F172A;">{summary['coverage_pct']}%</div>
            </div>
            <div style="border:1px solid #CBD5E1; padding:10px; border-radius:8px; background:#F8FAFC;">
                <div style="font-size:0.75rem; font-weight:bold; color:#475569;">EXPLAINED VARIANCE {info_icon("Percentage of total deviation energy w(g) captured strictly by the assigned representative G-vectors.")}</div>
                <div style="font-size:1.4rem; font-weight:800; color:#0F172A;">{summary['variance_explained_pct']}%</div>
            </div>
            <div style="border:1px solid #CBD5E1; padding:10px; border-radius:8px; background:#F8FAFC;">
                <div style="font-size:0.75rem; font-weight:bold; color:#475569;">MEAN OPTIMAL R² {info_icon("Mean determination coefficient (R²) reconstructed strictly from the representative G-vectors (N/A if L-matrix is absent).")}</div>
                <div style="font-size:1.4rem; font-weight:800; color:#0F172A;">{r2_opt_str}</div>
            </div>
            <div style="border:1px solid #CBD5E1; padding:10px; border-radius:8px; background:#F8FAFC;">
                <div style="font-size:0.75rem; font-weight:bold; color:#475569;">COMPRESSION LOSS (ΔR²) {info_icon("Mean difference between full R² and representative-only optimal R². Values < 0.05 indicate near-lossless compression.")}</div>
                <div style="font-size:1.4rem; font-weight:800; color:#0F172A;">{dr2_str}</div>
            </div>
            <div style="border:1px solid #CBD5E1; padding:10px; border-radius:8px; background:#F8FAFC;">
                <div style="font-size:0.75rem; font-weight:bold; color:#475569;">HIGH FIDELITY RATE {info_icon("Percentage of datasets with L-matrix achieving high reconstruction fidelity (compression loss ΔR² < 0.05).")}</div>
                <div style="font-size:1.4rem; font-weight:800; color:#15803D;">{hf_str}</div>
            </div>
        </div>
    </div>
    """


@_hf_gpu_decorator
def execute_pipeline_job(
    uploaded_files,
    min_len=3,
    max_len=8,
    min_tail_pct=0.5,
    max_tail_pct=20.0,
    min_rec=2,
    mining_strategy_input="Auto (Dynamic Load Balancing)",
    lang='en',
    param_mode="Auto",
    alpha=0.05,
    length_mode=None,
    recurrence_mode=None,
    alpha_length=None,
    alpha_recurrence=None,
    use_bonferroni=True,
    exact_subset_limit=3500000,
    run_all_strategies=False,
    strategy="Hybrid Multi-Objective (Variance x Count)",
    progress=gr.Progress(track_tqdm=False)
):
    """
    Executes the greedy Set Cover pipeline with full granular control over:
    - Independent Auto/Manual modes for Signature Length (L_min, L_max) & Recurrence (r_min)
    - Separate alpha_length & alpha_recurrence + optional Bonferroni correction toggle
    - Geometric Elbow tail bounds (min_tail_pct, max_tail_pct) & Exact mining subset limit
    """
    file_list = []
    if uploaded_files:
        if isinstance(uploaded_files, list):
            file_list = [f.name if hasattr(f, 'name') else str(f) for f in uploaded_files]
        else:
            file_list = [uploaded_files.name if hasattr(uploaded_files, 'name') else str(uploaded_files)]

    if not file_list:
        msg = "[שגיאה] לא הועלו קבצים. אנא העלה קבצי Excel (.xlsx) או ארכיון .zip תחילה." if lang == 'he' else "[ERROR] No dataset provided. Please upload Excel spreadsheet(s) (.xlsx) or a .zip archive containing the SA datasets."
        error_html = f"""
        <div style="background:#FEF2F2; border:2px solid #DC2626; border-radius:8px; padding:16px; margin:15px 0; color:#991B1B; font-weight:bold;">
            {msg}
        </div>
        """
        return error_html, "", "", None, None, None, None, None, None, None, None

    # Resolve mining mode string
    str_mode = str(mining_strategy_input)
    if "Exact" in str_mode:
        resolved_mode = "Exact"
    elif "Intersection" in str_mode or "Fast" in str_mode:
        resolved_mode = "Intersection"
    else:
        resolved_mode = "Auto"

    resolved_param_mode = "Manual" if str(param_mode).strip().lower() == "manual" else "Auto"
    eff_len_mode = resolved_param_mode if length_mode is None else ("Manual" if str(length_mode).strip().lower() == "manual" else "Auto")
    eff_rec_mode = resolved_param_mode if recurrence_mode is None else ("Manual" if str(recurrence_mode).strip().lower() == "manual" else "Auto")
    eff_alpha_l = float(alpha if alpha_length is None else alpha_length)
    eff_alpha_r = float(alpha if alpha_recurrence is None else alpha_recurrence)

    def progress_callback(pct, msg):
        if progress:
            progress(pct, desc=msg)

    timestamp = time.strftime('%Y%m%d_%H%M%S')
    output_run_dir = os.path.join('Docs', f"Run_{timestamp}")

    try:
        summary, df_es, df_mat, df_dataset, df_anc = run_user_pipeline(
            file_paths=file_list,
            folder_path=None,
            min_es_length=int(min_len),
            max_es_length=int(max_len),
            min_overlap=2,
            min_g_recurrence=int(min_rec),
            strategy=strategy,
            mining_mode=resolved_mode,
            min_tail_pct=float(min_tail_pct),
            max_tail_pct=float(max_tail_pct),
            param_mode=resolved_param_mode,
            alpha=eff_alpha_l,
            length_mode=eff_len_mode,
            recurrence_mode=eff_rec_mode,
            alpha_length=eff_alpha_l,
            alpha_recurrence=eff_alpha_r,
            use_bonferroni=bool(use_bonferroni),
            exact_subset_limit=int(exact_subset_limit),
            run_all_strategies=bool(run_all_strategies),
            output_dir=output_run_dir,
            progress_callback=progress_callback
        )

        summary_html = format_summary_cards_html(
            summary,
            summary.get('min_es_length', min_len),
            summary.get('max_es_length', max_len),
            float(min_tail_pct),
            float(max_tail_pct),
            lang=lang
        )
        bar_svg_html = generate_es_bar_chart_svg(df_es, lang=lang)
        heatmap_html = generate_conflict_free_heatmap_html(df_mat, df_es, lang=lang)

        return (
            summary_html,
            bar_svg_html,
            heatmap_html,
            df_es,
            df_dataset,
            df_mat,
            summary['opt_es_result_path'],
            summary['html_report_path'],
            summary['zip_bundle_path'],
            summary['anchor_xlsx_path'],
            summary['es_combinations_csv_path']
        )

    except Exception as e:
        import traceback
        err_msg = traceback.format_exc()
        error_html = f"""
        <div style="background:#FEF2F2; border:2px solid #DC2626; border-radius:8px; padding:16px; margin:15px 0;">
            <p style="margin:0 0 8px 0; color:#991B1B !important; font-weight:bold; font-size:1rem;">
                [ERROR] An error occurred during execution:
            </p>
            <pre style="margin:0; background:#FFFFFF; color:#0F172A !important; padding:10px; border-radius:4px; font-size:0.82rem; overflow-x:auto;">{html.escape(str(e))}\n\n{html.escape(err_msg)}</pre>
        </div>
        """
        return error_html, "", "", None, None, None, None, None, None, None, None


def build_app():
    with gr.Blocks(title="SA Minimal ES Discovery Platform") as demo:
        lang_state = gr.State("en")

        # Top Language Selector Bar (Default: English)
        with gr.Row():
            lang_radio = gr.Radio(
                choices=[("English (Default)", "en"), ("עברית (Hebrew)", "he")],
                value="en",
                label="🌐 Platform Language / שפת הפלטפורמה",
                interactive=True
            )

        # Platform Header Banner
        header_html = gr.HTML(get_header_html("en"))

        # =====================================================================
        # STEP 1 (PAGE 1): OVERVIEW, VISUAL ILLUSTRATION, GUIDE & START BUTTON
        # =====================================================================
        with gr.Column(visible=True) as step1_container:
            step1_guide_html = gr.HTML(get_step1_guide_html("en"))

            with gr.Row():
                template_download = gr.File(
                    value=TEMPLATE_FILE if os.path.exists(TEMPLATE_FILE) else None,
                    label="📄 Sample Input Template (Sample_Input_Template.xlsx)",
                    interactive=False
                )
                dict_download = gr.File(
                    value=DICT_FILE if os.path.exists(DICT_FILE) else None,
                    label="📘 Deliverables Data Dictionary (Deliverables_Data_Dictionary.xlsx)",
                    interactive=False
                )

            start_analysis_btn = gr.Button(
                "Start Analysis (Proceed to Step 2) →",
                variant="primary",
                elem_classes=["btn-primary-action"]
            )

        # =====================================================================
        # STEP 2 (PAGE 2): UPLOAD, PRE-CHECK, GREEDY ANALYSIS & VISUAL OUTPUTS
        # =====================================================================
        with gr.Column(visible=False) as step2_container:
            with gr.Row():
                back_to_guide_btn = gr.Button(
                    "← Back to Step 1 (Platform Guide & Illustration)",
                    elem_classes=["btn-secondary-nav"]
                )

            # Part 2A: Upload Datasets
            step2_upload_title = gr.Markdown("### 1. Upload Surprisal Analysis (SA) Datasets")
            upload_input = gr.File(
                label="Upload Excel File(s) (.xlsx / .xls) or .zip Archive (Format A: Gvalues/Lambavalues or Format B: Tail Tables)",
                file_count="multiple",
                file_types=[".xlsx", ".xls", ".zip"]
            )

            # Part 2B: Pre-Flight Dataset Inspection (Auto-triggered on upload)
            precheck_html = gr.HTML(run_precheck_job(None, 0.5, 20.0, 0.05, 0.05, True, lang="en"))

            # Part 2C: Full Granular Execution Parameters + 1-Click Apply Optimal Values
            step2_params_title = gr.Markdown("### 2. Execution Parameters — Full Threshold Control & Optimal Presets")
            (
                p_la_init, p_minl_init, p_maxl_init,
                p_ra_init, p_bonf_init, p_minr_init,
                p_mint_init, p_maxt_init, p_mine_init, p_elim_init
            ) = get_param_headers_html("en")

            with gr.Row():
                apply_optimal_btn = gr.Button(
                    "✨ Apply Optimal Values (Statistical Data-Driven Defaults)",
                    elem_classes=["btn-secondary-nav"]
                )
            optimal_status_html = gr.HTML("")

            # Quick Primary Parameter Row (Clean & Simple at First Glance)
            with gr.Row():
                with gr.Column():
                    sec_len_title = gr.Markdown("#### A. Signature Length (`L_min` – `L_max`)")
                    length_mode_radio = gr.Radio(
                        choices=[
                            ("Auto — Statistical (L_min from alpha_L, L_max = max tail)", "Auto"),
                            ("Manual — Custom Min & Max Length", "Manual")
                        ],
                        value="Auto",
                        label="Signature Length Mode",
                        interactive=True
                    )
                with gr.Column():
                    sec_rec_title = gr.Markdown("#### B. Dataset Recurrence (`r_min(L)` per Length)")
                    rec_mode_radio = gr.Radio(
                        choices=[
                            ("Auto — Per-Length Statistical (Poisson-Binomial + Bonferroni)", "Auto"),
                            ("Manual — Custom Min Dataset Recurrence", "Manual")
                        ],
                        value="Auto",
                        label="Dataset Recurrence Mode",
                        interactive=True
                    )

            with gr.Row(visible=False) as len_manual_row:
                with gr.Column():
                    p_min_len_hdr = gr.HTML(p_minl_init)
                    min_len_input = gr.Number(
                        value=3, minimum=2, maximum=50000, precision=0,
                        show_label=False
                    )
                with gr.Column():
                    p_max_len_hdr = gr.HTML(p_maxl_init)
                    max_len_input = gr.Number(
                        value=8, minimum=2, maximum=50000, precision=0,
                        show_label=False
                    )

            with gr.Row(visible=False) as rec_manual_row:
                with gr.Column():
                    p_min_rec_hdr = gr.HTML(p_minr_init)
                    min_rec_input = gr.Number(
                        value=2, minimum=1, maximum=1000, precision=0,
                        show_label=False
                    )

            # Collapsible Advanced Thresholds Accordion (Full Granular Control without Visual Clutter)
            with gr.Accordion("⚙️ Advanced Threshold Controls (α_L, α_r, Bonferroni, Elbow Tails, Exact Limit & 5-Strategy Benchmark)", open=False) as adv_accordion:
                with gr.Row(visible=True) as len_auto_row:
                    with gr.Column():
                        p_len_alpha_hdr = gr.HTML(p_la_init)
                        alpha_length_input = gr.Number(
                            value=0.05, minimum=0.001, maximum=0.5, step=0.01,
                            show_label=False
                        )
                    with gr.Column():
                        p_rec_alpha_hdr = gr.HTML(p_ra_init)
                        alpha_rec_input = gr.Number(
                            value=0.05, minimum=0.001, maximum=0.5, step=0.01,
                            show_label=False
                        )
                    with gr.Column():
                        p_bonf_hdr = gr.HTML(p_bonf_init)
                        use_bonferroni_chk = gr.Checkbox(
                            value=True,
                            label="Enable Bonferroni Correction (alpha_r / M)"
                        )

                sec_tail_title = gr.Markdown("#### C. Geometric Elbow Tail Bounds, Mining Engine & Strategy Benchmark")
                with gr.Row():
                    with gr.Column():
                        p_min_tail_hdr = gr.HTML(p_mint_init)
                        min_tail_pct_input = gr.Number(
                            value=0.5, minimum=0.1, maximum=15.0, step=0.1,
                            show_label=False
                        )
                    with gr.Column():
                        p_max_tail_hdr = gr.HTML(p_maxt_init)
                        max_tail_pct_input = gr.Number(
                            value=20.0, minimum=1.0, maximum=50.0, step=1.0,
                            show_label=False
                        )
                    with gr.Column():
                        p_mining_hdr = gr.HTML(p_mine_init)
                        mining_strategy_input = gr.Dropdown(
                            choices=[
                                "Auto (Dynamic Load Balancing)",
                                "Force Exact Combinatorial",
                                "Force Fast Intersection Mining"
                            ],
                            value="Auto (Dynamic Load Balancing)",
                            show_label=False
                        )
                    with gr.Column():
                        p_exact_lim_hdr = gr.HTML(p_elim_init)
                        exact_limit_input = gr.Number(
                            value=3500000, minimum=10000, maximum=50000000, step=100000, precision=0,
                            show_label=False
                        )
                with gr.Row():
                    run_all_strat_chk = gr.Checkbox(
                        value=False,
                        label="Run all 5 Anchor Strategies benchmark (off by default for ~5x faster solving; only Hybrid is needed for primary results)"
                    )

            # Run Greedy Set Cover Button
            run_btn = gr.Button(
                "▶ Run Greedy Set Cover Analysis & Generate Deliverables",
                variant="primary",
                elem_classes=["btn-primary-action"]
            )

            # Part 2D: Summary Metrics & Visual Interactive Results
            summary_display = gr.HTML()

            with gr.Tabs():
                with gr.TabItem("📊 Visual Charts & Conflict-Free Heatmap"):
                    chart_es_html = gr.HTML()
                    heatmap_mat_html = gr.HTML()
                with gr.TabItem("📋 Interactive Output Tables"):
                    gr.Markdown("#### Optimal_ES_SetCover (Selected Minimal ES Signatures)")
                    tbl_es = gr.Dataframe(interactive=False)
                    gr.Markdown("#### Per_Dataset_Coverage_and_R2 (Unified Coverage & R² Fidelity per Dataset)")
                    tbl_dataset = gr.Dataframe(interactive=False)
                    gr.Markdown("#### ES_Conflict_Free_Matrix (Datasets × Selected ES Signatures)")
                    tbl_mat = gr.Dataframe(interactive=False)

            # Part 2E: Streamlined Deliverable Downloads with ⓘ Explanations
            deliverables_info_box = gr.HTML(get_deliverables_info_html("en"))

            with gr.Row():
                dl_opt_es = gr.File(label="📄 1. Master Workbook: Optimal_ES_Result.xlsx (5 Streamlined Sheets)")
                dl_html_report = gr.File(label="🌐 2. Visual Summary Report: Analysis_Summary_Report.html")
                dl_zip = gr.File(label="📦 3. All-in-One Bundle: Deliverables_Bundle.zip")

            with gr.Accordion("🔬 Optional / Advanced Downloads (Anchor_Strategies_Comparison.xlsx & Filtered ES_Combinations.csv)", open=False):
                with gr.Row():
                    dl_anchors = gr.File(label="📈 Anchor_Strategies_Comparison.xlsx (5-Strategy Overview)")
                    dl_combos = gr.File(label="📊 ES_Combinations.csv (Recurring 2+ Gs Signatures Only)")

        # =====================================================================
        # EVENT HANDLERS: WIZARD NAVIGATION, LANGUAGE SWITCH, PRE-CHECK & RUN
        # =====================================================================
        start_analysis_btn.click(
            fn=lambda: (gr.update(visible=False), gr.update(visible=True)),
            inputs=[],
            outputs=[step1_container, step2_container]
        )

        back_to_guide_btn.click(
            fn=lambda: (gr.update(visible=True), gr.update(visible=False)),
            inputs=[],
            outputs=[step1_container, step2_container]
        )

        # Independent Auto/Manual visibility toggles
        length_mode_radio.change(
            fn=lambda mode: gr.update(visible=(mode == "Manual")),
            inputs=[length_mode_radio],
            outputs=[len_manual_row]
        )
        rec_mode_radio.change(
            fn=lambda mode: gr.update(visible=(mode == "Manual")),
            inputs=[rec_mode_radio],
            outputs=[rec_manual_row]
        )

        # 1-Click Apply Optimal Values Handler (resets all controls + pre-fills data-driven values if files uploaded)
        def apply_optimal_values(uploaded_files, cur_lang):
            opt_min_l, opt_max_l, opt_min_r = 3, 8, 2
            data_note_en = "All thresholds reset to optimal statistical defaults (Auto L_min/r_min(L), alpha_L=0.05, alpha_r=0.05, Bonferroni=ON, Tails=0.5%-20%, Exact Limit=3,500,000, Fast Single-Strategy)."
            data_note_he = "כל הספים אופסו לערכים הסטטיסטיים האופטימליים (אורך וחזרתיות Auto לפי אורך, alpha_L=0.05, alpha_r=0.05, בונפרוני פעיל, זנבות 0.5%-20%, סף כרייה 3,500,000, פתרון מהיר)."
            if uploaded_files:
                file_list = [f.name if hasattr(f, 'name') else str(f) for f in (uploaded_files if isinstance(uploaded_files, list) else [uploaded_files])]
                try:
                    info = inspect_user_data(
                        file_paths=file_list, min_tail_pct=0.5, max_tail_pct=20.0,
                        alpha_length=0.05, alpha_recurrence=0.05, use_bonferroni=True
                    )
                    opt_min_l = int(info['auto_l_min']) if info.get('auto_l_min') is not None else int(info['suggested_min_len'])
                    opt_max_l = max(opt_min_l, int(info['auto_l_max']))
                    opt_min_r = int(info['auto_r_min_est']) if info.get('auto_r_min_est') is not None else 2
                    data_note_en = (
                        f"Optimal statistical defaults applied AND Manual fields pre-filled from your uploaded data: "
                        f"L={opt_min_l}-{opt_max_l}, est. r_min(L_min)={opt_min_r} (alpha_L=0.05, alpha_r=0.05, Bonferroni=ON, Tails=0.5%-20%)."
                    )
                    data_note_he = (
                        f"הוצבו הערכים הסטטיסטיים האופטימליים, וגם השדות הידניים מולאו לפי הדאטה שהעלית: "
                        f"L={opt_min_l}-{opt_max_l}, r_min משוער={opt_min_r} (alpha_L=0.05, alpha_r=0.05, בונפרוני פעיל, זנבות 0.5%-20%)."
                    )
                except Exception:
                    pass
            pre_html = run_precheck_job(uploaded_files, 0.5, 20.0, 0.05, 0.05, True, lang=cur_lang)
            if cur_lang == 'he':
                banner = f'<div class="rtl-box" style="direction:rtl; text-align:right; background:#EFF6FF; border:1px solid #3B82F6; color:#1E3A8A; padding:8px 12px; border-radius:6px; font-size:0.86rem; margin:6px 0;">✨ {data_note_he}</div>'
            else:
                banner = f'<div style="background:#EFF6FF; border:1px solid #3B82F6; color:#1E3A8A; padding:8px 12px; border-radius:6px; font-size:0.86rem; margin:6px 0;">✨ {data_note_en}</div>'
            return (
                "Auto", gr.update(visible=False),
                0.05, opt_min_l, opt_max_l,
                "Auto", gr.update(visible=False),
                0.05, True, opt_min_r,
                0.5, 20.0, "Auto (Dynamic Load Balancing)", 3500000, False,
                pre_html, banner
            )

        apply_optimal_btn.click(
            fn=apply_optimal_values,
            inputs=[upload_input, lang_state],
            outputs=[
                length_mode_radio, len_manual_row,
                alpha_length_input, min_len_input, max_len_input,
                rec_mode_radio, rec_manual_row,
                alpha_rec_input, use_bonferroni_chk, min_rec_input,
                min_tail_pct_input, max_tail_pct_input, mining_strategy_input, exact_limit_input, run_all_strat_chk,
                precheck_html, optimal_status_html
            ]
        )

        # Pre-check automatically runs when files, tail bounds, alphas, or Bonferroni change
        precheck_inputs = [
            upload_input, min_tail_pct_input, max_tail_pct_input,
            alpha_length_input, alpha_rec_input, use_bonferroni_chk, lang_state
        ]
        for ctrl in [upload_input, min_tail_pct_input, max_tail_pct_input, alpha_length_input, alpha_rec_input, use_bonferroni_chk]:
            ctrl.change(fn=run_precheck_job, inputs=precheck_inputs, outputs=[precheck_html])

        # Language Switcher Handler
        def switch_language(selected_lang, uploaded_files, min_tp, max_tp, a_l, a_r, bonf_v, cur_lmode, cur_rmode):
            p_la, p_minl, p_maxl, p_ra, p_bonf, p_minr, p_mint, p_maxt, p_mine, p_elim = get_param_headers_html(selected_lang)
            pre_html = run_precheck_job(uploaded_files, min_tp, max_tp, a_l, a_r, bonf_v, lang=selected_lang)
            if selected_lang == 'he':
                return (
                    "he",
                    get_header_html("he"),
                    get_step1_guide_html("he"),
                    gr.update(label="📄 הורדת תבנית קלט לדוגמה (Sample_Input_Template.xlsx)"),
                    gr.update(label="📘 הורדת מילון עמודות לקבצי הפלט (Deliverables_Data_Dictionary.xlsx)"),
                    gr.update(value="התחל אנליזה (מעבר לשלב 2) ←"),
                    gr.update(value="→ חזרה לשלב 1 (מדריך ואיור מתודולוגי)"),
                    "### 1. העלאת דאטה-סטים של Surprisal Analysis (SA)",
                    gr.update(label="העלה קבצי Excel (.xlsx / .xls) או ארכיון .zip (פורמט א': Gvalues/Lambavalues או G.xlsx+L.xlsx; פורמט ב': טבלאות Tail)"),
                    pre_html,
                    "### 2. פרמטרי הרצה — שליטה מלאה בכל הספים והצבת ערכים אופטימליים",
                    gr.update(value="✨ הצב ערכים אופטימליים (ברירות מחדל סטטיסטיות לפי הדאטה)"),
                    "#### א. שליטה באורך החתימה (`L_min` – `L_max`)",
                    gr.update(
                        label="מצב קביעת אורך חתימה",
                        choices=[
                            ("אוטומטי — סטטיסטי (גוזר L_min לפי alpha_L ו-L_max = זנב מקסימלי)", "Auto"),
                            ("ידני — בחירת אורך מינימלי ומקסימלי מותאם אישית", "Manual")
                        ],
                        value=cur_lmode
                    ),
                    "#### ב. שליטה בחזרתיות בין דגימות ותיקון בונפרוני (`r_min`)",
                    gr.update(
                        label="מצב קביעת סף חזרתיות",
                        choices=[
                            ("אוטומטי — סטטיסטי (פואסון-בינומי + תיקון בונפרוני אופציונלי)", "Auto"),
                            ("ידני — בחירת מספר דגימות מינימלי מותאם אישית", "Manual")
                        ],
                        value=cur_rmode
                    ),
                    gr.update(label="הפעל תיקון בונפרוני לריבוי השוואות (alpha_r / M)"),
                    gr.update(label="⚙️ הגדרות ספים מתקדמות (alpha_L, alpha_r, בונפרוני, זנבות, סף כרייה והשוואת 5 אסטרטגיות)"),
                    "#### ג. גבולות זנב גיאומטרי, מנוע כרייה והשוואת אסטרטגיות",
                    gr.update(label="הרץ השוואה של כל 5 אסטרטגיות העוגן (כבוי כברירת מחדל — חוסך ~80% מזמן הפתרון)"),
                    p_la, p_minl, p_maxl, p_ra, p_bonf, p_minr, p_mint, p_maxt, p_mine, p_elim,
                    gr.update(value="▶ הרץ אלגוריתם Set Cover חמדן והפק קבצי פלט"),
                    get_deliverables_info_html("he")
                )
            return (
                "en",
                get_header_html("en"),
                get_step1_guide_html("en"),
                gr.update(label="📄 Sample Input Template (Sample_Input_Template.xlsx)"),
                gr.update(label="📘 Deliverables Data Dictionary (Deliverables_Data_Dictionary.xlsx)"),
                gr.update(value="Start Analysis (Proceed to Step 2) →"),
                gr.update(value="← Back to Step 1 (Platform Guide & Illustration)"),
                "### 1. Upload Surprisal Analysis (SA) Datasets",
                gr.update(label="Upload Excel File(s) (.xlsx / .xls) or .zip Archive (Format A: Gvalues/Lambavalues or paired G.xlsx+L.xlsx; Format B: Tail Tables)"),
                pre_html,
                "### 2. Execution Parameters — Full Threshold Control & Optimal Presets",
                gr.update(value="✨ Apply Optimal Values (Statistical Data-Driven Defaults)"),
                "#### A. Signature Length Control (`L_min` – `L_max`)",
                gr.update(
                    label="Signature Length Mode",
                    choices=[
                        ("Auto — Statistical (derives L_min from alpha_L & L_max = max tail)", "Auto"),
                        ("Manual — Custom Min & Max Sequence Length", "Manual")
                    ],
                    value=cur_lmode
                ),
                "#### B. Dataset Recurrence & Multiple-Testing Control (`r_min`)",
                gr.update(
                    label="Dataset Recurrence Mode",
                    choices=[
                        ("Auto — Statistical (Poisson-Binomial DP + optional Bonferroni)", "Auto"),
                        ("Manual — Custom Min Dataset Recurrence", "Manual")
                    ],
                    value=cur_rmode
                ),
                gr.update(label="Enable Bonferroni Correction (alpha_r / M)"),
                gr.update(label="⚙️ Advanced Threshold Controls (α_L, α_r, Bonferroni, Elbow Tails, Exact Limit & 5-Strategy Benchmark)"),
                "#### C. Geometric Elbow Tail Bounds, Mining Engine & Strategy Benchmark",
                gr.update(label="Run all 5 Anchor Strategies benchmark (off by default for ~5x faster solving; only Hybrid is needed for primary results)"),
                p_la, p_minl, p_maxl, p_ra, p_bonf, p_minr, p_mint, p_maxt, p_mine, p_elim,
                gr.update(value="▶ Run Greedy Set Cover Analysis & Generate Deliverables"),
                get_deliverables_info_html("en")
            )

        lang_radio.change(
            fn=switch_language,
            inputs=[
                lang_radio, upload_input, min_tail_pct_input, max_tail_pct_input,
                alpha_length_input, alpha_rec_input, use_bonferroni_chk,
                length_mode_radio, rec_mode_radio
            ],
            outputs=[
                lang_state,
                header_html,
                step1_guide_html,
                template_download,
                dict_download,
                start_analysis_btn,
                back_to_guide_btn,
                step2_upload_title,
                upload_input,
                precheck_html,
                step2_params_title,
                apply_optimal_btn,
                sec_len_title,
                length_mode_radio,
                sec_rec_title,
                rec_mode_radio,
                use_bonferroni_chk,
                adv_accordion,
                sec_tail_title,
                run_all_strat_chk,
                p_len_alpha_hdr, p_min_len_hdr, p_max_len_hdr,
                p_rec_alpha_hdr, p_bonf_hdr, p_min_rec_hdr,
                p_min_tail_hdr, p_max_tail_hdr, p_mining_hdr, p_exact_lim_hdr,
                run_btn,
                deliverables_info_box
            ]
        )

        # Main Execution Button
        run_btn.click(
            fn=execute_pipeline_job,
            inputs=[
                upload_input,
                min_len_input,
                max_len_input,
                min_tail_pct_input,
                max_tail_pct_input,
                min_rec_input,
                mining_strategy_input,
                lang_state,
                length_mode_radio,
                alpha_length_input,
                length_mode_radio,
                rec_mode_radio,
                alpha_length_input,
                alpha_rec_input,
                use_bonferroni_chk,
                exact_limit_input,
                run_all_strat_chk
            ],
            outputs=[
                summary_display,
                chart_es_html,
                heatmap_mat_html,
                tbl_es,
                tbl_dataset,
                tbl_mat,
                dl_opt_es,
                dl_html_report,
                dl_zip,
                dl_anchors,
                dl_combos
            ]
        )

    return demo


def create_web_application():
    return build_app()


if __name__ == '__main__':
    app = build_app()
    app.launch(
        server_name="127.0.0.1",
        server_port=7860,
        inbrowser=True,
        css=CUSTOM_CSS,
        head=HEAD_SCRIPT,
        theme=gr.themes.Default(primary_hue="blue", secondary_hue="slate", neutral_hue="slate")
    )
