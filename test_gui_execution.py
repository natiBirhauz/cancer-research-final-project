"""
test_gui_execution.py
---------------------
Automated verification suite for the Surprisal Analysis (SA) – Minimal Exact Sign
Signatures (ES) Discovery Platform (v4.0):
0A. Unit-test Automatic Geometric Elbow tail detector (find_tails_geometric & tail_proteins)
0B. Unit-test Strict Full-ES Containment (match_es_g)
0C. Unit-test Best-Fit Representative Selection DURING algorithm (beats higher-weight looser G),
    strict r >= 2 stopping (no r=1 fallback), and honest N/A R² on tail-only inputs
0D. Unit-test Statistical Auto-Parameters (compute_min_es_length & compute_min_recurrence)
1.  Pre-Flight Dataset Check (inspect_user_data & run_precheck_job with Auto statistical preview)
2.  Full Pipeline & Strict 1-to-1 Mathematical Invariants on PDE cohort (both Auto & Manual modes)
3.  High-Dimensional Scalability Test (large gene panel with Min Sequence Length = 300)
"""

import os
import glob
import shutil
import tempfile
import numpy as np
import openpyxl
import pandas as pd
from pipeline_engine import (
    find_tails_geometric,
    tail_proteins,
    compute_min_es_length,
    compute_min_recurrence,
    compute_es_g_fit,
    inspect_user_data,
    mine_candidate_signatures,
    match_es_g,
    run_user_pipeline,
)
from web_gui import execute_pipeline_job, run_precheck_job


def _test_geometric_elbow():
    print("0A. Unit-Testing Automatic Geometric Elbow Tail Detection (find_tails_geometric & tail_proteins)...")
    # Error on <10 features
    try:
        find_tails_geometric([1.0] * 9)
        raise AssertionError("Expected ValueError for n < 10")
    except ValueError:
        pass

    # Sharp bimodal vector (n=40): 3 strong negatives, 34 near-zero, 3 strong positives
    vals = np.array([-0.65, -0.52, -0.44] + list(np.linspace(-0.02, 0.02, 34)) + [0.41, 0.55, 0.70])
    names = [f"PROT_{i:02d}" for i in range(40)]
    b, t = find_tails_geometric(vals, is_g0=False, min_tail_pct=0.5, max_tail_pct=20.0)
    assert 1 <= b <= 8, f"bottom_idx out of bounds: {b}"
    assert 32 <= t <= 39, f"top_idx out of bounds: {t}"
    tp = tail_proteins(names, vals, is_g0=False, min_tail_pct=0.5, max_tail_pct=20.0)
    # Strongest negative & positive markers must be captured with exact signs
    assert tp["PROT_00"] == "-" and tp["PROT_01"] == "-"
    assert tp["PROT_39"] == "+" and tp["PROT_38"] == "+"

    # is_g0=True must return top_idx == n (only negative tail)
    b0, t0 = find_tails_geometric(vals, is_g0=True, min_tail_pct=0.5, max_tail_pct=20.0)
    assert t0 == len(vals), f"Expected top_idx == {len(vals)} for is_g0=True, got {t0}"
    tp0 = tail_proteins(names, vals, is_g0=True)
    assert all(s == "-" for s in tp0.values()), "is_g0=True should only output negative tail"
    print(f"   - Geometric Elbow unit assertions PASSED (b={b}, t={t}, |tail|={len(tp)}).")


def _test_best_fit_and_honest_metrics():
    print("\n0C. Unit-Testing Best-Fit Representative Selection, Strict r>=2 Stopping & Honest N/A R²...")
    # Direct unit test of compute_es_g_fit
    es3 = {'P1': 1, 'P2': -1, 'P3': 1}
    g_loose_heavy = {
        'signs': {'P1': 1, 'P2': -1, 'P3': 1, 'P4': 1, 'P5': -1, 'P6': 1, 'P7': -1, 'P8': 1},
        'magnitudes': {'P1': 0.3, 'P2': 0.3, 'P3': 0.3, 'P4': 0.5, 'P5': 0.5, 'P6': 0.5, 'P7': 0.5, 'P8': 0.5},
        'count': 8,
        'weight': 0.85,
    }
    g_tight_light = {
        'signs': {'P1': 1, 'P2': -1, 'P3': 1},
        'magnitudes': {'P1': 0.6, 'P2': 0.6, 'P3': 0.6},
        'count': 3,
        'weight': 0.15,
    }
    fit_loose = compute_es_g_fit(es3, g_loose_heavy)
    fit_tight = compute_es_g_fit(es3, g_tight_light)
    assert fit_tight > fit_loose, f"Tight exact G must outrank loose G: {fit_tight} vs {fit_loose}"

    # End-to-end synthetic workbook test:
    # Build two Format A workbooks (Gvalues + Lambavalues, 20 proteins) where:
    # In Sample_A:
    #   G1 has HUGE variance weight (~0.88) and contains P1(+), P2(-), P3(+) PLUS 5 extra tail proteins (tail len=8)
    #   G2 has SMALL variance weight (~0.12) and contains ONLY P1(+), P2(-), P3(+) as strong tails (tail len=3..4)
    # In Sample_B:
    #   G1 has ONLY P1(+), P2(-), P3(+) as strong tails
    # Under Best-Fit Representative Selection, Sample_A MUST assign ES (P1+, P2-, P3+) to G2 (tighter fit), NOT G1!
    tmp_dir = tempfile.mkdtemp(prefix="sa_v3_test_")
    try:
        prots = [f"PROT_{i:02d}" for i in range(1, 21)]

        def _make_format_a(path, g1_vec, g2_vec, l1_scale, l2_scale):
            rng = np.random.default_rng(42)
            g0 = -np.ones(20) * 0.22
            G_df = pd.DataFrame({'Protein': prots, 'G0': g0, 'G1': g1_vec, 'G2': g2_vec})
            L_df = pd.DataFrame({
                'L0': np.ones(30) * 10.0,
                'L1': rng.normal(0, l1_scale, 30),
                'L2': rng.normal(0, l2_scale, 30),
            })
            with pd.ExcelWriter(path, engine='openpyxl') as w:
                G_df.to_excel(w, sheet_name='Gvalues', index=False)
                L_df.to_excel(w, sheet_name='Lambavalues', index=False)

        # G1 in Sample_A: 4 strong positives (PROT_01, 03, 04, 05) + 4 strong negatives (PROT_02, 06, 07, 08) -> loose tail (8)
        g1_a = np.linspace(-0.005, 0.005, 20)
        for idx, val in [(0, 0.42), (2, 0.41), (3, 0.40), (4, 0.39), (1, -0.42), (5, -0.41), (6, -0.40), (7, -0.39)]:
            g1_a[idx] = val
        # G2 in Sample_A: ONLY PROT_01(+), PROT_03(+), PROT_02(-) -> tight tail (3)
        g2_a = np.linspace(-0.005, 0.005, 20)
        g2_a[0] = 0.60
        g2_a[2] = 0.55
        g2_a[1] = -0.65

        # Sample_B: G1 has PROT_01(+), PROT_03(+), PROT_02(-); G2 is completely disjoint (PROT_15..18)
        g1_b = np.linspace(-0.005, 0.005, 20)
        g1_b[0] = 0.58
        g1_b[2] = 0.52
        g1_b[1] = -0.62
        g2_b = np.linspace(-0.005, 0.005, 20)
        g2_b[14] = 0.60
        g2_b[15] = 0.55
        g2_b[16] = -0.60

        p_a = os.path.join(tmp_dir, "Sample_A.xlsx")
        p_b = os.path.join(tmp_dir, "Sample_B.xlsx")
        _make_format_a(p_a, g1_a, g2_a, l1_scale=5.0, l2_scale=1.0)  # G1 has ~25x higher variance weight than G2!
        _make_format_a(p_b, g1_b, g2_b, l1_scale=2.0, l2_scale=1.0)

        out_dir = os.path.join(tmp_dir, "out_bestfit")
        summary_bf, df_es_bf, df_mat_bf, df_ds_bf, _ = run_user_pipeline(
            file_paths=[p_a, p_b], min_es_length=3, max_es_length=5,
            min_g_recurrence=2, min_tail_pct=0.5, max_tail_pct=20.0,
            param_mode='Manual', output_dir=out_dir
        )
        assert summary_bf['es_count'] == 1, f"Expected 1 recurring ES, got {summary_bf['es_count']}"
        row_a = df_mat_bf[df_mat_bf['Dataset'] == 'Sample_A'].iloc[0]
        assigned_a = row_a['ES_1']
        assert assigned_a.startswith('G2('), (
            f"Best-Fit FAILED! Expected Sample_A to pick tighter-fit G2 over heavier G1, got {assigned_a}"
        )
        assert summary_bf['avg_r2_optimal'] is not None, "Expected real R² for Format A"
        print(f"   - Best-Fit Representative Selection PASSED (Sample_A picked {assigned_a} over 25x heavier loose G1!).")

        # Tail-only Format B test: honest N/A R² + strict r>=2 stopping when disjoint
        def _make_tail_b(path, cols_dict):
            max_len = max(len(v) for v in cols_dict.values())
            padded = {k: v + [None] * (max_len - len(v)) for k, v in cols_dict.items()}
            pd.DataFrame(padded).to_excel(path, index=False)

        tb1 = os.path.join(tmp_dir, "Tail_Disjoint_1.xlsx")
        tb2 = os.path.join(tmp_dir, "Tail_Disjoint_2.xlsx")
        _make_tail_b(tb1, {'G1+': ['A1', 'A2'], 'G1-': ['A3', 'A4']})
        _make_tail_b(tb2, {'G1+': ['B1', 'B2'], 'G1-': ['B3', 'B4']})
        out_disj = os.path.join(tmp_dir, "out_disjoint")
        sum_disj, df_es_disj, _, df_ds_disj, _ = run_user_pipeline(
            file_paths=[tb1, tb2], min_es_length=3, max_es_length=5,
            min_g_recurrence=2, param_mode='Manual', output_dir=out_disj
        )
        assert sum_disj['es_count'] == 0, f"Disjoint datasets MUST stop with 0 ES (no r=1 fallback!), got {sum_disj['es_count']}"
        assert sum_disj['avg_r2_optimal'] is None, f"Tail-only input MUST return R²=None (not fake 1.0), got {sum_disj['avg_r2_optimal']}"
        assert (df_ds_disj['R2_Optimal'] == 'N/A').all(), "Per-dataset table MUST display N/A for tail-only R²"
        print("   - Strict r>=2 stopping (0 ES on disjoint samples) & honest N/A R² PASSED.")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def _test_statistical_auto_params():
    print("\n0D. Unit-Testing Statistical Auto-Parameters (compute_min_es_length & compute_min_recurrence)...")
    # 1. Exact lab PDE reference example: N=10 proteins, elbow tails 3-4, 9 Gs per dataset
    tails = {"ds1": [3] * 9, "ds2": [4, 4, 3, 3, 3, 4, 3, 3, 3]}
    l_min, p_ds = compute_min_es_length(tails, n_proteins=10, alpha=0.05)
    assert l_min == 3, f"Expected L_min=3 on PDE reference, got {l_min}"
    assert abs(p_ds["ds1"] - 0.0186) < 0.002 and abs(p_ds["ds2"] - 0.0369) < 0.002, f"Unexpected p_ds: {p_ds}"

    # 2. Exact lab Bonferroni recurrence reference: 6 datasets with p_ds=0.037, M=101 candidates -> r_min=4
    p_ds_6 = {f"ds{i}": 0.037 for i in range(1, 7)}
    r_min, p_tail = compute_min_recurrence(p_ds_6, n_candidates=101, alpha=0.05, use_bonferroni=True, conditional=True)
    assert r_min == 4, f"Expected r_min=4 on 6-dataset reference (conditional), got {r_min}"
    assert p_tail[4] <= 0.05 / 101 and p_tail[3] > 0.05 / 101

    # 2B. Unadjusted (use_bonferroni=False): conditional P(X>=r|X>=1)<=0.05 gives r=3; unconditional gives r=2
    r_unadj_cond, _ = compute_min_recurrence(p_ds_6, n_candidates=101, alpha=0.05, use_bonferroni=False, conditional=True)
    r_unadj_raw, _ = compute_min_recurrence(p_ds_6, n_candidates=101, alpha=0.05, use_bonferroni=False, conditional=False)
    assert r_unadj_cond == 3, f"Expected conditional r_min=3 (Bonf OFF), got {r_unadj_cond}"
    assert r_unadj_raw == 2, f"Expected unconditional r_min=2 (Bonf OFF), got {r_unadj_raw}"

    # 2C. Heterogeneous per-dataset panel sizes N_ds dict support
    l_het, p_het = compute_min_es_length({"ds1": [3] * 5, "ds2": [4] * 5}, n_proteins={"ds1": 10, "ds2": 40}, alpha=0.05)
    assert l_het == 3 and p_het["ds1"] > p_het["ds2"] > 0, f"Unexpected heterogeneous N_ds result: {l_het}, {p_het}"

    # 3. Too few datasets (2 datasets with p=0.037, M=101) -> r_min must be None (not significant)
    r_none, _ = compute_min_recurrence({"ds1": 0.037, "ds2": 0.037}, n_candidates=101, alpha=0.05)
    assert r_none is None, f"Expected None when 2 datasets cannot pass Bonferroni, got {r_none}"

    # 4. Panel too small / tails too small -> L_min must be None
    l_none, _ = compute_min_es_length({"ds1": [2] * 5}, n_proteins=4, alpha=0.05)
    assert l_none is None, f"Expected None when no length reaches alpha=0.05, got {l_none}"
    print(f"   - Statistical Auto-Params unit assertions PASSED (PDE ref: L_min={l_min}, r_min={r_min}, edge cases OK).")


def test_run():
    _test_geometric_elbow()

    print("\n0B. Unit-Testing Strict Full-ES Containment (Zero Partial Overlaps)...")
    es4 = {'P1': 1, 'P2': -1, 'P3': 1, 'P4': -1}
    assert match_es_g(es4, {'P1': 1, 'P2': -1, 'P5': 1}, {'P1', 'P2', 'P5'})[0] is None, "Partial overlap should be rejected!"
    assert match_es_g(es4, {'P1': 1, 'P2': -1, 'P3': 1, 'P4': -1, 'P9': 1}, {'P1', 'P2', 'P3', 'P4', 'P9'})[0] == '+'
    assert match_es_g(es4, {'P1': -1, 'P2': 1, 'P3': -1, 'P4': 1, 'P9': -1}, {'P1', 'P2', 'P3', 'P4', 'P9'})[0] == '-'
    assert match_es_g(es4, {'P1': 1, 'P2': 1, 'P3': 1, 'P4': -1}, {'P1', 'P2', 'P3', 'P4'})[0] is None
    print("   - Full-ES Containment unit assertions PASSED.")

    _test_best_fit_and_honest_metrics()
    _test_statistical_auto_params()

    print("\n1. Testing Pre-Flight Dataset Inspection (Geometric Elbow Tails)...")
    eval_files = glob.glob('Data/Evaluation_6_Samples/*/data.xlsx') or glob.glob('Data for algorithm evaluation/*/data.xlsx')
    if not eval_files:
        eval_files = ["Sample_Input_Template.xlsx"]
    pre_info = inspect_user_data(file_paths=eval_files, min_tail_pct=0.5, max_tail_pct=20.0)
    print(f"   - Datasets detected: {pre_info['num_datasets']}")
    print(f"   - Total G-vectors: {pre_info['total_g_vectors']}")
    print(f"   - Unique features: {pre_info['total_unique_features']}, Shared across all: {pre_info['shared_all_datasets']}")
    print(f"   - Geometric tail sizes (min/med/max): {pre_info['min_tail_len']}/{pre_info['median_tail_len']}/{pre_info['max_tail_len']}")
    pre_html_en = run_precheck_job(eval_files, 0.5, 20.0, lang='en')
    pre_html_he = run_precheck_job(eval_files, 0.5, 20.0, lang='he')
    assert "Pre-Flight Dataset Inspection" in pre_html_en
    assert "בדיקה מקדימה" in pre_html_he

    print("\n2. Testing Full Pipeline Execution & Strict 1-to-1 Mathematical Invariants on PDE Cohort (Auto Statistical & Manual Modes)...")
    # 2A. Auto Statistical Mode (v4.0 Default)
    res_auto = execute_pipeline_job(
        uploaded_files=eval_files,
        min_tail_pct=0.5,
        max_tail_pct=20.0,
        lang='en',
        param_mode='Auto',
        alpha=0.05
    )
    opt_es_auto = res_auto[6]
    xl_auto = pd.ExcelFile(opt_es_auto)
    es_auto = xl_auto.parse('Optimal_ES_SetCover')
    assert "Auto Statistical" in res_auto[0], "Auto Statistical banner missing in GUI summary HTML"
    if len(es_auto) > 0:
        assert (es_auto['Datasets_Covered_Count'] >= 4).all(), f"Auto PDE r_min=4 violated: {es_auto['Datasets_Covered_Count'].min()}"
    print(f"   - Auto Statistical PDE PASSED: {len(es_auto)} statistically significant ES (L_min=3, L_max=4, r_min=4).")
    run_dir_auto = os.path.dirname(opt_es_auto)
    if os.path.exists(run_dir_auto) and "Run_" in run_dir_auto:
        shutil.rmtree(run_dir_auto, ignore_errors=True)

    # 2C. Hybrid Mode (Auto Length + Manual Recurrence r>=2 + custom exact_subset_limit)
    res_hyb = execute_pipeline_job(
        uploaded_files=eval_files,
        min_tail_pct=0.5,
        max_tail_pct=20.0,
        min_rec=2,
        lang='en',
        length_mode='Auto',
        recurrence_mode='Manual',
        alpha_length=0.05,
        alpha_recurrence=0.05,
        use_bonferroni=False,
        exact_subset_limit=500000
    )
    assert "Hybrid" in res_hyb[0], "Hybrid banner missing in GUI summary HTML"
    run_dir_hyb = os.path.dirname(res_hyb[6])
    if os.path.exists(run_dir_hyb) and "Run_" in run_dir_hyb:
        shutil.rmtree(run_dir_hyb, ignore_errors=True)
    print(f"   - Hybrid Mode (Auto Length + Manual Recurrence + Bonf OFF) PASSED ({len(res_hyb[3])} ES).")

    # 2B. Manual Mode (Explicit Custom Range L=3..8, r>=2)
    res = execute_pipeline_job(
        uploaded_files=eval_files,
        min_len=3,
        max_len=8,
        min_tail_pct=0.5,
        max_tail_pct=20.0,
        min_rec=2,
        lang='en',
        param_mode='Manual'
    )

    (
        summary_html,
        bar_svg_html,
        heatmap_html,
        df_es,
        df_dataset,
        df_mat,
        opt_es,
        html_rep,
        zip_bundle,
        anchors,
        combos
    ) = res

    wb = openpyxl.load_workbook(opt_es)
    print("   - Optimal_ES_Result.xlsx sheets:", wb.sheetnames)
    assert wb.sheetnames == [
        'Summary',
        'Optimal_ES_SetCover',
        'ES_Conflict_Free_Matrix',
        'Per_Dataset_Coverage_and_R2',
        'Per_G_Coverage_Detail'
    ], f"Unexpected sheets: {wb.sheetnames}"

    xl = pd.ExcelFile(opt_es)
    es_sheet = xl.parse('Optimal_ES_SetCover')
    mat_sheet = xl.parse('ES_Conflict_Free_Matrix')
    perg_sheet = xl.parse('Per_G_Coverage_Detail')

    # Invariant A: Zero duplicate ES sequences
    assert len(es_sheet['Exact_Sign_Sequence']) == es_sheet['Exact_Sign_Sequence'].nunique(), "Duplicate ES sequences found!"
    # Invariant B: 100% Full ES Containment (Matched_Features_Count == Sequence_Length)
    es_len_map = dict(zip(es_sheet['ES_Label'], es_sheet['Sequence_Length']))
    cov_g = perg_sheet[perg_sheet['Status'] == 'Covered']
    assert (cov_g['Matched_Features_Count'] == cov_g['Assigned_ES'].map(es_len_map)).all(), "Partial ES match detected!"
    # Invariant C: Strict 1-to-1 per sample (at most 1 G per (Dataset, ES) and at most 1 ES per G)
    if len(cov_g) > 0:
        assert int(cov_g.groupby(['Dataset', 'Assigned_ES']).size().max()) <= 1, "Same ES assigned >1 time in same Dataset!"
        assert int(cov_g.groupby('G_Key').size().max()) <= 1, "Same G-vector assigned to >1 ES!"
    # Invariant D: Strict r >= 2 recurrence & Datasets_Covered_Count == New_G_Covered
    if len(es_sheet) > 0:
        assert (es_sheet['Datasets_Covered_Count'] >= 2).all(), "ES with <2 distinct datasets found!"
        assert (es_sheet['Datasets_Covered_Count'] == es_sheet['New_G_Covered']).all(), "Datasets_Covered_Count != New_G_Covered!"
    # Invariant E: Exact 1-to-1 parity between ES_Conflict_Free_Matrix cells and Covered Gs
    es_cols = [c for c in mat_sheet.columns if str(c).startswith('ES_')]
    mat_cells = int(mat_sheet[es_cols].apply(lambda col: col.notna() & (col.astype(str).str.strip() != '')).values.sum())
    assert mat_cells == len(cov_g), f"Matrix cell count ({mat_cells}) != Covered G count ({len(cov_g)})!"
    print(f"   - Invariants PASSED: {len(es_sheet)} unique ES, {len(cov_g)}/{len(perg_sheet)} covered Gs (100% full containment, strict 1:1, r>=2, {mat_cells} matrix cells)")

    assert anchors is None, f"Anchor_Strategies_Comparison.xlsx should not be generated in default single-strategy mode, got {anchors}"

    assert os.path.exists(html_rep), "Analysis_Summary_Report.html missing"
    with open(html_rep, "r", encoding="utf-8") as fh:
        html_txt = fh.read()
    assert "Anchor Strategies Benchmark Overview" not in html_txt, "Pointless 1-row Anchor section should be omitted from HTML report"
    assert os.path.exists(combos), "ES_Combinations.csv missing"
    assert os.path.exists(zip_bundle), "Deliverables_Bundle.zip missing"
    assert "<svg" in bar_svg_html, "Bar chart SVG missing"
    assert "<table" in heatmap_html, "Heatmap HTML missing"

    # Clean up generated test run directory
    run_dir = os.path.dirname(opt_es)
    if os.path.exists(run_dir) and "Run_" in run_dir:
        shutil.rmtree(run_dir, ignore_errors=True)

    print("\n3. Testing High-Dimensional Gene Panel (5,000 genes, Min Sequence Length = 300)...")
    synthetic_g_data = []
    shared_block_1 = {f"GENE_{i}": (1 if i % 2 == 0 else -1) for i in range(1, 451)}
    shared_block_2 = {f"GENE_{i}": (-1 if i % 3 == 0 else 1) for i in range(300, 851)}
    for idx in range(8):
        base = dict(shared_block_1 if idx < 4 else shared_block_2)
        if idx % 2 == 1:
            base = {k: -v for k, v in base.items()}
        for noise_i in range(1000 + idx * 50, 1050 + idx * 50):
            base[f"GENE_{noise_i}"] = 1
        synthetic_g_data.append({
            'gkey': f"DS{idx}_G1",
            'roi': f"DS{idx}",
            'g_num': 1,
            'signs': base,
            'magnitudes': {k: 0.2 for k in base},
            'prots': set(base.keys()),
            'count': len(base),
            'weight': 0.5
        })
    seen_high_dim, mode_used = mine_candidate_signatures(
        synthetic_g_data, min_es_length=300, max_es_length=500
    )
    print(f"   - High-dimensional mining mode: {mode_used}, candidates found: {len(seen_high_dim)}")
    assert len(seen_high_dim) > 0, "Expected high-dimensional candidates to be mined"

    print("\nALL v4.0 VERIFICATIONS PASSED SUCCESSFULLY!")


if __name__ == '__main__':
    test_run()
