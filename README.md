# Surprisal Analysis (SA) – Minimal Exact Sign Signatures (ES) Discovery Platform

A computational framework and bilingual Web GUI for discovering recurring, statistically significant **Exact Sign Signatures (ES)** across any collection of datasets decomposed via **Surprisal Analysis (SA)** (proteomics, transcriptomics/RNA-seq, single-cell, or bulk cohorts).

**Live Web Application:** [https://huggingface.co/spaces/Norti/sa-minimal-es-platform](https://huggingface.co/spaces/Norti/sa-minimal-es-platform)

---

## Overview

Given a collection of SA-decomposed samples (each represented by orthogonal loading vectors $G_k$ and optional amplitude vectors $L_k$), the platform executes an end-to-end statistical and combinatorial pipeline:

1. **Geometric Elbow Tail Extraction (`find_tails_geometric` / `tail_proteins`):** Automatically identifies active positive and negative process tails per $G$-vector without fixed loading thresholds (default bounds: `0.5%–20.0%` per side).
2. **Data-Driven Statistical Parameter Derivation (`compute_min_es_length`, `compute_min_recurrence`):**
   - Derives the minimal signature length $L_{\min}$ such that the worst-case per-dataset random match probability satisfies $\max_{\text{ds}} P_{\text{ds}}(L) \le \alpha_L$ (default `0.05`), with upper bound $L_{\max} = \max \text{tail}$.
   - Computes an exact conditional Poisson-Binomial recurrence threshold $r_{\min}(L)$ per length $L$ via dynamic programming with optional Bonferroni multiple-testing correction ($P(X \ge r \mid X \ge 1) \le \alpha_r / M$).
   - Both parameters support full Manual override in the Web GUI.
3. **Adaptive Dual-Mode Candidate Mining:** Evaluates exact combinatorial subset workload $W = \sum_g \sum_{k=L_{\min}}^{L_{\max}} \binom{|t_g|}{k}$. Runs sorted-once exact enumeration up to `3,500,000` subsets and automatically switches to polynomial-time concordant pairwise intersection mining for high-dimensional inputs.
4. **Conflict-Free 1-to-1 Set Cover (`Dirty-Set Max-Heap`):** Selects a minimal set of ES modules under strict **100% Full-ES Containment** ($P_{\text{ES}} \subseteq P_G$, consistent `+` or inverted `-` orientation), strict **1-to-1 per-sample orthogonality** (at most one $G$-vector per `(Dataset, ES)` pair and at most one `ES` per $G$-vector), and **Best-Fit Representative Selection** (`compute_es_g_fit`: overlap ratio, tail energy ratio, loading magnitude).
5. **Representative-Only Fidelity & Longer Extensions:** Computes vector coverage, variance weights, and reconstruction fidelity ($R^2$, $\Delta R^2$) strictly over assigned representative $G$-vectors, and surfaces statistically significant longer extensions (`Longer_Extensions`) for each selected core signature.

---

## Quick Start

### Option A: Windows Launcher
Double-click `Launch_GUI.bat` (local launch) or `Run_TME_Platform.bat` (sync with GitHub and launch). The interface opens at `http://127.0.0.1:7860`.

### Option B: Command Line (Cross-Platform)
```bash
# 1. Clone the repository
git clone https://github.com/natiBirhauz/cancer-research-final-project.git
cd cancer-research-final-project

# 2. Install dependencies
pip install -r requirements.txt

# 3. Launch the Web GUI
python run_gui.py
```
Open your browser at `http://127.0.0.1:7860`.

### Running the Automated Test Suite
```bash
python test_gui_execution.py
```
Verifies Geometric Elbow extraction, Best-Fit tie-breaking, strict 1-to-1 orthogonality, statistical Auto/Manual modes, honest `N/A` reporting without `L`-matrices, and a 5,000-feature high-dimensional scalability stress test.

---

## Platform Capabilities

- **Bilingual Interface (English / Hebrew):** Seamless switching across all controls, tooltips, charts, and documentation.
- **Guided 2-Step Workflow:**
  - **Step 1 (Overview & Methodology):** Explains the mathematical workflow, supported input formats, and provides a downloadable template (`Sample_Input_Template.xlsx`).
  - **Step 2 (Analysis Workbench):** Upload `.xlsx`/`.xls` files or a `.zip` archive, review the instant Pre-Flight Check, configure Auto or Manual parameters, run the solver, and explore interactive charts, heatmap, tables, and downloads.
- **Automatic Pre-Flight Check:** Reports detected datasets, $G$-vectors, unique and shared features, tail-size distribution (Min / Median / Max), statistically derived $L_{\min}$–$L_{\max}$, worst-case chance match probability $\max P_{\text{ds}}$, and estimated runtime before execution.
- **Interactive Visualizations & Standalone Report (`report_renderer.py`):**
  - Print/B&W-safe SVG Bar & Cumulative Coverage chart (Direct `+` vs. Inverse `-` with hatched fills).
  - Color-coded 1-to-1 Conflict-Free Allocation Heatmap (`Datasets x Selected ES`).
  - Self-contained `Analysis_Summary_Report.html` bundling parameters, KPI cards, charts, heatmap, and core tables.

---

## Supported Input Formats

Upload individual `.xlsx` / `.xls` files or a `.zip` archive containing multiple sample folders:

- **Format A (Full SA Workbooks or Paired `G.xlsx` + `L.xlsx` Folders):**
  - A workbook per dataset containing `Gvalues` and `Lambavalues` sheets, **or** nested sample folders containing `G.xlsx` and `L.xlsx` (optionally with `tail_proteins.xlsx` to scope active $G$-indices).
  - `G` matrices are processed via the Geometric Elbow detector; `L` matrices are parsed via a fast exact XML reader to compute variance weights and representative-only $R^2$.
- **Format B (Pre-Extracted Tail Tables):**
  - A workbook with columns `G1+, G1-, G2+, G2-, ..., Gk+, Gk-` listing active features per process tail. When `L`-matrices are absent, $R^2$ fidelity metrics are reported as `N/A`.

---

## Output Deliverables

| Deliverable File | Description |
| :--- | :--- |
| **`Optimal_ES_Result.xlsx`** | Unified master workbook containing 5 sheets: `Summary`, `Optimal_ES_SetCover` (including `Longer_Extensions` & `Mean_Fit_%`), `ES_Conflict_Free_Matrix`, `Per_Dataset_Coverage_and_R2`, and `Per_G_Coverage_Detail`. |
| **`Analysis_Summary_Report.html`** | Standalone visual HTML report with execution parameters, KPI cards, B&W-safe SVG coverage chart, 1-to-1 allocation heatmap, and summary tables. |
| **`Deliverables_Bundle.zip`** | Consolidated archive containing all generated deliverables. |
| **`ES_Combinations.csv`** | *(Optional)* Full catalog of recurring candidate ES signatures appearing in at least 2 $G$-vectors. |

---

## Repository Structure

```text
cancer-research-final-project/
├── pipeline_engine.py             # Core SA ingestion, Geometric Elbow, statistical thresholds, dual-mode mining, Dirty-Set Heap Set Cover, R^2 fidelity
├── report_renderer.py             # B&W-safe SVG coverage chart, interactive 1-to-1 heatmap, standalone HTML report renderer
├── web_gui.py                     # Bilingual (EN/HE) 2-step Gradio Web GUI (Auto/Manual modes, Pre-Flight Check, 2x3 advanced controls)
├── app.py                         # Hugging Face Spaces deployment entrypoint
├── run_gui.py                     # Local Gradio Web GUI launcher (http://127.0.0.1:7860)
├── test_gui_execution.py          # Automated unit, integration, and high-dimensional stress test suite
├── requirements.txt               # Python package dependencies
├── Launch_GUI.bat                 # Windows local 1-click launcher
├── Run_TME_Platform.bat           # Windows GitHub-sync launcher
├── Sample_Input_Template.xlsx     # Standardized input Excel template
├── CHANGELOG.md                   # Complete version history (v1.0–v4.5.5)
├── README.md                      # Project overview and usage guide
├── Docs/
│   ├── Algorithm_Explanation_Guide.md     # Bilingual mathematical and algorithmic specification
│   ├── Deliverables_Data_Dictionary.xlsx  # Complete output columns data dictionary
│   ├── ES_Combinations_Specification.md   # Candidate ES catalog specification
│   ├── Sample_Input_Template.xlsx         # Template copy referenced by GUI help
│   └── algorithm_workflow_schema.svg      # Algorithm workflow vector diagram
└── legacy/                        # Superseded standalone reference scripts (not used by active pipeline)
```
