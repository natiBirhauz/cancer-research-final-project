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
)
from report_renderer import (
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

    (function initFloatingTooltips() {
        let tipEl = null;
        let activeBadge = null;

        function ensureTip() {
            if (!tipEl || !document.body.contains(tipEl)) {
                tipEl = document.getElementById('sa-floating-tooltip');
                if (!tipEl) {
                    tipEl = document.createElement('div');
                    tipEl.id = 'sa-floating-tooltip';
                    tipEl.setAttribute('role', 'tooltip');
                    document.body.appendChild(tipEl);
                }
            }
            return tipEl;
        }

        function findBadge(ev) {
            if (ev.composedPath) {
                const path = ev.composedPath();
                for (let i = 0; i < path.length; i++) {
                    const node = path[i];
                    if (node && node.classList && node.classList.contains('info-badge')) {
                        return node;
                    }
                }
            }
            return ev.target && ev.target.closest ? ev.target.closest('.info-badge') : null;
        }

        function showTooltip(badge) {
            const text = badge.getAttribute('data-tooltip');
            if (!text) return;
            const el = ensureTip();
            activeBadge = badge;
            const isRtl = !!badge.closest('.rtl-box');
            el.textContent = text;
            el.style.direction = isRtl ? 'rtl' : 'ltr';
            el.style.textAlign = isRtl ? 'right' : 'left';
            el.style.display = 'block';
            el.style.visibility = 'hidden';
            el.style.opacity = '0';
            el.style.left = '0px';
            el.style.top = '0px';

            const rect = badge.getBoundingClientRect();
            const tipW = el.offsetWidth;
            const tipH = el.offsetHeight;
            const vw = window.innerWidth;
            const vh = window.innerHeight;
            const pad = 12;

            let left = rect.left + rect.width / 2 - tipW / 2;
            left = Math.max(pad, Math.min(left, vw - tipW - pad));

            let top = rect.top - tipH - 10;
            if (top < pad) {
                top = rect.bottom + 10;
                if (top + tipH > vh - pad) {
                    top = Math.max(pad, vh - tipH - pad);
                }
            }

            el.style.left = Math.round(left) + 'px';
            el.style.top = Math.round(top) + 'px';
            el.style.visibility = 'visible';
            el.style.opacity = '1';
        }

        function hideTooltip() {
            activeBadge = null;
            if (tipEl) {
                tipEl.style.opacity = '0';
                tipEl.style.visibility = 'hidden';
            }
        }

        document.addEventListener('mouseover', function(ev) {
            const badge = findBadge(ev);
            if (badge) showTooltip(badge);
        }, true);

        document.addEventListener('mouseout', function(ev) {
            const badge = findBadge(ev);
            if (badge && badge === activeBadge) {
                const rel = ev.relatedTarget;
                if (!rel || !badge.contains(rel)) hideTooltip();
            }
        }, true);

        document.addEventListener('focusin', function(ev) {
            const badge = findBadge(ev);
            if (badge) showTooltip(badge);
        }, true);

        document.addEventListener('focusout', function(ev) {
            const badge = findBadge(ev);
            if (badge && badge === activeBadge) hideTooltip();
        }, true);

        document.addEventListener('click', function(ev) {
            const badge = findBadge(ev);
            if (badge) {
                ev.preventDefault();
                ev.stopPropagation();
                if (activeBadge === badge && tipEl && tipEl.style.visibility === 'visible') {
                    hideTooltip();
                } else {
                    showTooltip(badge);
                }
            } else if (activeBadge) {
                hideTooltip();
            }
        }, true);

        window.addEventListener('scroll', hideTooltip, true);
        window.addEventListener('resize', hideTooltip, true);
    })();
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

/* Hover / Click Info Badge (ⓘ) & Viewport-Safe Floating Tooltip */
.info-badge {
    position: relative;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 19px;
    height: 19px;
    border-radius: 50%;
    background: #E0F2FE;
    color: #0369A1 !important;
    font-size: 12px;
    font-weight: bold;
    cursor: help;
    margin: 0 5px;
    border: 1px solid #7DD3FC;
    vertical-align: middle;
    flex-shrink: 0;
    user-select: none;
    outline: none;
}
.info-badge:hover, .info-badge:focus {
    background: #0284C7;
    color: #FFFFFF !important;
    border-color: #0369A1;
}
#sa-floating-tooltip {
    position: fixed;
    z-index: 2147483647;
    display: none;
    visibility: hidden;
    opacity: 0;
    max-width: 320px;
    width: max-content;
    background-color: #0F172A !important;
    color: #FFFFFF !important;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 10px 13px;
    font-size: 0.82rem !important;
    font-weight: 400 !important;
    line-height: 1.5 !important;
    box-shadow: 0 10px 28px rgba(15, 23, 42, 0.35);
    pointer-events: none;
    transition: opacity 0.14s ease;
    white-space: normal;
    word-wrap: break-word;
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

/* Parameter label header cards & BiDi-safe inline code */
.param-header {
    font-size: 0.9rem;
    font-weight: 700;
    color: #0F172A;
    margin-bottom: 2px;
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 2px;
}
.rtl-box code, .param-header code {
    direction: ltr;
    unicode-bidi: isolate;
    display: inline-block;
    background: #F1F5F9;
    padding: 1px 5px;
    border-radius: 4px;
    font-size: 0.86em;
    color: #0F172A;
}
.rtl-box .ltr-span, .param-header .ltr-span {
    direction: ltr;
    unicode-bidi: isolate;
    display: inline-block;
}
"""


def build_illustration_svg(lang='en'):
    """
    Returns an inline SVG illustration demonstrating how multiple SA datasets
    with shared genes/proteins are compressed into a minimal set of Exact Sign Signatures (ES).
    """
    if lang == 'he':
        t_title = "המחשת התהליך: מדגימות נפרדות לסט חתימות מינימלי ומשותף"
        b1_title = "1. דגימות לאחר פירוק"
        b1_sub = "חלבונים משותפים ותהליכי פעילות"
        b2_title = "2. כריית חתימות וסינון"
        b2_sub = "אחידות סימנים וסינון סטטיסטי"
        b3_title = "3. בחירת סט מינימלי"
        b3_sub = "התאמה חד-ערכית ובקרת שחזור"
        m_direct = "התאמה ישרה: אותו כיוון סימנים"
        m_inv = "התאמה הפוכה: כל הסימנים הפוכים"
        m_zero = "הכלה מלאה, אפס סתירות, 1-ל-1 בדגימה"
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
    """Renders an ⓘ icon backed by the viewport-safe fixed floating tooltip (never clipped by containers)."""
    safe_tip = html.escape(tooltip_text, quote=True)
    return f'<span class="info-badge" tabindex="0" data-tooltip="{safe_tip}" aria-label="{safe_tip}">i</span>'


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
                שלב 1: איך המערכת עובדת? (הסבר ברור ופשוט של התהליך)
            </h2>
            <p style="font-size:0.96rem; line-height:1.7; color:#1E293B;">
                מטרת המערכת היא למצוא <strong>דפוסי משתנים (חלבונים או גנים) שחוזרים על עצמם</strong> על פני דגימות רבות שעברו
                ניתוח <strong>Surprisal Analysis (SA)</strong>. בכל דגימה יש סדרה של רכיבים בלתי תלויים
                (וקטורי <strong>G1, G2, ..., Gk</strong>). המערכת מסננת את המשתנים הפעילים בכל רכיב, מאתרת אילו
                צירופים מופיעים באופן אמיתי ולא במקרה, ובונה <strong>מילון מצומצם ונקי של חתימות (ES)</strong> שמאפשר
                להשוות בין כל הדגימות בצורה אחידה.
            </p>

            {svg_illust}

            <!-- פירוט ברור ופשוט של 6 השלבים: מה עושים ולמה -->
            <div style="margin:20px 0; border:1px solid #E2E8F0; border-radius:8px; padding:16px; background:#F8FAFC;">
                <h3 style="margin:0 0 14px 0; font-size:1.1rem; color:#0F172A; border-bottom:1px solid #CBD5E1; padding-bottom:6px;">
                    🔬 שלבי האלגוריתם - מה נעשה בכל שלב ולמה הוא נחוץ
                </h3>

                <div style="display:grid; grid-template-columns:1fr; gap:12px;">
                    <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                        <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#1E3A8A;">
                            1. זיהוי המשתנים הפעילים בכל רכיב (מרפק גיאומטרי) וחישוב משקל השונות
                        </h4>
                        <p style="margin:0; font-size:0.89rem; line-height:1.65; color:#334155;">
                            <strong>מה נעשה:</strong> לכל וקטור G ממיינים את הערכים מהנמוך לגבוה, מפרידים באפס בין ערכים שליליים (<code>G-</code>) לחיוביים (<code>G+</code>), ומזהים את <strong>נקודת הברך (המרפק הגיאומטרי)</strong>, שבה העקומה "נשברת" בחדות בין ערכי הרקע שקרובים לאפס לבין המשתנים הבולטים בקצוות ("הזנבות", בטווח 0.5%-20% בכל צד). לכל וקטור מחושב גם משקל השונות היחסי שלו בדגימה: <code>w(g) = ||L||² / &Sigma;||L||²</code>.<br>
                            <strong>למה זה שם:</strong> כך שומרים רק את המשתנים שבאמת מובילים את הרכיב, וגודל הזנב מתאים את עצמו אוטומטית לכל דגימה ולכל פאנל (מ-10 משתנים ועד אלפים).
                        </p>
                    </div>

                    <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                        <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#0284C7;">
                            2. אחידות כיוון הסימנים (נרמול קנוני)
                        </h4>
                        <p style="margin:0; font-size:0.89rem; line-height:1.65; color:#334155;">
                            <strong>מה נעשה:</strong> מסדרים את שמות המשתנים בכל חתימה לפי סדר אלפביתי; אם למשתנה הראשון יש סימן שלילי (<code>-</code>), הופכים את כל הסימנים בחתימה.<br>
                            <strong>למה זה שם:</strong> בפירוק מתמטי של SA מתקיים <code>G &times; Lᵀ = (-G) &times; (-L)ᵀ</code>, כלומר חתימה <code>A(+) B(-)</code> והיפוכה <code>A(-) B(+)</code> מייצגות בדיוק את אותו הדפוס רק בכיוון הפוך. הנרמול מבטיח שהאלגוריתם יאחד אותן לחתימה אחת ולא יספור אותן פעמיים.
                        </p>
                    </div>

                    <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                        <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#0F766E;">
                            3. קביעת אורך חתימה מינימלי ומקסימלי לפי הדאטה (L<sub>min</sub> ו-L<sub>max</sub>)
                        </h4>
                        <p style="margin:0; font-size:0.89rem; line-height:1.65; color:#334155;">
                            <strong>מה נעשה:</strong> עבור כל אורך אפשרי (2, 3, 4 וכו'), המערכת מחשבת מה הסיכוי שחתימה אקראית תתאים לגמרי לווקטור G בדגימה סתם במקרה, ובוחרת את האורך הקצר ביותר <code>L<sub>min</sub></code> שבו הסיכוי המרבי קטן מרמת המובהקות <code>&alpha;<sub>L</sub></code> (ברירת מחדל 5%). האורך המקסימלי <code>L<sub>max</sub></code> נקבע לגודל הזנב הגדול ביותר בדאטה.<br>
                            <strong>למה זה שם:</strong> חתימות קצרות מדי מופיעות במקרה גם בנתונים אקראיים; חישוב זה מבטיח שמתמקדים רק באורכים בעלי משמעות סטטיסטית אמיתית (ניתן גם להגדיר אורך ידנית).
                        </p>
                    </div>

                    <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                        <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#475569;">
                            4. כריית חתימות מועמדות וסינון חזרתיות מותנה לכל אורך (r<sub>min</sub>)
                        </h4>
                        <p style="margin:0; font-size:0.89rem; line-height:1.65; color:#334155;">
                            <strong>מה נעשה:</strong> המנוע אוסף את כל החתימות המועמדות (במנייה מלאה ומדויקת עד תקרת 3.5 מיליון צירופים, או בכריית חיתוכים מהירה במערכים גדולים). לאחר מכן, עבור <strong>כל אורך חתימה בנפרד</strong>, המערכת מחשבת בכמה דגימות חתימה אקראית צפויה להופיע במקרה (באמצעות <strong>התפלגות פואסון-בינומי מותנית</strong>, בהינתן שהחתימה הופיעה לפחות פעם אחת) ומפעילה <strong>תיקון בונפרוני</strong> (חלוקת <code>&alpha;<sub>r</sub></code> במספר המועמדים <code>M</code>) לקביעת הסף <code>r<sub>min</sub>(L)</code>.<br>
                            <strong>למה זה שם:</strong> כשסורקים אלפי או מיליוני חתימות מועמדות, חלקן יחזרו בכמה דגימות סתם ממזל. הסינון הסטטיסטי חוסם רעש אקראי, ובמקביל מאפשר לחתימות ארוכות ונדירות לעבור גם במספר דגימות נמוך יותר מחתימות קצרות.
                        </p>
                    </div>

                    <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                        <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#059669;">
                            5. בחירת הסט המינימלי בהתאמה 1-ל-1 ובחירת הנציג המתאים ביותר (Best-Fit)
                        </h4>
                        <p style="margin:0; font-size:0.89rem; line-height:1.65; color:#334155;">
                            <strong>מה נעשה:</strong> חתימה מתאימה לווקטור G רק בהכלה מלאה (100%) ובאותו כיוון (ישר <code>+</code> או הפוך <code>-</code>), ללא ערבוב בין וקטורים שונים באותה דגימה. בכל צעד נבחרת החתימה שממקסמת את הציון המשולב (<code>Score = [&Sigma; w(g)] &times; &radic;|דגימות חדשות|</code>) בעזרת עדכון מצטבר מהיר (Dirty-Set Heap). אם חתימה מתאימה לשני וקטורי G פנויים באותה דגימה, נבחר הווקטור בעל ההתאמה ההדוקה ביותר (<strong>Best-Fit</strong>). כל חתימה משויכת לכל היותר לווקטור אחד בכל דגימה, וכל וקטור משויך לחתימה אחת בלבד.<br>
                            <strong>למה זה שם:</strong> וקטורי ה-G באותה דגימה הם רכיבים בלתי תלויים, ולכן התאמה חד-ערכית (1-ל-1) מונעת כפילויות וסתירות ומייצרת מילון קומפקטי ונקי.
                        </p>
                    </div>

                    <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                        <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#7C3AED;">
                            6. מדידת כיסוי ודיוק שחזור (R²) על המייצגים בלבד והצמדת הרחבות ארוכות
                        </h4>
                        <p style="margin:0; font-size:0.89rem; line-height:1.65; color:#334155;">
                            <strong>מה נעשה:</strong> בסיום האלגוריתם מחושבים אחוז הדגימות והווקטורים שכוסו, אחוז השונות שנתפסה ומדד השחזור <code>R²</code>, אך ורק לפי הווקטורים המייצגים שהוקצו בפועל (אם הועלו טבלאות זנבות ללא מטריצת <code>L</code>, מוצג <code>N/A</code>). בנוסף מוצמדות לכל חתימת ליבה גם ההרחבות הארוכות המובהקות שלה (<code>Longer_Extensions</code>).<br>
                            <strong>למה זה שם:</strong> כדי לתת מדידה הוגנת של כמה מהמידע המקורי נשמר לאחר הצמצום, בלי להסתיר דפוסים ארוכים יותר שקיימים בחלק מהדגימות.
                        </p>
                    </div>
                </div>
            </div>

            <!-- מילון מושגים קצר בשפה פשוטה -->
            <div style="margin:16px 0; border:1px solid #BFDBFE; border-radius:8px; padding:16px; background:#EFF6FF;">
                <h3 style="margin:0 0 12px 0; font-size:1.05rem; color:#1E3A8A; border-bottom:1px solid #93C5FD; padding-bottom:6px;">
                    📖 מושגים סטטיסטיים ומתמטיים בשפה פשוטה
                </h3>
                <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(290px, 1fr)); gap:10px; font-size:0.86rem; line-height:1.55; color:#1E293B;">
                    <div style="background:#FFFFFF; border:1px solid #DBEAFE; border-radius:6px; padding:10px;">
                        <strong>מרפק גיאומטרי (Geometric Elbow):</strong> שיטה למציאת "נקודת הברך" בעקומה ממוינת, שבה הערכים קופצים בחדות מאזור הרקע (קרוב ל-0) אל הקצוות הפעילים.
                    </div>
                    <div style="background:#FFFFFF; border:1px solid #DBEAFE; border-radius:6px; padding:10px;">
                        <strong>התפלגות פואסון-בינומי מותנית (Conditional Poisson-Binomial):</strong> חישוב מדויק של הסיכוי שמאורע יקרה לפחות <em>r</em> פעמים על פני דגימות שונות בהינתן שהופיע לפחות פעם אחת, גם כשלכל דגימה סיכוי מקרי מעט שונה.
                    </div>
                    <div style="background:#FFFFFF; border:1px solid #DBEAFE; border-radius:6px; padding:10px;">
                        <strong>תיקון בונפרוני (Bonferroni &divide; M):</strong> כשבודקים אלפי או מיליוני חתימות במקביל, חלקן ייראו "טובות" סתם ממזל (כמו למלא מיליון כרטיסי לוטו). חלוקת רמת המובהקות <code>&alpha;</code> במספר הבדיקות <code>M</code> מעלה את הרף כדי לסנן צירופי מקרים.
                    </div>
                    <div style="background:#FFFFFF; border:1px solid #DBEAFE; border-radius:6px; padding:10px;">
                        <strong>אורתוגונליות והתאמה 1-ל-1:</strong> כל וקטור G בדגימה מתאר רכיב בלתי תלוי. לכן חתימת ES משויכת לווקטור אחד בלבד בכל דגימה, וכל וקטור מקבל חתימה אחת בלבד, בלי לערבב משתנים משני וקטורים שונים.
                    </div>
                    <div style="background:#FFFFFF; border:1px solid #DBEAFE; border-radius:6px; padding:10px;">
                        <strong>רמת מובהקות (&alpha;<sub>L</sub>, &alpha;<sub>r</sub>):</strong> הסיכוי המקסימלי לטעות שאנחנו מוכנים לקבל (ברירת מחדל <code>0.05</code> = 5%). ככל שהמספר קטן יותר, הסינון מחמיר יותר.
                    </div>
                    <div style="background:#FFFFFF; border:1px solid #DBEAFE; border-radius:6px; padding:10px;">
                        <strong>מדד R² ואובדן דחיסה (&Delta;R²):</strong> <code>R²</code> מודד בין 0 ל-1 כמה טוב הדאטה משוחזר מהחתימות שנבחרו. <code>&Delta;R²</code> הוא ההפרש מול השחזור המלא, וככל שהוא קרוב יותר ל-0 הדחיסה איכותית יותר.
                    </div>
                </div>
            </div>

            <div style="display:grid; grid-template-columns:1fr 1fr; gap:16px; margin-top:16px;">
                <div style="border:1px solid #CBD5E1; border-radius:8px; padding:14px; background:#F8FAFC;">
                    <h3 style="margin:0 0 8px 0; font-size:1.05rem; color:#0F172A;">📂 אילו קבצי קלט נתמכים?</h3>
                    <ul style="padding-right:18px; margin:0; font-size:0.9rem; line-height:1.65;">
                        <li><strong>פורמט א' (מטריצות SA מלאות – Gvalues/Lambavalues או זוגות G.xlsx + L.xlsx):</strong> מפעיל זיהוי זנבות אוטומטי במרפק גיאומטרי ומחשב במדויק משקלי שונות ו-R².</li>
                        <li><strong>פורמט ב' (טבלאות זנבות – Tail Tables):</strong> קובץ Excel עם עמודות <code>G1+, G1-, G2+, G2-...</code> המפרטות את הסמנים הפעילים בכל זנב.</li>
                        <li>ניתן להעלות מספר קבצי Excel יחד או קובץ <code>.zip</code> המכיל תיקיות של דאטה-סטים (קבצים לא רלוונטיים מדולגים אוטומטית).</li>
                    </ul>
                </div>
                <div style="border:1px solid #CBD5E1; border-radius:8px; padding:14px; background:#F8FAFC;">
                    <h3 style="margin:0 0 8px 0; font-size:1.05rem; color:#0F172A;">🚀 מה עושים בשלב הבא (שלב 2)?</h3>
                    <ol style="padding-right:18px; margin:0; font-size:0.9rem; line-height:1.65;">
                        <li><strong>העלאת הקבצים ובדיקה מקדימה (Pre-Check):</strong> סקירה מיידית של מספר הדגימות, וקטורי ה-G, הסמנים המשותפים והפרמטרים הסטטיסטיים שהומלצו אוטומטית.</li>
                        <li><strong>אישור פרמטרים והרצה:</strong> ברירת המחדל היא מצב אוטומטי אופטימלי; בלחיצה ניתן גם לפתוח את "הגדרות ספים מתקדמות" לשליטה מלאה בכל פרמטר.</li>
                        <li><strong>צפייה והורדה:</strong> גרף כיסוי חתימות, מפת חום (Heatmap), טבלאות אינטראקטיביות, דוח HTML וחבילת Excel מוכנה להורדה.</li>
                    </ol>
                </div>
            </div>
        </div>
        """

    return f"""
    <div style="background:#FFFFFF; border:1px solid #CBD5E1; border-radius:10px; padding:22px; margin-bottom:14px;">
        <h2 style="margin-top:0; color:#0F172A; border-bottom:2px solid #0F172A; padding-bottom:8px;">
            Step 1: How the Platform Works (Clear Step-by-Step Guide)
        </h2>
        <p style="font-size:0.96rem; line-height:1.7; color:#1E293B;">
            This platform identifies <strong>recurring protein or gene sign patterns</strong> across multiple datasets
            decomposed via <strong>Surprisal Analysis (SA)</strong>. Each sample contains independent biological
            processes (<strong>G1, G2, ..., Gk</strong>). The pipeline extracts active markers per process, filters out
            patterns that could appear purely by chance, and builds a <strong>compact, conflict-free dictionary of
            Exact Sign Signatures (ES)</strong> so all samples can be compared in one unified space.
        </p>

        {svg_illust}

        <!-- Clear 6-Step Explanation: What & Why -->
        <div style="margin:20px 0; border:1px solid #E2E8F0; border-radius:8px; padding:16px; background:#F8FAFC;">
            <h3 style="margin:0 0 14px 0; font-size:1.1rem; color:#0F172A; border-bottom:1px solid #CBD5E1; padding-bottom:6px;">
                🔬 Algorithmic Steps — What Happens &amp; Why It Matters
            </h3>

            <div style="display:grid; grid-template-columns:1fr; gap:12px;">
                <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                    <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#1E3A8A;">
                        1. Active Tail Detection (Geometric Elbow) &amp; Process Weighting
                    </h4>
                    <p style="margin:0; font-size:0.89rem; line-height:1.65; color:#334155;">
                        <strong>What it does:</strong> Each G-vector is sorted from lowest to highest, split at zero into negative (<code>G-</code>) and positive (<code>G+</code>) sides, and partitioned at the <strong>geometric elbow</strong> — the sharpest bend separating quiet near-zero markers from the strongest active markers ("tails"). Each vector also receives its relative importance weight <code>w(g) = ||L||² / &Sigma;||L||²</code>.<br>
                        <strong>Why it is here:</strong> It focuses strictly on the markers driving each biological process and adapts automatically to any panel size (from 10 proteins to thousands of genes).
                    </p>
                </div>

                <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                    <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#0284C7;">
                        2. Sign-Direction Standardization (Canonical Normalization)
                    </h4>
                    <p style="margin:0; font-size:0.89rem; line-height:1.65; color:#334155;">
                        <strong>What it does:</strong> Markers in each signature are sorted alphabetically; if the first marker has a negative sign (<code>-</code>), every sign in the signature is flipped.<br>
                        <strong>Why it is here:</strong> In SA/SVD, <code>G &times; Lᵀ = (-G) &times; (-L)ᵀ</code> — so <code>A(+) B(-)</code> and <code>A(-) B(+)</code> represent the exact same biological relationship with reversed orientation. Standardization ensures they are unified rather than double-counted.
                    </p>
                </div>

                <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                    <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#0F766E;">
                        3. Data-Driven Signature Length Bounds (L<sub>min</sub> &amp; L<sub>max</sub>)
                    </h4>
                    <p style="margin:0; font-size:0.89rem; line-height:1.65; color:#334155;">
                        <strong>What it does:</strong> For each candidate length (2, 3, 4...), the platform calculates the probability that a random signature matches a sample by luck, and selects the shortest length <code>L<sub>min</sub></code> whose worst-case chance match stays at or below <code>&alpha;<sub>L</sub></code> (default 5%). The upper bound <code>L<sub>max</sub></code> equals the largest tail in the data.<br>
                        <strong>Why it is here:</strong> Very short patterns occur frequently by pure coincidence; this step guarantees focus on informative signature lengths (Manual override is also available).
                    </p>
                </div>

                <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                    <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#475569;">
                        4. Candidate Mining &amp; Conditional Per-Length Recurrence Filtering (r<sub>min</sub>)
                    </h4>
                    <p style="margin:0; font-size:0.89rem; line-height:1.65; color:#334155;">
                        <strong>What it does:</strong> The engine mines recurring candidates (exact combinatorial search up to 3.5M subsets, or fast sign-consistent intersections on large panels). Then, for <strong>each length separately</strong>, it calculates chance recurrence using the <strong>conditional Poisson-Binomial distribution</strong> (given X &ge; 1) and applies <strong>Bonferroni correction</strong> (<code>&alpha;<sub>r</sub> / M</code>) to derive <code>r<sub>min</sub>(L)</code>.<br>
                        <strong>Why it is here:</strong> When scanning thousands or millions of candidates, some repeat purely by luck. Per-length conditional filtering rejects random noise while allowing rare, longer signatures to qualify fairly.
                    </p>
                </div>

                <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                    <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#059669;">
                        5. Strict 1-to-1 Orthogonal Matching, Best-Fit Representative &amp; Greedy Set Cover
                    </h4>
                    <p style="margin:0; font-size:0.89rem; line-height:1.65; color:#334155;">
                        <strong>What it does:</strong> A signature matches a G-vector only if <strong>100%</strong> of its markers appear in that single G-vector with consistent signs (all Direct <code>+</code> or all Inverse <code>-</code>). Each step chooses the signature maximizing <code>Score = [&Sigma; w(g)] &times; &radic;|New Samples|</code> via an exact incremental Dirty-Set max-heap. If a signature matches multiple free G-vectors in the same sample, the tightest match wins (<strong>Best-Fit</strong>). Each signature claims at most one G-vector per sample, and each G-vector belongs to at most one signature.<br>
                        <strong>Why it is here:</strong> G-vectors within a sample are independent components; strict 1-to-1 assignment eliminates conflicts and builds a clean, compact signature dictionary.
                    </p>
                </div>

                <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:12px;">
                    <h4 style="margin:0 0 4px 0; font-size:0.98rem; color:#7C3AED;">
                        6. Representative-Only Quality &amp; Reconstruction Metrics (R²) + Longer Extensions
                    </h4>
                    <p style="margin:0; font-size:0.89rem; line-height:1.65; color:#334155;">
                        <strong>What it does:</strong> Sample coverage, explained variance, and reconstruction accuracy <code>R²</code> are computed strictly from the representative G-vectors actually assigned by the solver (reporting <code>N/A</code> transparently if tail-only files without an <code>L</code>-matrix were uploaded). Statistically significant longer extensions (<code>L &gt; L_core</code>) are also attached to each selected ES.<br>
                        <strong>Why it is here:</strong> Gives an honest, quantitative check of how faithfully the selected signatures capture the original data while surfacing deeper multi-marker patterns.
                    </p>
                </div>
            </div>
        </div>

        <!-- Plain-Language Glossary Box -->
        <div style="margin:16px 0; border:1px solid #BFDBFE; border-radius:8px; padding:16px; background:#EFF6FF;">
            <h3 style="margin:0 0 12px 0; font-size:1.05rem; color:#1E3A8A; border-bottom:1px solid #93C5FD; padding-bottom:6px;">
                📖 Key Concepts Explained in Plain Language
            </h3>
            <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(290px, 1fr)); gap:10px; font-size:0.86rem; line-height:1.55; color:#1E293B;">
                <div style="background:#FFFFFF; border:1px solid #DBEAFE; border-radius:6px; padding:10px;">
                    <strong>Geometric Elbow:</strong> Finds the natural "knee" bend in a sorted list of values — the exact point where strong active markers separate from quiet near-zero background values.
                </div>
                <div style="background:#FFFFFF; border:1px solid #DBEAFE; border-radius:6px; padding:10px;">
                    <strong>Poisson-Binomial Distribution:</strong> Calculates the exact probability of seeing at least <em>r</em> random matches across samples when each sample has its own slightly different chance of a lucky match (like flipping coins with different probabilities).
                </div>
                <div style="background:#FFFFFF; border:1px solid #DBEAFE; border-radius:6px; padding:10px;">
                    <strong>Bonferroni Correction (&divide; M):</strong> When testing thousands or millions of patterns at once, some will look good purely by chance (like buying a million lottery tickets). Dividing <code>&alpha;</code> by the number of tests <code>M</code> raises the bar so false positives are filtered out.
                </div>
                <div style="background:#FFFFFF; border:1px solid #DBEAFE; border-radius:6px; padding:10px;">
                    <strong>Orthogonal 1-to-1 Matching:</strong> Each G-vector in a sample is an independent process, so an ES maps to at most one G-vector per sample, and each G-vector maps to at most one ES — never mixing markers across two G-vectors in the same sample.
                </div>
                <div style="background:#FFFFFF; border:1px solid #DBEAFE; border-radius:6px; padding:10px;">
                    <strong>Significance Level (&alpha;<sub>L</sub>, &alpha;<sub>r</sub>):</strong> Maximum false-positive probability allowed (default <code>0.05</code> = 5%). Lower values enforce stricter statistical filtering.
                </div>
                <div style="background:#FFFFFF; border:1px solid #DBEAFE; border-radius:6px; padding:10px;">
                    <strong>R² &amp; Compression Loss (&Delta;R²):</strong> <code>R²</code> (0 to 1) measures how well the selected signatures reconstruct the original data. <code>&Delta;R²</code> is the drop relative to full reconstruction — closer to 0 means higher fidelity.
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
                    <li><strong>Upload &amp; Pre-Flight Check:</strong> Instantly inspects your files and displays datasets, G-vectors, shared markers, and automatically derived statistical parameters.</li>
                    <li><strong>Confirm Parameters &amp; Run:</strong> Optimal statistical defaults are active out of the box; expand "Advanced Threshold Controls" anytime for granular control over every threshold.</li>
                    <li><strong>Explore &amp; Download:</strong> View interactive ES coverage charts, Conflict-Free Heatmaps, searchable tables, standalone HTML report, and Master Excel workbook.</li>
                </ol>
            </div>
        </div>
    </div>
    """


def get_param_headers_html(lang='en'):
    """Returns rich HTML labels with detailed ⓘ hover tooltips explaining what each control does and why its default is recommended."""
    if lang == 'he':
        p_len_alpha = f'<div class="param-header rtl-box" style="direction:rtl;">רמת מובהקות לאורך חתימה (&alpha;<sub>L</sub>) {info_icon("פעיל במצב אורך אוטומטי (כבוי במצב ידני). בוחר את האורך הקצר ביותר L_min שבו הסיכוי שחתימה אקראית תתאים לדגימה סתם במקרה קטן מ-alpha_L (max P_ds <= alpha_L). למה 0.05 מומלץ? זהו הסטנדרט הסטטיסטי המקובל (5% טעות) שנמצא יציב ברגישות ובדיקות דמה. ערך נמוך יותר (למשל 0.01) דורש חתימות ארוכות ומחמירות יותר; ערך גבוה יותר מאפשר חתימות קצרות יותר.")}</div>'
        p_min_len = f'<div class="param-header rtl-box" style="direction:rtl;">אורך חתימה מינימלי (Min Length / L<sub>min</sub>) {info_icon("מספר החלבונים או הגנים המינימלי בחתימת ES אחת (במצב ידני). למה מומלץ מצב אוטומטי? חתימה קצרה מדי (למשל 2) חוזרת במקרה גם על רעש, בעוד חתימה ארוכה מדי מקטינה כיסוי. לחיצה על הצב ערכים אופטימליים ממלאת כאן את L_min שחושב מהדאטה שלך.")}</div>'
        p_max_len = f'<div class="param-header rtl-box" style="direction:rtl;">אורך חתימה מקסימלי (Max Length / L<sub>max</sub>) {info_icon("מספר החלבונים או הגנים המקסימלי בחתימת ES אחת (במצב ידני). למה במצב אוטומטי זה שווה לגודל הזנב הגדול ביותר בדאטה (max_tail)? כדי שלא נגביל שרירותית חתימות ביולוגיות ארוכות ומדויקות.")}</div>'
        p_rec_alpha = f'<div class="param-header rtl-box" style="direction:rtl;">רמת מובהקות לחזרתיות (&alpha;<sub>r</sub>) {info_icon("פעיל במצב חזרתיות אוטומטי (כבוי במצב ידני). נשאר פעיל גם כשבונפרוני כבוי — אז הבדיקה משווה ישירות מול alpha_r במקום alpha_r/M. קובע לכל אורך L בכמה דגימות חתימה חייבת להופיע כדי שלא תיחשב מקרית (פואסון-בינומי מותנה). למה 0.05 מומלץ? מאזן בין 0 חתימות שווא על רעש אקראי לבין שמירה על דפוסים אמיתיים.")}</div>'
        p_bonf = f'<div class="param-header rtl-box" style="direction:rtl;">תיקון בונפרוני <span class="ltr-span">(Bonferroni &divide; M)</span> {info_icon("פעיל במצב חזרתיות אוטומטי (כבוי במצב ידני). כשבודקים אלפי או מיליוני חתימות יחד, חלקן חוזרות ממזל (כמו למלא מיליון כרטיסי לוטו). למה מומלץ פעיל? מחלק את alpha_r במספר החתימות שנבדקו (M) ומונע טעויות חיוביות כוזבות. כשכבוי: alpha_r עדיין פעיל ונבדק ישירות (ללא חלוקה ב-M) לחקירה גישושית מקלה יותר.")}</div>'
        p_min_rec = f'<div class="param-header rtl-box" style="direction:rtl;">חזרתיות מינימלית בין דגימות (Min Recurrence / r<sub>min</sub>) {info_icon("מספר הדגימות השונות המינימלי שבהן חתימת ES חייבת להופיע (במצב ידני, לכל היותר וקטור G אחד לכל דגימה). האלגוריתם עוצר כשאין עוד חתימה שמופיעה בלפחות r_min דגימות. ערך נמוך (2) נותן כיסוי גישושי מקסימלי; ערך גבוה משאיר רק דפוסי ליבה חוצי-דגימות.")}</div>'
        p_min_tail = f'<div class="param-header rtl-box" style="direction:rtl;">אחוז זנב מינימלי (Min Tail %) {info_icon("חסם תחתון באחוזים לכל צד של הזנב (חיובי ושלילי בנפרד) במרפק הגיאומטרי האוטומטי. למה 0.5% מומלץ? זהו ערך המעבדה המבטיח שבכל וקטור G יישמרו לפחות הסמנים הקיצוניים ביותר (לפחות חלבון אחד בכל צד) בלי לדלל את הזנב.")}</div>'
        p_max_tail = f'<div class="param-header rtl-box" style="direction:rtl;">אחוז זנב מקסימלי (Max Tail %) {info_icon("חסם עליון באחוזים לכל צד של הזנב במרפק הגיאומטרי האוטומטי. למה 20.0% מומלץ? זהו ערך המעבדה המונע מהזנב להתרחב לתוך רעש הרקע שקרוב לאפס. ערך נמוך יותר יוצר זנבות קצרים וממוקדים יותר.")}</div>'
        p_mining = f'<div class="param-header rtl-box" style="direction:rtl;">אסטרטגיית כריית חתימות (Mining Strategy) {info_icon("Auto (מומלץ): מחשב את מספר הצירופים הכולל sum C(|G|, k); עד תקרת הבטיחות של 3,500,000 צירופים מריץ מנייה קומבינטורית מלאה ומדויקת (לוקח מתחת ל-4 שניות ומתחת ל-400MB זיכרון ומכסה 100% מפאנלים ממוקדים), ומעליה עובר אוטומטית לחיתוכים מהירים כדי למנוע קריסת זיכרון במערכי ענק של אלפי גנים. Force Exact / Force Intersection מאפשרים לכפות שיטה אחת.")}</div>'
    else:
        p_len_alpha = f'<div class="param-header">Length Significance Level (&alpha;<sub>L</sub>) {info_icon("Active in Auto Length mode (disabled in Manual mode). Picks the shortest length L_min where the worst-case chance match per dataset satisfies max P_ds(L) <= alpha_L. Why 0.05? It is the standard 5% statistical threshold verified across sensitivity and permutation tests. Lower values (e.g. 0.01) enforce longer, stricter signatures; higher values permit shorter ones.")}</div>'
        p_min_len = f'<div class="param-header">Min Sequence Length (L<sub>min</sub>) {info_icon("Minimum number of proteins/genes required in one ES signature (Manual mode). Why Auto is recommended: overly short signatures (e.g. 2) recur by pure chance even on noise, while overly long ones reduce coverage. Clicking Apply Optimal Values pre-fills the data-driven L_min here.")}</div>'
        p_max_len = f'<div class="param-header">Max Sequence Length (L<sub>max</sub>) {info_icon("Maximum number of proteins/genes allowed in one ES signature (Manual mode). Why Auto uses max_tail: setting L_max to the largest tail in the dataset avoids any arbitrary cutoff on long biological signatures.")}</div>'
        p_rec_alpha = f'<div class="param-header">Recurrence Significance Level (&alpha;<sub>r</sub>) {info_icon("Active in Auto Recurrence mode (disabled in Manual mode). Stays active even when Bonferroni is OFF — comparing directly against alpha_r instead of alpha_r/M. Sets per-length r_min(L) via conditional Poisson-Binomial probability. Why 0.05? Achieves 0 false positives on shuffled noise while preserving true recurring signatures.")}</div>'
        p_bonf = f'<div class="param-header">Bonferroni Correction (&divide; M) {info_icon("Active in Auto Recurrence mode (disabled in Manual mode). When testing thousands or millions of candidates at once, some match by sheer luck (like buying a million lottery tickets). Why ON is recommended: divides alpha_r by M (candidates tested) to block false positives. When OFF: alpha_r is still applied directly (unadjusted) for exploratory discovery.")}</div>'
        p_min_rec = f'<div class="param-header">Min Dataset Recurrence (r<sub>min</sub>) {info_icon("Minimum number of distinct datasets an ES must match (Manual mode, at most 1 G-vector per sample). Solver stops cleanly once no ES reaches r_min. Lower values (2) maximize exploratory coverage; higher values isolate universal core signatures.")}</div>'
        p_min_tail = f'<div class="param-header">Min Tail % (Geometric Elbow) {info_icon("Lower bound (%) per side (positive and negative separately) for the automatic Geometric Elbow detector. Why 0.5%? Standard lab bound guaranteeing at least the strongest extreme marker per side is retained without diluting the tail.")}</div>'
        p_max_tail = f'<div class="param-header">Max Tail % (Geometric Elbow) {info_icon("Upper bound (%) per side for the automatic Geometric Elbow detector. Why 20.0%? Standard lab bound preventing tails from bleeding into near-zero background noise. Lower values produce tighter, smaller tails.")}</div>'
        p_mining = f'<div class="param-header">Candidate Mining Strategy {info_icon("Auto (recommended): computes total combinatorial load sum C(|G|, k); up to the 3,500,000-subset safety ceiling it runs 100% Exact Combinatorial Enumeration (<4s, <400MB RAM — covering targeted panels completely), and above it switches automatically to Fast Intersection Mining to prevent memory exhaustion on 10,000+ gene panels. Force Exact / Force Intersection override this.")}</div>'
    return (
        p_len_alpha, p_min_len, p_max_len,
        p_rec_alpha, p_bonf, p_min_rec,
        p_min_tail, p_max_tail, p_mining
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
                    <strong>4. ES_Combinations.csv (אופציונלי)</strong> {info_icon("רשימת כל החתימות המועמדות שעברו את סף החזרתיות r_min בכל האורכים (כולל L=5, 6 ומעלה) לחקירה מתקדמת.")}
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
                <strong>4. ES_Combinations.csv (Optional)</strong> {info_icon("Full list of all candidate signatures passing the r_min threshold across all lengths (including L=5, 6+) for deep inspection.")}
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

    min_tail_pct = 0.5 if min_tail_pct is None else float(min_tail_pct)
    max_tail_pct = 20.0 if max_tail_pct is None else float(max_tail_pct)
    alpha_length = 0.05 if alpha_length is None else float(alpha_length)
    alpha_recurrence = 0.05 if alpha_recurrence is None else float(alpha_recurrence)

    try:
        info = inspect_user_data(
            file_paths=file_list,
            min_tail_pct=min_tail_pct,
            max_tail_pct=max_tail_pct,
            alpha_length=alpha_length,
            alpha_recurrence=alpha_recurrence,
            use_bonferroni=bool(use_bonferroni)
        )
        auto_l_min_str = str(info['auto_l_min']) if info.get('auto_l_min') is not None else f"{info['suggested_min_len']}*"
        auto_r_summary = info.get('auto_r_min_summary') or (f">={info['auto_r_min_est']}" if info.get('auto_r_min_est') is not None else "N/A")
        auto_p_pct = f"{info['auto_max_p_ds'] * 100:.2f}%" if info.get('auto_max_p_ds') is not None else "N/A"
        alpha_l_pct = f"{alpha_length * 100:g}%"
        bonf_tag_en = "Bonf ON" if bool(use_bonferroni) else "Bonf OFF"
        bonf_tag_he = "בונפרוני פעיל" if bool(use_bonferroni) else "בונפרוני כבוי"

        # Smart marker panel summary (avoid redundant "39 in All (39 in 2+)" on uniform panels)
        is_uniform_panel = (info['shared_all_datasets'] == info['total_unique_features'])
        if is_uniform_panel:
            panel_val_he = f"{info['total_unique_features']:,} סמנים (פאנל אחיד)"
            panel_sub_he = f"פעילים בזנבות: {info['active_tail_features']:,}"
            panel_val_en = f"{info['total_unique_features']:,} Markers (Uniform Panel)"
            panel_sub_en = f"Active in tails: {info['active_tail_features']:,}"
        else:
            panel_val_he = f"{info['total_unique_features']:,} סמנים ({info['shared_all_datasets']:,} בכולם)"
            panel_sub_he = f"משותפים ב-2+ דגימות: {info['shared_2plus_datasets']:,} | פעילים בזנבות: {info['active_tail_features']:,}"
            panel_val_en = f"{info['total_unique_features']:,} Markers ({info['shared_all_datasets']:,} in All)"
            panel_sub_en = f"Shared in 2+: {info['shared_2plus_datasets']:,} | Active in tails: {info['active_tail_features']:,}"

        if lang == 'he':
            return f"""
            <div class="rtl-box" style="direction:rtl; text-align:right; background:#F0FDF4; border:2px solid #16A34A; border-radius:10px; padding:16px; margin:10px 0;">
                <div style="font-weight:800; font-size:1.05rem; color:#14532D; margin-bottom:10px;">
                    ✅ בדיקה מקדימה הושלמה בהצלחה (זנבות <span class="ltr-span">{min_tail_pct}%&ndash;{max_tail_pct}%</span>, <span class="ltr-span">&alpha;<sub>L</sub>={alpha_length}</span>, <span class="ltr-span">&alpha;<sub>r</sub>={alpha_recurrence}</span>, {bonf_tag_he})
                </div>
                <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(195px, 1fr)); gap:12px;">
                    <div style="background:#FFFFFF; border:1px solid #BBF7D0; border-radius:8px; padding:10px;">
                        <div style="font-size:0.78rem; color:#475569; font-weight:bold;">דגימות ווקטורי G שזוהו {info_icon("מספר הדגימות התקינות שנקראו ומספר וקטורי ה-G הפעילים הכולל שחולץ מהן (ללא G0).")}</div>
                        <div style="font-size:1.18rem; font-weight:800; color:#0F172A; margin-top:4px;">{info['num_datasets']} דגימות | {info['total_g_vectors']:,} וקטורי G</div>
                    </div>
                    <div style="background:#FFFFFF; border:1px solid #BBF7D0; border-radius:8px; padding:10px;">
                        <div style="font-size:0.78rem; color:#475569; font-weight:bold;">פאנל סמנים (חלבונים / גנים) {info_icon("מספר החלבונים או הגנים הייחודיים בדאטה, האם הפאנל אחיד בכל הדגימות (או כמה משותפים לכולן), וכמה מהם נכנסו בפועל לזנבות הפעילים לאחר המרפק הגיאומטרי.")}</div>
                        <div style="font-size:1.12rem; font-weight:800; color:#0369A1; margin-top:4px;">{panel_val_he}</div>
                        <div style="font-size:0.75rem; color:#475569; margin-top:2px;">{panel_sub_he}</div>
                    </div>
                    <div style="background:#FFFFFF; border:1px solid #BBF7D0; border-radius:8px; padding:10px;">
                        <div style="font-size:0.78rem; color:#475569; font-weight:bold;">גודל זנב וקטור G (מינ' / חציון / מקס') {info_icon("מספר הסמנים הפעילים בכל וקטור G לאחר המרפק הגיאומטרי. הזנב המקסימלי קובע אוטומטית את אורך החתימה המקסימלי L_max.")}</div>
                        <div style="font-size:1.18rem; font-weight:800; color:#0F172A; margin-top:4px;"><span class="ltr-span">{info['min_tail_len']} / {info['median_tail_len']} / {info['max_tail_len']}</span></div>
                    </div>
                    <div style="background:#FFFFFF; border:1px solid #93C5FD; border-radius:8px; padding:10px;">
                        <div style="font-size:0.78rem; color:#1E40AF; font-weight:bold;">המלצה סטטיסטית אוטומטית (Auto) {info_icon("איך זה מחושב? (1) אורך L_min: לכל אורך אפשרי מחושב הסיכוי שחתימה אקראית תתאים לדגימה סתם במקרה לפי גודל הפאנל N וגדלי הזנבות t; נבחר האורך הקצר ביותר שבו הסיכוי הזה קטן מ-alpha_L (ברירת מחדל 5%). (2) אורך מקסימלי L_max = גודל הזנב הגדול ביותר. (3) סף חזרתיות משוער לכל אורך r_min(L) לפי פואסון-בינומי + בונפרוני (המספר הסופי נקבע לאחר כריית המועמדים M).")}</div>
                        <div style="font-size:0.95rem; font-weight:800; color:#1D4ED8; margin-top:4px;"><span class="ltr-span">L={auto_l_min_str}&ndash;{info['auto_l_max']} | {auto_r_summary}</span></div>
                        <div style="font-size:0.74rem; color:#475569; margin-top:2px;">סיכוי התאמה מקרית באורך <span class="ltr-span">{auto_l_min_str}</span>: <span class="ltr-span">{auto_p_pct}</span> (סף <span class="ltr-span">&alpha;<sub>L</sub>={alpha_l_pct}</span> &mdash; לשינוי בהגדרות מתקדמות)</div>
                    </div>
                    <div style="background:#FFFFFF; border:1px solid #BBF7D0; border-radius:8px; padding:10px;">
                        <div style="font-size:0.78rem; color:#475569; font-weight:bold;">הערכת זמן ריצה צפוי {info_icon("זמן משוער להרצת כריית החתימות, בחירת הסט המינימלי, חישוב R² והפקת כל הדוחות.")}</div>
                        <div style="font-size:1.18rem; font-weight:800; color:#15803D; margin-top:4px;">~{info['estimated_time_sec']} שניות</div>
                    </div>
                </div>
            </div>
            """
        return f"""
        <div style="background:#F0FDF4; border:2px solid #16A34A; border-radius:10px; padding:16px; margin:10px 0;">
            <div style="font-weight:800; font-size:1.05rem; color:#14532D; margin-bottom:10px;">
                ✅ Pre-Flight Dataset Inspection Complete (Geometric Elbow Tails: {min_tail_pct}%&ndash;{max_tail_pct}%, &alpha;<sub>L</sub>={alpha_length}, &alpha;<sub>r</sub>={alpha_recurrence}, {bonf_tag_en})
            </div>
            <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(195px, 1fr)); gap:12px;">
                <div style="background:#FFFFFF; border:1px solid #BBF7D0; border-radius:8px; padding:10px;">
                    <div style="font-size:0.78rem; color:#475569; font-weight:bold;">Detected Datasets &amp; G-Vectors {info_icon("Total valid SA datasets parsed and active G-vectors extracted across them (excluding G0).")}</div>
                    <div style="font-size:1.18rem; font-weight:800; color:#0F172A; margin-top:4px;">{info['num_datasets']} Datasets | {info['total_g_vectors']:,} Gs</div>
                </div>
                <div style="background:#FFFFFF; border:1px solid #BBF7D0; border-radius:8px; padding:10px;">
                    <div style="font-size:0.78rem; color:#475569; font-weight:bold;">Marker Panel (Proteins / Genes) {info_icon("Total unique markers detected, whether the panel is uniform across all datasets (or how many are shared), and how many appear in active Geometric Elbow tails.")}</div>
                    <div style="font-size:1.12rem; font-weight:800; color:#0369A1; margin-top:4px;">{panel_val_en}</div>
                    <div style="font-size:0.75rem; color:#475569; margin-top:2px;">{panel_sub_en}</div>
                </div>
                <div style="background:#FFFFFF; border:1px solid #BBF7D0; border-radius:8px; padding:10px;">
                    <div style="font-size:0.78rem; color:#475569; font-weight:bold;">G-Tail Size (Min / Median / Max) {info_icon("Distribution of active markers per G-vector after automatic Geometric Elbow detection. The max tail automatically sets L_max.")}</div>
                    <div style="font-size:1.18rem; font-weight:800; color:#0F172A; margin-top:4px;">{info['min_tail_len']} / {info['median_tail_len']} / {info['max_tail_len']}</div>
                </div>
                <div style="background:#FFFFFF; border:1px solid #93C5FD; border-radius:8px; padding:10px;">
                    <div style="font-size:0.78rem; color:#1E40AF; font-weight:bold;">Auto Statistical Preview {info_icon("How it is computed: (1) L_min is the shortest length where the worst-case chance of a random signature matching a sample (based on panel size N and tail sizes t) falls at or below alpha_L (default 5%). (2) L_max equals the largest tail. (3) Estimated per-length recurrence r_min(L) via Poisson-Binomial + Bonferroni (finalized after mining M candidates).")}</div>
                    <div style="font-size:0.95rem; font-weight:800; color:#1D4ED8; margin-top:4px;">L={auto_l_min_str}&ndash;{info['auto_l_max']} | {auto_r_summary}</div>
                    <div style="font-size:0.74rem; color:#475569; margin-top:2px;">Max chance match at L={auto_l_min_str}: {auto_p_pct} (limit &alpha;<sub>L</sub>={alpha_l_pct} &mdash; editable in Advanced)</div>
                </div>
                <div style="background:#FFFFFF; border:1px solid #BBF7D0; border-radius:8px; padding:10px;">
                    <div style="font-size:0.78rem; color:#475569; font-weight:bold;">Estimated Runtime {info_icon("Estimated wall-clock time to complete candidate ES mining, greedy Set Cover optimization, R² evaluation, and report generation.")}</div>
                    <div style="font-size:1.18rem; font-weight:800; color:#15803D; margin-top:4px;">~{info['estimated_time_sec']} sec</div>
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
    eff_alpha_l = float(0.05 if (alpha_length is None and alpha is None) else (alpha if alpha_length is None else alpha_length))
    eff_alpha_r = float(0.05 if (alpha_recurrence is None and alpha is None) else (alpha if alpha_recurrence is None else alpha_recurrence))
    min_len = 3 if min_len is None else int(min_len)
    max_len = max(min_len, 8 if max_len is None else int(max_len))
    min_rec = 2 if min_rec is None else int(min_rec)
    min_tail_pct = 0.5 if min_tail_pct is None else float(min_tail_pct)
    max_tail_pct = 20.0 if max_tail_pct is None else float(max_tail_pct)

    def progress_callback(pct, msg):
        if progress:
            progress(pct, desc=msg)

    timestamp = time.strftime('%Y%m%d_%H%M%S')
    output_run_dir = os.path.join('temp_gui_runs', f"Run_{timestamp}")

    try:
        summary, df_es, df_mat, df_dataset, df_anc = run_user_pipeline(
            file_paths=file_list,
            folder_path=None,
            min_es_length=int(min_len),
            max_es_length=int(max_len),
            min_g_recurrence=int(min_rec),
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
                p_mint_init, p_maxt_init, p_mine_init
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

            # Collapsible Advanced Thresholds Accordion (Clean 2x3 Scientific Control Grid)
            with gr.Accordion("⚙️ Advanced Threshold Controls (α_L, α_r, Bonferroni, Elbow Tails & Mining Engine)", open=False) as adv_accordion:
                with gr.Row(visible=True) as len_auto_row:
                    with gr.Column():
                        p_len_alpha_hdr = gr.HTML(p_la_init)
                        alpha_length_input = gr.Number(
                            value=0.05, minimum=0.001, maximum=0.5, step=0.01,
                            show_label=False, interactive=True
                        )
                    with gr.Column():
                        p_rec_alpha_hdr = gr.HTML(p_ra_init)
                        alpha_rec_input = gr.Number(
                            value=0.05, minimum=0.001, maximum=0.5, step=0.01,
                            show_label=False, interactive=True
                        )
                    with gr.Column():
                        p_bonf_hdr = gr.HTML(p_bonf_init)
                        use_bonferroni_chk = gr.Checkbox(
                            value=True,
                            label="Enable Bonferroni Correction (alpha_r / M)",
                            interactive=True
                        )

                sec_tail_title = gr.HTML('<h4 style="margin:8px 0 4px 0; color:#0F172A;">C. Geometric Elbow Tail Bounds &amp; Mining Engine</h4>')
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

            with gr.Accordion("🔬 Optional Download: All Significant Candidate Signatures (ES_Combinations.csv)", open=False):
                dl_combos = gr.File(label="📊 ES_Combinations.csv (All Recurring Significant Candidates across L_min..L_max)")

        # =====================================================================
        # EVENT HANDLERS: WIZARD NAVIGATION, LANGUAGE SWITCH, PRE-CHECK & RUN
        # =====================================================================
        start_analysis_btn.click(
            fn=lambda: (gr.update(visible=False), gr.update(visible=True)),
            inputs=[],
            outputs=[step1_container, step2_container],
            queue=False
        )

        back_to_guide_btn.click(
            fn=lambda: (gr.update(visible=True), gr.update(visible=False)),
            inputs=[],
            outputs=[step1_container, step2_container],
            queue=False
        )

        # Independent Auto/Manual toggles (queue=False so UI reacts instantaneously even during file upload/pre-check)
        length_mode_radio.change(
            fn=lambda mode: (gr.update(visible=(mode == "Manual")), gr.update(interactive=(mode == "Auto"))),
            inputs=[length_mode_radio],
            outputs=[len_manual_row, alpha_length_input],
            queue=False
        )
        rec_mode_radio.change(
            fn=lambda mode: (
                gr.update(visible=(mode == "Manual")),
                gr.update(interactive=(mode == "Auto")),
                gr.update(interactive=(mode == "Auto"))
            ),
            inputs=[rec_mode_radio],
            outputs=[rec_manual_row, alpha_rec_input, use_bonferroni_chk],
            queue=False
        )

        # 1-Click Apply Optimal Values Handler (resets all controls + pre-fills data-driven values if files uploaded)
        def apply_optimal_values(uploaded_files, cur_lang):
            opt_min_l, opt_max_l, opt_min_r = 3, 8, 2
            data_note_en = (
                "Optimal defaults applied: Auto L_min & r_min(L) (derived from your data), "
                "alpha_L=0.05 & alpha_r=0.05 (5% false-positive rate), Bonferroni=ON (blocks chance repeats across M candidates), "
                "Tails=0.5%-20% (default Geometric Elbow bounds), Auto Mining (exact up to 3.5M subsets)."
            )
            data_note_he = (
                "הוצבו ערכים אופטימליים: אורך וחזרתיות Auto (נגזרים סטטיסטית מהדאטה), "
                "alpha_L=0.05 ו-alpha_r=0.05 (סף טעות 5%), בונפרוני פעיל (מסנן מקריות מול M מועמדים), "
                "זנבות 0.5%-20% (גבולות המרפק הגיאומטרי), וכרייה Auto (מדויקת עד 3.5M צירופים)."
            )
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
                gr.update(value=0.05, interactive=True), opt_min_l, opt_max_l,
                "Auto", gr.update(visible=False),
                gr.update(value=0.05, interactive=True), gr.update(value=True, interactive=True), opt_min_r,
                0.5, 20.0, "Auto (Dynamic Load Balancing)",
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
                min_tail_pct_input, max_tail_pct_input, mining_strategy_input,
                precheck_html, optimal_status_html
            ]
        )

        # Upload handler: runs Pre-Flight Check AND automatically syncs Manual fields (L_min, L_max, r_min) to the uploaded data's optimal values
        def on_upload_precheck(uploaded_files, min_tp, max_tp, a_l, a_r, bonf_v, cur_lang):
            pre_html = run_precheck_job(uploaded_files, min_tp, max_tp, a_l, a_r, bonf_v, lang=cur_lang)
            if not uploaded_files:
                return pre_html, gr.update(), gr.update(), gr.update()
            file_list = [f.name if hasattr(f, 'name') else str(f) for f in (uploaded_files if isinstance(uploaded_files, list) else [uploaded_files])]
            try:
                info = inspect_user_data(
                    file_paths=file_list,
                    min_tail_pct=0.5 if min_tp is None else float(min_tp),
                    max_tail_pct=20.0 if max_tp is None else float(max_tp),
                    alpha_length=0.05 if a_l is None else float(a_l),
                    alpha_recurrence=0.05 if a_r is None else float(a_r),
                    use_bonferroni=bool(bonf_v)
                )
                opt_min_l = int(info['auto_l_min']) if info.get('auto_l_min') is not None else int(info['suggested_min_len'])
                opt_max_l = max(opt_min_l, int(info['auto_l_max']))
                opt_min_r = int(info['auto_r_min_est']) if info.get('auto_r_min_est') is not None else 2
                return pre_html, opt_min_l, opt_max_l, opt_min_r
            except Exception:
                return pre_html, gr.update(), gr.update(), gr.update()

        precheck_inputs = [
            upload_input, min_tail_pct_input, max_tail_pct_input,
            alpha_length_input, alpha_rec_input, use_bonferroni_chk, lang_state
        ]
        upload_input.change(
            fn=on_upload_precheck,
            inputs=precheck_inputs,
            outputs=[precheck_html, min_len_input, max_len_input, min_rec_input]
        )
        for ctrl in [min_tail_pct_input, max_tail_pct_input, alpha_length_input, alpha_rec_input, use_bonferroni_chk]:
            ctrl.change(fn=run_precheck_job, inputs=precheck_inputs, outputs=[precheck_html])

        # Language Switcher Handler
        def switch_language(selected_lang, uploaded_files, min_tp, max_tp, a_l, a_r, bonf_v, cur_lmode, cur_rmode):
            p_la, p_minl, p_maxl, p_ra, p_bonf, p_minr, p_mint, p_maxt, p_mine = get_param_headers_html(selected_lang)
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
                    gr.update(label="הפעל תיקון בונפרוני לריבוי השוואות (alpha_r / M)", interactive=(cur_rmode == "Auto")),
                    gr.update(label="⚙️ הגדרות ספים מתקדמות (alpha_L, alpha_r, בונפרוני, זנבות ומנוע כרייה)"),
                    '<h4 class="rtl-box" style="direction:rtl; text-align:right; margin:8px 0 4px 0; color:#0F172A;">ג. גבולות זנב גיאומטרי ומנוע כרייה</h4>',
                    p_la, p_minl, p_maxl, p_ra, p_bonf, p_minr, p_mint, p_maxt, p_mine,
                    gr.update(value="▶ הרץ אנליזה והפק קבצי פלט ודוחות"),
                    get_deliverables_info_html("he"),
                    ""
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
                gr.update(label="Enable Bonferroni Correction (alpha_r / M)", interactive=(cur_rmode == "Auto")),
                gr.update(label="⚙️ Advanced Threshold Controls (α_L, α_r, Bonferroni, Elbow Tails & Mining Engine)"),
                '<h4 style="margin:8px 0 4px 0; color:#0F172A;">C. Geometric Elbow Tail Bounds &amp; Mining Engine</h4>',
                p_la, p_minl, p_maxl, p_ra, p_bonf, p_minr, p_mint, p_maxt, p_mine,
                gr.update(value="▶ Run Greedy Set Cover Analysis & Generate Deliverables"),
                get_deliverables_info_html("en"),
                ""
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
                p_len_alpha_hdr, p_min_len_hdr, p_max_len_hdr,
                p_rec_alpha_hdr, p_bonf_hdr, p_min_rec_hdr,
                p_min_tail_hdr, p_max_tail_hdr, p_mining_hdr,
                run_btn,
                deliverables_info_box,
                optimal_status_html
            ]
        )

        # Main Execution Button (clean single-pass inputs with zero duplicate Gradio bindings)
        @_hf_gpu_decorator
        def _run_from_ui(
            files, min_l, max_l, min_tp, max_tp, min_r, mining_str, cur_lang,
            l_mode, r_mode, a_l, a_r, bonf_flag,
            progress=gr.Progress(track_tqdm=False)
        ):
            res = execute_pipeline_job(
                uploaded_files=files,
                min_len=min_l,
                max_len=max_l,
                min_tail_pct=min_tp,
                max_tail_pct=max_tp,
                min_rec=min_r,
                mining_strategy_input=mining_str,
                lang=cur_lang,
                param_mode=l_mode,
                alpha=a_l,
                length_mode=l_mode,
                recurrence_mode=r_mode,
                alpha_length=a_l,
                alpha_recurrence=a_r,
                use_bonferroni=bonf_flag,
                progress=progress
            )
            # Omit redundant 1-row Anchor_Strategies_Comparison.xlsx (index 9) from GUI downloads
            return res[:9] + (res[10],)

        run_btn.click(
            fn=_run_from_ui,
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
                rec_mode_radio,
                alpha_length_input,
                alpha_rec_input,
                use_bonferroni_chk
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
