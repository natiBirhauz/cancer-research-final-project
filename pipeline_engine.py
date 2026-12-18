"""
pipeline_engine.py
------------------
Unified execution engine for the Surprisal Analysis (SA) – Minimal Exact Sign
Signatures (ES) Discovery Platform.

Accepts any collection of datasets analyzed via Surprisal Analysis (SA) sharing
common proteins or genes:
- Uploaded Excel file(s) (.xlsx / .xls) with 'Gvalues' and 'Lambavalues' sheets
- Uploaded Excel file(s) with pre-extracted Tail tables (G1+, G1-, G2+, G2-, ...)
- Uploaded ZIP archive containing multiple dataset folders/files

Capabilities:
1. Pre-Flight Dataset Inspection (inspect_user_data):
   - Detects number of datasets, total G-vectors, total unique genes/proteins,
     shared genes/proteins across datasets, tail size distribution, and runtime estimate.
2. Dual-Mode Scalable ES Mining Engine:
   - Exact Combinatorial Subset Enumeration for compact panels (lengths 2..12).
   - High-Dimensional Sign-Consistent Pairwise/Cluster Intersection Mining for
     large omics/transcriptomic datasets (up to 20,000+ genes and sequence lengths 1,000+).
3. Multi-Objective Greedy Set Cover & Single-Cell/Sample R² Reconstruction.
4. Streamlined Deliverables & Visual HTML Summary Report:
   - Optimal_ES_Result.xlsx (5 focused, non-redundant sheets)
   - Analysis_Summary_Report.html (Standalone visual report with charts, heatmap & tables)
   - Anchor_Strategies_Comparison.xlsx (Overview benchmark of 5 greedy anchor strategies)
   - ES_Combinations.csv (Filtered recurring candidate combinations, 2+ Gs)
   - Deliverables_Bundle.zip (Consolidated archive)
"""

import os
import io
import re
import glob
import time
import math
import heapq
import html
import zipfile
import tempfile
import shutil
import xml.etree.ElementTree as ET
from collections import defaultdict
from itertools import combinations
import numpy as np
import pandas as pd
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter


def get_max_distance_point(x, y):
    """Elbow: point furthest from the line joining first and last points (both axes normalized to [0,1])."""
    if len(x) < 3:
        return len(x) // 2
    xr = x.max() - x.min() or 1
    yr = y.max() - y.min()
    if yr == 0:
        return len(x) // 2
    xn, yn = (x - x.min()) / xr, (y - y.min()) / yr
    return int(np.argmax(np.abs(xn - yn) / np.sqrt(2)))


def find_zero_crossing(values):
    ch = np.where(np.diff(np.sign(values)) != 0)[0]
    return int(ch[0]) if len(ch) else len(values) // 2


def find_tails_geometric(values, is_g0=False, min_tail_pct=0.5, max_tail_pct=20.0):
    """
    Automatic geometric elbow tail detection for a single G-vector (lab standard).
    Input:  values of one G vector (one value per feature, at least 10).
    Output: (bottom_idx, top_idx), positions in the SORTED values such that
            negative tail = sorted[:bottom_idx], positive tail = sorted[top_idx:].
    """
    values = np.sort(np.asarray(values, float))
    n = len(values)
    if n < 10:
        raise ValueError('need >= 10 features')
    x = np.arange(n)
    zero_idx = find_zero_crossing(values)
    min_points = max(3, int(n * 0.01))
    zero_idx = max(min_points, min(zero_idx, n - min_points))
    xb, yb = x[:zero_idx], values[:zero_idx]
    bottom_idx = int(xb[get_max_distance_point(xb, yb)]) if len(xb) >= 3 else zero_idx // 2
    if is_g0:
        top_idx = n
    else:
        xt, yt = x[zero_idx:], values[zero_idx:]
        top_idx = int(xt[get_max_distance_point(xt, yt)]) if len(xt) >= 3 else zero_idx + (n - zero_idx) // 2
    min_idx = max(1, int(n * min_tail_pct / 100))
    max_idx = max(min_idx, int(n * max_tail_pct / 100))
    bottom_idx = max(min_idx, min(bottom_idx, max_idx))
    if not is_g0:
        top_idx = max(n - max_idx, min(top_idx, n - min_idx))
    # negative tail = sorted[:bottom_idx], positive tail = sorted[top_idx:]
    return bottom_idx, top_idx


def tail_proteins(names, values, is_g0=False, min_tail_pct=0.5, max_tail_pct=20.0):
    """Wrapper: returns the tail proteins of one G vector with their signs, e.g. {'EGFR': '+', 'CD44': '-'}."""
    values = np.asarray(values, float)
    order = np.argsort(values)
    b, t = find_tails_geometric(values, is_g0, min_tail_pct, max_tail_pct)
    neg = {names[i]: '-' for i in order[:b]}
    pos = {names[i]: '+' for i in order[t:]}
    return {**neg, **pos}


def compute_p_ds_for_length(tail_sizes_per_dataset, n_proteins, L):
    """
    Computes P_ds(L) for each dataset at a specific candidate length L:
      P_g(L) = C(t, L) / C(N_ds, L) * 2^(1 - L)  (if t >= L else 0)
      P_ds(L) = 1 - prod_g (1 - P_g(L))
    `n_proteins` may be a single int N (shared panel) or a dict {ds: N_ds} (heterogeneous panels).
    """
    p_ds = {}
    if L < 1:
        return {ds: 0.0 for ds in tail_sizes_per_dataset}
    is_dict = isinstance(n_proteins, dict)
    sign_factor = 2 ** (1 - L)
    denom_cache = {}
    for ds, tails in tail_sizes_per_dataset.items():
        n_ds = int(n_proteins.get(ds, 0)) if is_dict else int(n_proteins)
        if n_ds < L:
            p_ds[ds] = 0.0
            continue
        denom = denom_cache.get(n_ds)
        if denom is None:
            denom = math.comb(n_ds, L)
            denom_cache[n_ds] = denom
        p_none = 1.0
        for t in tails:
            p_g = (math.comb(t, L) / denom) * sign_factor if t >= L else 0.0
            p_none *= (1.0 - p_g)
        p_ds[ds] = 1.0 - p_none
    return p_ds


def compute_min_es_length(tail_sizes_per_dataset, n_proteins, alpha=0.05):
    """
    Data-driven minimal ES length (L_min), derived statistically from the data instead of a fixed value.
    Supports either a single int `n_proteins` or a per-dataset dict `{ds: N_ds}` for heterogeneous panels.
    """
    all_tails = [t for ts in tail_sizes_per_dataset.values() for t in ts]
    max_n = max(n_proteins.values(), default=0) if isinstance(n_proteins, dict) else int(n_proteins)
    if not all_tails or max_n < 2:
        return None, {}
    max_tail = max(all_tails)
    if max_tail < 2:
        return None, {}
    p_ds = {}
    upper_l = min(max_tail, max_n)
    for L in range(2, upper_l + 1):
        p_ds = compute_p_ds_for_length(tail_sizes_per_dataset, n_proteins, L)
        if p_ds and max(p_ds.values()) <= alpha:
            return L, p_ds
    return None, p_ds


def compute_min_recurrence(p_ds, n_candidates, alpha=0.05, use_bonferroni=True, conditional=True):
    """
    Data-driven minimal recurrence (r_min) via exact Poisson-Binomial DP + optional Bonferroni correction.

    Input:
      p_ds           : {dataset: P_ds} chance that a random ES of the chosen length matches each dataset
      n_candidates   : M, number of candidate ES that were tested (mined signatures)
      alpha          : significance level (default 0.05)
      use_bonferroni : if True (default), uses Bonferroni threshold alpha / M; if False, uses alpha directly
      conditional    : if True (default), conditions on X >= 1 (since mined candidates already appeared in
                       >= 1 dataset): evaluates P(X >= r | X >= 1) = P(X >= r) / P(X >= 1) for r >= 2,
                       eliminating selection-bias false positives on pure noise cohorts.

    Output:
      (r_min, {r: P_tail(r)})   -- r_min is None if even "all datasets" is not significant.
    """
    if not p_ds:
        return None, {0: 1.0}
    dist = [1.0]  # dist[k] = P(exactly k datasets matched)
    for p in p_ds.values():
        p_clamped = max(0.0, min(1.0, float(p)))
        new = [0.0] * (len(dist) + 1)
        for k, v in enumerate(dist):
            new[k] += v * (1.0 - p_clamped)
            new[k + 1] += v * p_clamped
        dist = new
    # O(n) exact reverse cumulative tail: tail[r] = P(X >= r)
    n_dist = len(dist)
    raw_tail = {}
    running = 0.0
    for r in range(n_dist - 1, -1, -1):
        running += dist[r]
        raw_tail[r] = running

    denom = max(1, int(n_candidates)) if use_bonferroni else 1
    threshold = alpha / denom

    if conditional and n_dist > 2:
        p_ge1 = raw_tail.get(1, 0.0)
        if p_ge1 <= 0.0:
            return None, raw_tail
        eval_tail = {r: (1.0 if r <= 1 else raw_tail[r] / p_ge1) for r in range(n_dist)}
        for r in range(2, n_dist):
            if eval_tail[r] <= threshold:
                return r, eval_tail
        return None, eval_tail

    for r in range(1, n_dist):
        if raw_tail[r] <= threshold:
            return r, raw_tail
    return None, raw_tail


def compute_min_recurrence_per_length(
    tail_sizes_per_dataset,
    n_proteins,
    lengths,
    n_candidates,
    alpha=0.05,
    use_bonferroni=True,
    conditional=True
):
    """
    Computes the statistically significant minimal recurrence r_min(L) separately for each
    candidate ES length L in `lengths`, using that length's true chance-match probability P_ds(L)
    while controlling Family-Wise Error Rate across all `n_candidates` (M) tested signatures.
    Returns (r_min_by_len, p_val_by_len).
    """
    r_min_by_len = {}
    p_val_by_len = {}
    for L in sorted(set(int(x) for x in lengths)):
        p_ds_l = compute_p_ds_for_length(tail_sizes_per_dataset, n_proteins, L)
        r_l, p_tail_l = compute_min_recurrence(
            p_ds_l, n_candidates=max(1, int(n_candidates)), alpha=alpha,
            use_bonferroni=use_bonferroni, conditional=conditional
        )
        r_min_by_len[L] = r_l
        p_val_by_len[L] = p_tail_l.get(r_l) if r_l is not None else p_tail_l.get(len(p_ds_l))
    return r_min_by_len, p_val_by_len


def format_r_min_by_len(r_min_by_len, total_rois):
    """Formats a compact human-readable summary of per-length r_min(L), e.g. 'L4>=9, L5>=5, L6+>=2'."""
    if not r_min_by_len:
        return "N/A"
    items = sorted(r_min_by_len.items())
    parts = []
    i = 0
    while i < len(items):
        L_start, r_val = items[i]
        j = i
        while j + 1 < len(items) and items[j + 1][1] == r_val:
            j += 1
        L_end = items[j][0]
        r_str = f">={r_val}" if (r_val is not None and r_val <= total_rois) else "None"
        if L_start == L_end:
            parts.append(f"L{L_start}:{r_str}")
        elif j == len(items) - 1:
            parts.append(f"L{L_start}+:{r_str}")
        else:
            parts.append(f"L{L_start}-{L_end}:{r_str}")
        i = j + 1
    return ", ".join(parts)


# Bounded in-memory LRU cache for parsed SA datasets (avoids double-parsing between Pre-Check and Run)
_INGEST_CACHE = {}
_INGEST_CACHE_ORDER = []
_INGEST_CACHE_MAX = 3


def _build_ingest_cache_key(file_paths, folder_path, min_tail_pct, max_tail_pct):
    sig = []
    if file_paths:
        for p in sorted(file_paths):
            try:
                st = os.stat(p)
                sig.append((os.path.abspath(p), int(st.st_mtime), int(st.st_size)))
            except OSError:
                sig.append((str(p), 0, 0))
    if folder_path:
        try:
            st = os.stat(folder_path)
            sig.append(("DIR:" + os.path.abspath(folder_path), int(st.st_mtime), 0))
        except OSError:
            sig.append(("DIR:" + str(folder_path), 0, 0))
    return (tuple(sig), round(float(min_tail_pct), 4), round(float(max_tail_pct), 4))


def compute_es_g_fit(es_dict, g):
    """
    Quantifies how tightly a matched G-vector `g` represents candidate signature `es_dict`
    (assuming 100% Full-ES Containment P_e <= P_g).
    Higher is better:
      1. overlap_ratio = |P_e| / |P_g|  (exact Jaccard similarity since P_e <= P_g)
      2. energy_ratio  = sum_{p in P_e} |G_p|^2 / sum_{p in P_g} |G_p|^2  (geometric alignment)
      3. mean_mag      = mean_{p in P_e} |G_p|  (loading magnitude strength)
    """
    mags = g.get('magnitudes', {})
    g_cnt = max(1, g.get('count', len(g.get('signs', {}))))
    es_len = max(1, len(es_dict))
    overlap_ratio = es_len / g_cnt
    es_sq = sum(mags.get(p, 1.0) ** 2 for p in es_dict)
    tot_sq = sum(v ** 2 for v in mags.values()) or 1.0
    energy_ratio = es_sq / tot_sq
    mean_mag = sum(mags.get(p, 1.0) for p in es_dict) / es_len
    return overlap_ratio, energy_ratio, mean_mag


def canon_dict(d):
    """Canonical form: alphabetical order; invert signs if first feature sign is negative."""
    s = sorted(d.items(), key=lambda x: x[0])
    if not s:
        return {}
    if s[0][1] == -1:
        return dict((p, -v) for p, v in s)
    return dict(s)


def tuple_to_str(d_or_tuple, max_items=None):
    if isinstance(d_or_tuple, dict):
        items = sorted(d_or_tuple.items())
    else:
        items = sorted(d_or_tuple)
    if max_items and len(items) > max_items:
        shown = " | ".join(f"{p}({'+' if s == 1 else '-'})" for p, s in items[:max_items])
        return f"{shown} ... (+{len(items) - max_items} more)"
    return " | ".join(f"{p}({'+' if s == 1 else '-'})" for p, s in items)


def match_es_g(es_dict, g_signs, g_prots):
    """
    Strict Full-ES Exact Containment Check with Zero Sign Contradictions.
    An ES matches a G-vector IF AND ONLY IF EVERY feature in `es_dict` is present
    in `g_prots` (100% containment, no partial 2-of-8 overlaps) AND all signs are
    either identically aligned ('+') or completely inverted ('-').
    Returns: sign ('+' or '-'), len(es_dict), sorted_es_features.
    """
    if not es_dict:
        return None, 0, []
    es_keys = es_dict.keys()
    if not (es_keys <= g_prots):
        return None, 0, []
    if all(es_dict[p] == g_signs[p] for p in es_keys):
        return '+', len(es_dict), sorted(es_keys)
    if all(es_dict[p] == -g_signs[p] for p in es_keys):
        return '-', len(es_dict), sorted(es_keys)
    return None, 0, []


def compute_r2_vectorized(X_log, G, L, ss_tot_threshold=1e-3):
    """
    Computes cell/sample-level R2 across features (genes/proteins).
    Excludes columns with near-zero total sum of squares.
    """
    X_hat = G @ L.T
    diff = X_log - X_hat
    ss_res = np.sum(diff ** 2, axis=0)
    mean_x = np.mean(X_log, axis=0, keepdims=True)
    ss_tot = np.sum((X_log - mean_x) ** 2, axis=0)
    valid = ss_tot > ss_tot_threshold
    if np.sum(valid) == 0:
        return 0.0
    r2_cells = 1.0 - (ss_res[valid] / ss_tot[valid])
    return float(np.mean(r2_cells))


def _classify_xlsx_fast(source):
    """
    Ultra-fast pre-screen for .xlsx files (reads ONLY xl/workbook.xml and row 1
    of sheet1.xml without loading the full workbook into pandas/openpyxl).
    Skips large non-SA spreadsheets (e.g., 30MB raw single-cell matrices, barcodes,
    transposed tables) in milliseconds.
    Returns: 'sa_matrix', 'tail_table', or None (not a valid SA input file).
    """
    try:
        if hasattr(source, 'seek'):
            source.seek(0)
        with zipfile.ZipFile(source, 'r') as zf:
            names = set(zf.namelist())
            if 'xl/workbook.xml' not in names:
                return None

            # 1. Inspect sheet names (~1 KB XML) for Format A (Gvalues + Lambavalues)
            wb_root = ET.fromstring(zf.read('xl/workbook.xml'))
            sheets = []
            for elem in wb_root.iter():
                if elem.tag.rsplit('}', 1)[-1] == 'sheet':
                    nm = elem.attrib.get('name', '').strip().lower()
                    if nm:
                        sheets.append(nm)
            has_g = any('gvalue' in s or s == 'g' for s in sheets)
            has_l = any('lambavalue' in s or s == 'l' or 'lambda' in s for s in sheets)
            if has_g and has_l:
                return 'sa_matrix'

            # 2. Stream ONLY row 1 of sheet 1 to detect Format B (G1+, G1-, ...)
            sheet_candidates = sorted(
                n for n in names if re.match(r'^xl/worksheets/sheet\d+\.xml$', n)
            )
            if not sheet_candidates:
                return None

            first_row_s_idxs = set()
            first_row_inline = []
            with zf.open(sheet_candidates[0]) as sf:
                in_first_row = False
                for event, elem in ET.iterparse(sf, events=('start', 'end')):
                    tag = elem.tag.rsplit('}', 1)[-1]
                    if event == 'start' and tag == 'row':
                        in_first_row = True
                    elif event == 'end' and tag == 'c' and in_first_row:
                        ctype = elem.attrib.get('t', '')
                        if ctype == 's':
                            for child in elem:
                                if child.tag.rsplit('}', 1)[-1] == 'v' and child.text and child.text.isdigit():
                                    first_row_s_idxs.add(int(child.text))
                        elif ctype in ('inlineStr', 'str'):
                            txt = ''.join(elem.itertext()).strip()
                            if txt:
                                first_row_inline.append(txt)
                    elif event == 'end' and tag == 'row':
                        break

            if any(re.match(r'^G\d+[+-]$', x) for x in first_row_inline):
                return 'tail_table'
            if sum(1 for x in first_row_inline if re.match(r'^G\d+$', x)) >= 2:
                return 'g_matrix'
            if not first_row_s_idxs or 'xl/sharedStrings.xml' not in names:
                return None

            max_idx = max(first_row_s_idxs)
            idx = 0
            g_plain_hits = 0
            with zf.open('xl/sharedStrings.xml') as ssf:
                for _, elem in ET.iterparse(ssf, events=('end',)):
                    if elem.tag.rsplit('}', 1)[-1] == 'si':
                        if idx in first_row_s_idxs:
                            txt = ''.join(elem.itertext()).strip()
                            if re.match(r'^G\d+[+-]$', txt):
                                return 'tail_table'
                            if re.match(r'^G\d+$', txt):
                                g_plain_hits += 1
                        idx += 1
                        elem.clear()
                        if idx > max_idx:
                            break
            if g_plain_hits >= 2:
                return 'g_matrix'
            return None
    except Exception:
        return None
    finally:
        if hasattr(source, 'seek'):
            try:
                source.seek(0)
            except Exception:
                pass


def _derive_sample_name(rel_path, existing_names):
    """
    Derives a clean, unique dataset/ROI name from a file path or ZIP member path.
    Handles both flat files ('P1_ROI_03.xlsx' -> 'P1_ROI_03') and nested lab
    hierarchies ('P1/ROI_03/surprisal analysis/tail_proteins.xlsx' -> 'P1_ROI_03').
    """
    norm = rel_path.replace('\\', '/').strip('/')
    parts = [p for p in norm.split('/') if p]
    if not parts:
        base_candidate = "Dataset"
    else:
        fname = parts[-1]
        base_name = os.path.splitext(fname)[0].strip()
        generic_files = {'data', 'dataset', 'tail_proteins', 'tails', 'sa', 'sa_data', 'g', 'l'}
        generic_dirs = {
            'surprisal analysis', 'surprisal_analysis', 'sa', 'data', 'output',
            'results', 'input'
        }
        dir_parts = [
            p.strip() for p in parts[:-1]
            if p.strip().lower() not in generic_dirs
            and not p.strip().lower().startswith('sa_es_upload_')
            and not re.match(r'^[a-zA-Z]:$', p.strip())
        ]
        if base_name.lower() in generic_files:
            if len(dir_parts) >= 2:
                # e.g. P1 + ROI_03 -> P1_ROI_03 (avoid duplicating prefix if already present)
                p_prev, p_last = dir_parts[-2], dir_parts[-1]
                base_candidate = p_last if p_last.lower().startswith(p_prev.lower() + '_') else f"{p_prev}_{p_last}"
            elif len(dir_parts) == 1:
                base_candidate = dir_parts[-1]
            else:
                base_candidate = base_name
        else:
            base_candidate = base_name
            if base_candidate in existing_names and dir_parts:
                base_candidate = f"{dir_parts[-1]}_{base_name}"

    sample_name = base_candidate
    suffix = 2
    while sample_name in existing_names:
        sample_name = f"{base_candidate}_{suffix}"
        suffix += 1
    return sample_name


def _extract_tails_for_vector(prots, vals, min_tail_pct=0.5, max_tail_pct=20.0, fallback_threshold=0.05):
    """
    Extracts tail features and signs for one continuous G-vector using the lab's
    automatic geometric elbow algorithm (`tail_proteins`). Falls back to a magnitude
    cutoff only for tiny synthetic/toy tables with fewer than 10 features.
    """
    val_map = dict(zip(prots, vals))
    if len(prots) >= 10:
        tp = tail_proteins(prots, vals, is_g0=False, min_tail_pct=min_tail_pct, max_tail_pct=max_tail_pct)
        signs = {p: (1 if s == '+' else -1) for p, s in tp.items()}
        magnitudes = {p: float(abs(val_map[p])) for p in tp}
    else:
        signs = {}
        magnitudes = {}
        thr = fallback_threshold if fallback_threshold is not None else 0.05
        for p_name, val in zip(prots, vals):
            if abs(val) >= thr:
                signs[p_name] = 1 if val > 0 else -1
                magnitudes[p_name] = float(abs(val))
    return signs, magnitudes


def _fast_read_numeric_l_xlsx(l_source):
    """
    Ultra-fast (~8-10x faster than openpyxl DOM) exact reader for dense numeric L.xlsx sheets.
    Falls back transparently to pandas.read_excel whenever cells are sparse or non-numeric.
    Returns numpy array of L0..L{k} columns ordered by index, or None if fallback is needed.
    """
    try:
        if hasattr(l_source, 'seek'):
            l_source.seek(0)
        with zipfile.ZipFile(l_source, 'r') as zf:
            names = zf.namelist()
            sheet_candidates = sorted(n for n in names if n.startswith('xl/worksheets/sheet') and n.endswith('.xml'))
            if not sheet_candidates:
                return None
            ss_name = [n for n in names if n.endswith('sharedStrings.xml')]
            ss = []
            if ss_name:
                ss = re.findall(r'<t[^>]*>([^<]*)</t>', zf.read(ss_name[0]).decode('utf-8', 'ignore'))
            xml = zf.read(sheet_candidates[0]).decode('utf-8', 'ignore')
            m_row1 = re.search(r'<row[^>]*>(.*?)</row>', xml)
            if not m_row1:
                return None
            hdrs = []
            for cm in re.finditer(r'<c([^>]*)>(.*?)</c>', m_row1.group(1)):
                attrs, body = cm.group(1), cm.group(2)
                vm = re.search(r'<v>([^<]*)</v>', body)
                if not vm:
                    hdrs.append('')
                    continue
                v = vm.group(1)
                if 't="s"' in attrs and v.isdigit() and int(v) < len(ss):
                    hdrs.append(ss[int(v)])
                else:
                    hdrs.append(v)
            n_cols = len(hdrs)
            l_idx = sorted(
                [i for i, h in enumerate(hdrs) if re.match(r'^L\d+$', h.strip())],
                key=lambda i: int(hdrs[i].strip()[1:])
            )
            if n_cols == 0 or not l_idx:
                return None
            rest = xml[m_row1.end():]
            # Guarantee strictly dense numeric data rows (no string cells, no missing cells)
            if 't="s"' in rest or 't="str"' in rest or 't="inlineStr"' in rest:
                return None
            row_count = rest.count('<row')
            all_v = re.findall(r'<v>([^<]+)</v>', rest)
            if row_count == 0 or len(all_v) != row_count * n_cols:
                return None
            mat = np.array(all_v, dtype=np.float64).reshape(row_count, n_cols)
            return mat[:, l_idx]
    except Exception:
        return None
    finally:
        if hasattr(l_source, 'seek'):
            try:
                l_source.seek(0)
            except Exception:
                pass


def _read_active_g_nums_from_tail_header(tail_source):
    """Quickly reads row 1 of a tail_proteins.xlsx file via XML (with pandas fallback) to get active significant G indices."""
    try:
        if hasattr(tail_source, 'seek'):
            tail_source.seek(0)
        try:
            with zipfile.ZipFile(tail_source, 'r') as zf:
                names = zf.namelist()
                ss_name = [n for n in names if n.endswith('sharedStrings.xml')]
                if ss_name:
                    ss_text = zf.read(ss_name[0]).decode('utf-8', 'ignore')
                    g_hdrs = re.findall(r'<t[^>]*>(G\d+[+-])</t>', ss_text)
                    if g_hdrs:
                        return sorted(set(int(re.search(r'G(\d+)', h).group(1)) for h in g_hdrs))
        except Exception:
            pass
        if hasattr(tail_source, 'seek'):
            tail_source.seek(0)
        df_hdr = pd.read_excel(tail_source, nrows=0)
        g_cols = [c for c in df_hdr.columns if re.match(r'^G\d+[+-]$', str(c).strip())]
        nums = sorted(set(int(re.search(r'G(\d+)', str(c)).group(1)) for c in g_cols))
        return nums if nums else None
    except Exception:
        return None
    finally:
        if hasattr(tail_source, 'seek'):
            try:
                tail_source.seek(0)
            except Exception:
                pass


def parse_split_gl_sample(g_source, l_source, sample_name, active_g_nums=None,
                          min_tail_pct=0.5, max_tail_pct=20.0):
    """
    Parses paired separate G.xlsx + L.xlsx files from an ROI folder, extracts tails
    via the automatic geometric elbow algorithm (`tail_proteins`), and computes true
    variance weights w(g) and R² baseline.
    """
    if hasattr(g_source, 'seek'):
        g_source.seek(0)
    raw_g = pd.read_excel(g_source, header=None)
    h_idx = 0
    for r in range(min(10, raw_g.shape[0])):
        row = [str(x).strip() for x in raw_g.iloc[r].tolist()]
        if any(re.match(r'^G\d+$', x) for x in row):
            h_idx = r
            break

    prot_col = 0
    for c in range(raw_g.shape[1]):
        col_vals = [str(x).strip().upper() for x in raw_g.iloc[h_idx + 1:, c].dropna()]
        if any(len(v) > 1 and not v.replace('.', '', 1).replace('-', '', 1).replace('E', '', 1).isdigit() for v in col_vals[:50]):
            prot_col = c
            break

    df_g_data = raw_g.iloc[h_idx + 1:, :].copy()
    prots = [p for p in df_g_data[prot_col].astype(str).str.strip().str.upper().tolist() if p and p != 'NAN']
    df_g_data = df_g_data.iloc[:len(prots), :]

    g_cols = {}
    for c in range(raw_g.shape[1]):
        hdr = str(raw_g.iloc[h_idx, c]).strip()
        if re.match(r'^G\d+$', hdr):
            g_cols[hdr] = c

    n_comps = len(g_cols)
    G_full = np.zeros((len(prots), n_comps))
    for i in range(n_comps):
        g_key = f"G{i}"
        if g_key in g_cols:
            G_full[:, i] = pd.to_numeric(df_g_data[g_cols[g_key]], errors='coerce').fillna(0.0).values

    L_full = None
    X_log = None
    r2_full = None
    l_energies = None
    n_cells = 0

    if l_source is not None:
        L_fast = _fast_read_numeric_l_xlsx(l_source)
        if L_fast is not None:
            n_c = min(n_comps, L_fast.shape[1])
            G_full = G_full[:, :n_c]
            L_full = np.nan_to_num(L_fast[:, :n_c], nan=0.0)
        else:
            if hasattr(l_source, 'seek'):
                l_source.seek(0)
            raw_l = pd.read_excel(l_source)
            l_cols = sorted(
                [c for c in raw_l.columns if re.match(r'^L\d+$', str(c).strip())],
                key=lambda x: int(re.search(r'\d+', str(x)).group(0))
            )
            n_c = min(n_comps, len(l_cols))
            G_full = G_full[:, :n_c]
            L_full = raw_l[l_cols[:n_c]].apply(pd.to_numeric, errors='coerce').fillna(0.0).values
        n_comps = n_c
        n_cells = L_full.shape[0]
        X_log = G_full @ L_full.T
        l_energies = np.sum(L_full ** 2, axis=0)

    if active_g_nums:
        g_nums = [k for k in active_g_nums if 1 <= k < n_comps]
    else:
        g_nums = list(range(1, n_comps))

    if L_full is not None and X_log is not None:
        dev_energy = float(np.sum([l_energies[k] for k in g_nums])) if g_nums else 1.0
        r2_full = compute_r2_vectorized(X_log, G_full[:, [0] + g_nums], L_full[:, [0] + g_nums])
    else:
        dev_energy = 1.0

    sample_g_vectors = []
    for g_num in g_nums:
        vals = G_full[:, g_num]
        signs, magnitudes = _extract_tails_for_vector(
            prots, vals, min_tail_pct=min_tail_pct, max_tail_pct=max_tail_pct
        )
        w = float(l_energies[g_num] / dev_energy) if (l_energies is not None and dev_energy > 0) else (1.0 / len(g_nums) if g_nums else 0.0)
        sample_g_vectors.append({
            'gkey': f"{sample_name}_G{g_num}",
            'roi': sample_name,
            'g_num': g_num,
            'signs': signs,
            'magnitudes': magnitudes,
            'prots': set(signs.keys()),
            'count': len(signs),
            'weight': w
        })

    sample_info = {
        'roi_id': sample_name,
        'proteins': prots,
        'n_cells': n_cells,
        'G_all': G_full if L_full is not None else None,
        'L_all': L_full,
        'X_log': X_log,
        'r2_full': r2_full,
        'l_energies': l_energies,
        'dev_energy': dev_energy
    }
    return sample_info, sample_g_vectors


def parse_excel_sample(file_path, sample_name, min_tail_pct=0.5, max_tail_pct=20.0):
    """
    Parses a single Excel file (or BytesIO stream) containing either:
    1. 'Gvalues' and 'Lambavalues' sheets (Surprisal Analysis Matrix -> automatic geometric elbow tails)
    2. A standalone continuous G matrix sheet (columns G0, G1, ... -> automatic geometric elbow tails)
    3. A pre-extracted tail_proteins sheet (columns with G*+ and G*-)
    """
    if hasattr(file_path, 'seek'):
        file_path.seek(0)
    xl = pd.ExcelFile(file_path)
    sheet_names_lower = [s.lower() for s in xl.sheet_names]

    # Format 1: Gvalues & Lambavalues
    has_g = any('gvalue' in s or s == 'g' for s in sheet_names_lower)
    has_l = any('lambavalue' in s or s == 'l' or 'lambda' in s for s in sheet_names_lower)

    if has_g and has_l:
        g_sheet = [s for s in xl.sheet_names if 'gvalue' in s.lower() or s.lower() == 'g'][0]
        l_sheet = [s for s in xl.sheet_names if 'lambavalue' in s.lower() or s.lower() == 'l' or 'lambda' in s.lower()][0]

        raw_g = xl.parse(g_sheet, header=None)
        h_idx = None
        for r in range(min(10, raw_g.shape[0])):
            row = [str(x).strip() for x in raw_g.iloc[r].tolist()]
            if any(re.match(r'^G\d+$', x) for x in row):
                h_idx = r
                break
        if h_idx is None:
            h_idx = 0

        # Find feature (protein/gene) marker column
        prot_col = None
        for c in range(raw_g.shape[1]):
            col_vals = [str(x).strip().upper() for x in raw_g.iloc[h_idx+1:, c].dropna()]
            if any(len(v) > 1 and not v.replace('.', '', 1).replace('-', '', 1).replace('E', '', 1).isdigit() for v in col_vals[:50]):
                prot_col = c
                break
        if prot_col is None:
            prot_col = 0

        df_g_data = raw_g.iloc[h_idx+1:, :].copy()
        prots = [p for p in df_g_data[prot_col].astype(str).str.strip().str.upper().tolist() if p and p != 'NAN']
        df_g_data = df_g_data.iloc[:len(prots), :]

        g_cols = {}
        for c in range(raw_g.shape[1]):
            hdr = str(raw_g.iloc[h_idx, c]).strip()
            if re.match(r'^G\d+$', hdr):
                g_cols[hdr] = c

        n_comps = len(g_cols)
        G_full = np.zeros((len(prots), n_comps))
        for i in range(n_comps):
            g_key = f"G{i}"
            if g_key in g_cols:
                G_full[:, i] = pd.to_numeric(df_g_data[g_cols[g_key]], errors='coerce').fillna(0.0).values

        raw_l = xl.parse(l_sheet)
        l_cols = [c for c in raw_l.columns if re.match(r'^L\d+$', str(c).strip())]
        l_cols = sorted(l_cols, key=lambda x: int(re.search(r'\d+', str(x)).group(0)))
        L_full = raw_l[l_cols].apply(pd.to_numeric, errors='coerce').fillna(0.0).values

        X_log = G_full @ L_full.T
        r2_full = compute_r2_vectorized(X_log, G_full, L_full)

        l_energies = np.sum(L_full ** 2, axis=0)
        dev_energy = float(np.sum(l_energies[1:])) if len(l_energies) > 1 else 1.0

        sample_g_vectors = []
        for g_num in range(1, n_comps):
            vals = G_full[:, g_num]
            signs, magnitudes = _extract_tails_for_vector(
                prots, vals, min_tail_pct=min_tail_pct, max_tail_pct=max_tail_pct
            )
            w = float(l_energies[g_num] / dev_energy) if dev_energy > 0 else 0.0
            sample_g_vectors.append({
                'gkey': f"{sample_name}_G{g_num}",
                'roi': sample_name,
                'g_num': g_num,
                'signs': signs,
                'magnitudes': magnitudes,
                'prots': set(signs.keys()),
                'count': len(signs),
                'weight': w
            })

        sample_info = {
            'roi_id': sample_name,
            'proteins': prots,
            'n_cells': L_full.shape[0],
            'G_all': G_full,
            'L_all': L_full,
            'X_log': X_log,
            'r2_full': r2_full,
            'l_energies': l_energies,
            'dev_energy': dev_energy
        }
        return sample_info, sample_g_vectors

    # Format 2: Pre-extracted Tail proteins/genes table (G1+, G1-, ...) or standalone G matrix (G0, G1, ...)
    df_tail = xl.parse(0)
    g_cols = [c for c in df_tail.columns if re.match(r'^G\d+[+-]$', str(c).strip())]
    if not g_cols:
        # Check if standalone continuous G matrix (G0, G1, G2...)
        plain_g_cols = [c for c in df_tail.columns if re.match(r'^G\d+$', str(c).strip())]
        if len(plain_g_cols) >= 2:
            if hasattr(file_path, 'seek'):
                file_path.seek(0)
            return parse_split_gl_sample(
                file_path, None, sample_name,
                min_tail_pct=min_tail_pct, max_tail_pct=max_tail_pct
            )

    g_nums = sorted(set(int(re.search(r'G(\d+)', str(c)).group(1)) for c in g_cols))

    sample_g_vectors = []
    all_prots = set()
    for n in g_nums:
        signs = {}
        magnitudes = {}
        for s, col, val_col in [('+', f'G{n}+', f'G{n}+Value'), ('-', f'G{n}-', f'G{n}-Value')]:
            if col in df_tail.columns:
                has_val_col = val_col in df_tail.columns
                col_series = df_tail[col].dropna()
                total_in_col = max(1, len(col_series))
                for rank_idx, (row_i, p_raw) in enumerate(col_series.items()):
                    p = str(p_raw).strip().upper()
                    if p and p != 'NAN':
                        signs[p] = 1 if s == '+' else -1
                        mag = None
                        if has_val_col:
                            try:
                                v_num = float(df_tail.at[row_i, val_col])
                                if not math.isnan(v_num):
                                    mag = abs(v_num)
                            except Exception:
                                mag = None
                        magnitudes[p] = mag if mag is not None else (1.0 + (total_in_col - rank_idx) / total_in_col)
                        all_prots.add(p)
        if len(signs) >= 1:
            sample_g_vectors.append({
                'gkey': f"{sample_name}_G{n}",
                'roi': sample_name,
                'g_num': n,
                'signs': signs,
                'magnitudes': magnitudes,
                'prots': set(signs.keys()),
                'count': len(signs),
                'weight': 1.0 / len(g_nums) if g_nums else 0.0
            })

    sample_info = {
        'roi_id': sample_name,
        'proteins': sorted(list(all_prots)),
        'n_cells': 0,
        'G_all': None,
        'L_all': None,
        'X_log': None,
        'r2_full': None,
        'l_energies': None,
        'dev_energy': 1.0
    }
    return sample_info, sample_g_vectors


def ingest_user_data(file_paths=None, folder_path=None, min_tail_pct=0.5, max_tail_pct=20.0):
    """
    Ingests user-supplied Excel files, ZIP archives, or directories.
    - Uses ultra-fast XML pre-screening (_classify_xlsx_fast) to skip non-SA Excel
      files without loading them into memory.
    - Automatically pairs separate G.xlsx + L.xlsx files inside an ROI folder (running
      the lab's geometric elbow tail detector and true R² reconstruction).
    - Reads ZIP archives directly in memory (BytesIO) without extracting junk files to disk.
    """
    all_g_data = []
    all_roi_info = {}
    skipped_invalid = 0

    cache_key = _build_ingest_cache_key(file_paths, folder_path, min_tail_pct, max_tail_pct)
    if cache_key in _INGEST_CACHE:
        cached_rois, cached_gs = _INGEST_CACHE[cache_key]
        return cached_rois, cached_gs

    def _is_redundant_aux_tail(fn_low, has_canonical_tail):
        """Generic rule: if a folder contains canonical `tail_proteins.xlsx`, skip other `*tail*.xls*` duplicates."""
        return has_canonical_tail and fn_low != 'tail_proteins.xlsx' and 'tail' in fn_low

    def _register_sample(sample_name, s_info, s_g_vecs):
        nonlocal skipped_invalid
        if s_g_vecs:
            all_roi_info[sample_name] = s_info
            for g in s_g_vecs:
                g['g_idx'] = len(all_g_data)
                all_g_data.append(g)
        else:
            skipped_invalid += 1

    def _process_source(source_obj, rel_path, is_xlsx=True):
        nonlocal skipped_invalid
        if is_xlsx:
            kind = _classify_xlsx_fast(source_obj)
            if kind is None:
                skipped_invalid += 1
                return
        sample_name = _derive_sample_name(rel_path, all_roi_info)
        try:
            s_info, s_g_vecs = parse_excel_sample(
                source_obj, sample_name,
                min_tail_pct=min_tail_pct, max_tail_pct=max_tail_pct
            )
            _register_sample(sample_name, s_info, s_g_vecs)
        except Exception as e:
            skipped_invalid += 1
            print(f"Warning: Failed parsing file {rel_path}: {e}")

    found_any_excel = False

    if file_paths:
        if isinstance(file_paths, str):
            file_paths = [file_paths]
        for fp in file_paths:
            if fp.lower().endswith('.zip'):
                with zipfile.ZipFile(fp, 'r') as zf:
                    dir_members = defaultdict(dict)
                    for info in zf.infolist():
                        if info.is_dir():
                            continue
                        mname = info.filename.replace('\\', '/')
                        if '__MACOSX/' in mname:
                            continue
                        fname = os.path.basename(mname)
                        if fname.startswith('~$') or fname.startswith('.'):
                            continue
                        if fname.lower().endswith(('.xlsx', '.xls')):
                            found_any_excel = True
                            mdir = os.path.dirname(mname)
                            dir_members[mdir][fname.lower()] = (mname, fname, info)

                    for mdir in sorted(dir_members.keys()):
                        fmap = dir_members[mdir]
                        # Paired G.xlsx + L.xlsx in same ROI folder -> geometric elbow + real R²
                        if 'g.xlsx' in fmap and 'l.xlsx' in fmap:
                            g_mname, _, g_info = fmap['g.xlsx']
                            _, _, l_info = fmap['l.xlsx']
                            active_nums = None
                            if 'tail_proteins.xlsx' in fmap:
                                active_nums = _read_active_g_nums_from_tail_header(io.BytesIO(zf.read(fmap['tail_proteins.xlsx'][2])))
                            sample_name = _derive_sample_name(g_mname, all_roi_info)
                            try:
                                s_info, s_g_vecs = parse_split_gl_sample(
                                    io.BytesIO(zf.read(g_info)), io.BytesIO(zf.read(l_info)),
                                    sample_name, active_g_nums=active_nums,
                                    min_tail_pct=min_tail_pct, max_tail_pct=max_tail_pct
                                )
                                _register_sample(sample_name, s_info, s_g_vecs)
                            except Exception as e:
                                skipped_invalid += 1
                                print(f"Warning: Failed parsing paired G/L in {mdir}: {e}")
                            skipped_invalid += max(0, len(fmap) - 2)
                            continue

                        has_canonical_tail = 'tail_proteins.xlsx' in fmap
                        for fn_low in sorted(fmap.keys()):
                            mname, fname, info = fmap[fn_low]
                            if _is_redundant_aux_tail(fn_low, has_canonical_tail):
                                skipped_invalid += 1
                                continue
                            is_xlsx = fn_low.endswith('.xlsx')
                            try:
                                buf = io.BytesIO(zf.read(info))
                                _process_source(buf, mname, is_xlsx=is_xlsx)
                            except Exception as e:
                                skipped_invalid += 1
                                print(f"Warning: Failed reading ZIP member {mname}: {e}")
            elif fp.lower().endswith(('.xlsx', '.xls')) and not os.path.basename(fp).startswith('~$'):
                found_any_excel = True
                _process_source(fp, os.path.basename(fp), is_xlsx=fp.lower().endswith('.xlsx'))

    if folder_path and os.path.isdir(folder_path):
        for root, _, files in os.walk(folder_path):
            fmap = {f.lower(): f for f in files if not f.startswith('~$') and not f.startswith('.') and f.lower().endswith(('.xlsx', '.xls'))}
            if not fmap:
                continue
            found_any_excel = True
            if 'g.xlsx' in fmap and 'l.xlsx' in fmap:
                g_path = os.path.join(root, fmap['g.xlsx'])
                l_path = os.path.join(root, fmap['l.xlsx'])
                active_nums = None
                if 'tail_proteins.xlsx' in fmap:
                    active_nums = _read_active_g_nums_from_tail_header(os.path.join(root, fmap['tail_proteins.xlsx']))
                rel = os.path.relpath(g_path, folder_path)
                sample_name = _derive_sample_name(rel, all_roi_info)
                try:
                    s_info, s_g_vecs = parse_split_gl_sample(
                        g_path, l_path, sample_name, active_g_nums=active_nums,
                        min_tail_pct=min_tail_pct, max_tail_pct=max_tail_pct
                    )
                    _register_sample(sample_name, s_info, s_g_vecs)
                except Exception as e:
                    skipped_invalid += 1
                    print(f"Warning: Failed parsing paired G/L in {root}: {e}")
                skipped_invalid += max(0, len(fmap) - 2)
                continue

            has_canonical_tail = 'tail_proteins.xlsx' in fmap
            for fn_low in sorted(fmap.keys()):
                f = fmap[fn_low]
                if _is_redundant_aux_tail(fn_low, has_canonical_tail):
                    skipped_invalid += 1
                    continue
                fpath = os.path.join(root, f)
                rel = os.path.relpath(fpath, folder_path)
                _process_source(fpath, rel, is_xlsx=fn_low.endswith('.xlsx'))

    if not found_any_excel:
        raise ValueError("No valid Excel spreadsheet files (.xlsx / .xls) found in the uploaded input.")

    if skipped_invalid > 0:
        print(f"[Ingest] Loaded {len(all_roi_info)} valid SA dataset(s); skipped {skipped_invalid} non-SA / auxiliary Excel file(s).")

    if not all_g_data:
        raise ValueError("Could not extract any valid G-vectors from the provided files. Please verify that the Excel sheets match Format A (Gvalues/Lambavalues or paired G.xlsx/L.xlsx) or Format B (G1+/G1- Tails).")

    _INGEST_CACHE[cache_key] = (all_roi_info, all_g_data)
    _INGEST_CACHE_ORDER.append(cache_key)
    while len(_INGEST_CACHE_ORDER) > _INGEST_CACHE_MAX:
        old_k = _INGEST_CACHE_ORDER.pop(0)
        _INGEST_CACHE.pop(old_k, None)

    return all_roi_info, all_g_data


def inspect_user_data(
    file_paths=None,
    min_tail_pct=0.5,
    max_tail_pct=20.0,
    alpha=0.05,
    alpha_length=None,
    alpha_recurrence=None,
    use_bonferroni=True
):
    """
    Pre-Flight Dataset Inspection before running the full greedy algorithm.
    Returns counts of datasets, G-vectors, unique & shared genes/proteins,
    tail length distribution, statistical auto-parameters (L_min, L_max, max P_ds, est. r_min),
    and estimated runtime.
    """
    roi_info, g_data = ingest_user_data(
        file_paths=file_paths,
        min_tail_pct=min_tail_pct, max_tail_pct=max_tail_pct
    )
    num_datasets = len(roi_info)
    total_g = len(g_data)
    alpha_len = max(1e-6, min(0.5, float(alpha if alpha_length is None else alpha_length)))
    alpha_rec = max(1e-6, min(0.5, float(alpha if alpha_recurrence is None else alpha_recurrence)))
    use_bonferroni = bool(use_bonferroni)

    # Feature sets per dataset (all features present in dataset)
    dataset_feature_sets = []
    for r_id, info in roi_info.items():
        pset = set(info.get('proteins', []))
        if not pset:
            pset = set().union(*(g['prots'] for g in g_data if g['roi'] == r_id))
        dataset_feature_sets.append(pset)

    all_features = set().union(*dataset_feature_sets) if dataset_feature_sets else set()
    shared_all_datasets = set.intersection(*dataset_feature_sets) if dataset_feature_sets else set()

    feat_dataset_counts = defaultdict(int)
    for pset in dataset_feature_sets:
        for p in pset:
            feat_dataset_counts[p] += 1
    shared_2plus_datasets = {p for p, c in feat_dataset_counts.items() if c >= 2} if num_datasets > 1 else all_features

    # Active tail features (extracted via geometric elbow or pre-extracted tails)
    active_tail_features = set().union(*(g['prots'] for g in g_data)) if g_data else set()

    tail_lengths = [g['count'] for g in g_data if g['count'] > 0]
    min_tail = int(min(tail_lengths)) if tail_lengths else 0
    med_tail = int(np.median(tail_lengths)) if tail_lengths else 0
    max_tail = int(max(tail_lengths)) if tail_lengths else 0

    # Statistical data-driven parameter preview (per-dataset N_ds, L_min, L_max = max_tail, estimated r_min(L))
    tail_sizes_per_ds = defaultdict(list)
    for g in g_data:
        tail_sizes_per_ds[g['roi']].append(g['count'])
    n_proteins_per_ds = {
        r_id: len(set(info.get('proteins', [])) or set().union(*(g['prots'] for g in g_data if g['roi'] == r_id)))
        for r_id, info in roi_info.items()
    }
    auto_l_min, auto_p_ds = compute_min_es_length(tail_sizes_per_ds, n_proteins=n_proteins_per_ds, alpha=alpha_len)
    auto_l_max = max(2, max_tail)
    auto_max_p_ds = round(max(auto_p_ds.values()), 5) if auto_p_ds else None

    eff_l_min = auto_l_min if auto_l_min is not None else max(2, min(3, auto_l_max))
    est_load = estimate_combinatorial_load(g_data, eff_l_min, auto_l_max) if auto_l_max >= eff_l_min else 0
    est_m = max(1, est_load) if est_load > 0 else 1
    preview_lengths = list(range(eff_l_min, auto_l_max + 1)) if auto_l_max >= eff_l_min else [eff_l_min]
    raw_r_prev, _ = (
        compute_min_recurrence_per_length(
            tail_sizes_per_ds, n_proteins=n_proteins_per_ds, lengths=preview_lengths,
            n_candidates=est_m, alpha=alpha_rec, use_bonferroni=use_bonferroni
        )
        if auto_p_ds else ({}, {})
    )
    r_prev_adj = {
        L: (1 if num_datasets == 1 else (max(2, int(r_l)) if r_l is not None else num_datasets + 1))
        for L, r_l in raw_r_prev.items()
    }
    auto_r_min_est = r_prev_adj.get(eff_l_min)
    if auto_r_min_est is not None and auto_r_min_est > num_datasets:
        auto_r_min_est = None
    auto_r_min_summary = format_r_min_by_len(r_prev_adj, num_datasets) if r_prev_adj else "N/A"

    sug_min = eff_l_min
    sug_max = max(sug_min, auto_l_max)

    # Estimate runtime in seconds (cached post-precheck run is fast!)
    est_sec = round(1.0 + 0.0018 * total_g + 0.015 * num_datasets + (0.0001 * len(all_features)), 1)
    est_sec = max(0.5, min(est_sec, 60.0))

    return {
        'num_datasets': num_datasets,
        'total_g_vectors': total_g,
        'total_unique_features': len(all_features),
        'active_tail_features': len(active_tail_features),
        'shared_all_datasets': len(shared_all_datasets),
        'shared_2plus_datasets': len(shared_2plus_datasets),
        'min_tail_len': min_tail,
        'median_tail_len': med_tail,
        'max_tail_len': max_tail,
        'suggested_min_len': sug_min,
        'suggested_max_len': sug_max,
        'auto_l_min': auto_l_min,
        'auto_l_max': auto_l_max,
        'auto_max_p_ds': auto_max_p_ds,
        'auto_r_min_est': auto_r_min_est,
        'auto_r_min_summary': auto_r_min_summary,
        'auto_alpha': alpha,
        'estimated_time_sec': est_sec,
        'dataset_names': list(roi_info.keys())
    }


def _truncate_signature(sign_dict, mag_dict, target_len):
    """Selects the top `target_len` features ordered by magnitude (then alphabetically)."""
    if len(sign_dict) <= target_len:
        return dict(sign_dict)
    ranked = sorted(sign_dict.keys(), key=lambda p: (-mag_dict.get(p, 1.0), p))[:target_len]
    return {p: sign_dict[p] for p in ranked}


def estimate_combinatorial_load(g_data, min_es_length, max_es_length):
    """
    Computes exact mathematical combinatorial workload sum_{g} sum_{k=min}^{max} C(|G|, k).
    Returns total subset count across all G-vectors.
    """
    total_subsets = 0
    for g in g_data:
        n = g.get('count', len(g.get('signs', {})))
        if n >= min_es_length:
            for k in range(min_es_length, min(n + 1, max_es_length + 1)):
                total_subsets += math.comb(n, k)
    return total_subsets


def mine_candidate_signatures(
    g_data,
    min_es_length=3,
    max_es_length=8,
    mining_mode="Auto",
    exact_subset_limit=3500000
):
    """
    Scalable Candidate ES Mining Engine with Full User Control:
    - "Exact": Forces exhaustive combinatorial enumeration C(|G|, k) for all G-vectors.
      Guarantees 100% mathematical completeness.
    - "Intersection": Forces scalable sign-consistent pairwise and cluster intersection mining.
      Computes direct (+) and inverse (-) concordant intersections across all active G-vectors.
    - "Auto" (Default): Computes the exact combinatorial load sum(C(|G|, k)). If tractable
      (<= exact_subset_limit subsets, default 3,500,000), performs exact enumeration; if the space
      exceeds this bound, automatically and safely transitions to sign-consistent intersection mining.
    """
    total_subsets = estimate_combinatorial_load(g_data, min_es_length, max_es_length)
    exact_subset_limit = max(1000, int(exact_subset_limit))
    
    # Decide mining mode transparently based on mode parameter and combinatorial load
    if mining_mode == "Exact":
        use_exact = True
    elif mining_mode == "Intersection":
        use_exact = False
    else:  # "Auto"
        use_exact = (total_subsets <= exact_subset_limit)

    seen_combos = defaultdict(list)

    if use_exact:
        for idx_g, g in enumerate(g_data):
            # Sort ONCE per G-vector so every combinations(items, k) tuple is already sorted!
            items = sorted(g['signs'].items(), key=lambda x: x[0])
            n = len(items)
            gi = g.get('g_idx', idx_g)
            for k in range(min_es_length, min(n + 1, max_es_length + 1)):
                for c in combinations(items, k):
                    ct = c if c[0][1] == 1 else tuple((p, -s) for p, s in c)
                    seen_combos[ct].append(gi)
        mode_desc = f"Exact Combinatorial Enumeration ({total_subsets:,} subsets evaluated)"
        return seen_combos, mode_desc

    # Scalable Sign-Consistent Intersection Mining
    candidate_cts = set()

    # A. Add bounded full G-vector tails for vectors with count >= min_es_length
    for g in g_data:
        if g['count'] >= min_es_length:
            target_lengths = {min(g['count'], max_es_length), min_es_length}
            mid_len = (min_es_length + min(g['count'], max_es_length)) // 2
            if min_es_length <= mid_len <= max_es_length:
                target_lengths.add(mid_len)
            for target_l in target_lengths:
                if min_es_length <= target_l <= max_es_length:
                    sub_d = _truncate_signature(g['signs'], g.get('magnitudes', {}), target_l)
                    cd = canon_dict(sub_d)
                    if len(cd) >= min_es_length:
                        candidate_cts.add(tuple(sorted(cd.items())))

    # B. Pairwise Direct & Inverse Sign-Consistent Intersections across all active G-vectors
    valid_gs = [g for g in g_data if g['count'] >= min_es_length]
    n_v = len(valid_gs)
    for i in range(n_v):
        ga = valid_gs[i]
        prots_a = ga['prots']
        signs_a = ga['signs']
        mags_a = ga.get('magnitudes', {})
        for j in range(i + 1, n_v):
            gb = valid_gs[j]
            common = prots_a & gb['prots']
            if len(common) < min_es_length:
                continue
            signs_b = gb['signs']
            mags_b = gb.get('magnitudes', {})

            # Direct concordant markers
            same_p = [p for p in common if signs_a[p] == signs_b[p]]
            # Inverse concordant markers
            opp_p = [p for p in common if signs_a[p] == -signs_b[p]]

            for concordant_list in (same_p, opp_p):
                c_len = len(concordant_list)
                if c_len >= min_es_length:
                    comb_signs = {p: signs_a[p] for p in concordant_list}
                    comb_mags = {p: (mags_a.get(p, 1.0) + mags_b.get(p, 1.0)) * 0.5 for p in concordant_list}
                    lengths_to_extract = {min(c_len, max_es_length), min_es_length}
                    if c_len >= (min_es_length + max_es_length) // 2:
                        lengths_to_extract.add(min(c_len, (min_es_length + max_es_length) // 2))
                    for tl in lengths_to_extract:
                        if min_es_length <= tl <= max_es_length:
                            sub_d = _truncate_signature(comb_signs, comb_mags, tl)
                            cd = canon_dict(sub_d)
                            if len(cd) >= min_es_length:
                                candidate_cts.add(tuple(sorted(cd.items())))

    # C. Supplement with feature subsets for compact panels (<=100 G-vectors) where C(n, k) is small
    if len(g_data) <= 100:
        for g in g_data:
            if g['count'] >= min_es_length:
                trunc_len = min(12, g['count'])
                if math.comb(trunc_len, min(trunc_len, min_es_length)) <= 500:
                    top_sub = _truncate_signature(g['signs'], g.get('magnitudes', {}), trunc_len)
                    items = sorted(top_sub.items(), key=lambda x: x[0])
                    for k in range(min_es_length, min(len(items) + 1, min(max_es_length, 8) + 1)):
                        if math.comb(len(items), k) <= 1000:
                            for c in combinations(items, k):
                                ct = c if c[0][1] == 1 else tuple((p, -s) for p, s in c)
                                candidate_cts.add(ct)

    # Evaluate strict Full-ES Containment across all G-vectors via fast inverted feature index
    prot_to_gidxs = defaultdict(set)
    for idx_g, g in enumerate(g_data):
        for p in g['prots']:
            prot_to_gidxs[p].add(idx_g)

    for ct in candidate_cts:
        cd = dict(ct)
        ordered_prots = sorted(cd.keys(), key=lambda p: len(prot_to_gidxs[p]))
        if not ordered_prots or not prot_to_gidxs[ordered_prots[0]]:
            continue
        cand_gidxs = set(prot_to_gidxs[ordered_prots[0]])
        for p in ordered_prots[1:]:
            cand_gidxs &= prot_to_gidxs[p]
            if not cand_gidxs:
                break
        for idx_g in cand_gidxs:
            g = g_data[idx_g]
            orient, _, _ = match_es_g(cd, g['signs'], g['prots'])
            if orient is not None:
                seen_combos[ct].append(g.get('g_idx', idx_g))

    mode_desc = f"Scalable Sign-Consistent Intersection Mining ({len(candidate_cts):,} candidate cores evaluated)"
    return seen_combos, mode_desc


def generate_es_bar_chart_svg(df_es, lang='en'):
    """
    Generates a clean, responsive SVG Bar + Cumulative Line chart for Optimal_ES_SetCover.
    """
    if df_es is None or df_es.empty:
        return ""

    rows = df_es.to_dict('records')
    n = len(rows)
    chart_w = max(680, min(1150, 120 + n * 44))
    chart_h = 340
    pad_l, pad_r, pad_t, pad_b = 58, 58, 42, 76
    plot_w = chart_w - pad_l - pad_r
    plot_h = chart_h - pad_t - pad_b

    max_g = max((int(r['New_Gs_Covered']) for r in rows), default=1)
    max_g = max(max_g, 1)

    title = "Selected ES Signatures: G-Vectors Covered, Length & Cumulative Coverage (%)" if lang == 'en' else "חתימות ה-ES שנבחרו: וקטורי G שכוסו, אורך החתימה וכיסוי מצטבר (%)"
    leg_dir = "Direct Match (+)" if lang == 'en' else "התאמה ישרה (+)"
    leg_inv = "Inverse Match (-)" if lang == 'en' else "התאמה הפוכה (-)"
    leg_cum = "Cumulative Coverage (%)" if lang == 'en' else "כיסוי מצטבר (%)"
    leg_len = "L = Signature Length" if lang == 'en' else "L = אורך החתימה"

    svg = [
        f'<div style="overflow-x:auto; background:#FFFFFF; border:1px solid #CBD5E1; border-radius:8px; padding:12px; margin:10px 0;">',
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {chart_w} {chart_h}" width="100%" style="max-height:360px; font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;">',
        f'<text x="{chart_w/2}" y="22" text-anchor="middle" font-size="13.5" font-weight="bold" fill="#0F172A">{html.escape(title)}</text>'
    ]

    # Grid lines
    for i in range(5):
        frac = i / 4.0
        y = pad_t + plot_h - frac * plot_h
        g_val = int(round(frac * max_g))
        pct_val = int(round(frac * 100))
        svg.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{pad_l + plot_w}" y2="{y:.1f}" stroke="#E2E8F0" stroke-dasharray="3,3" stroke-width="1"/>')
        svg.append(f'<text x="{pad_l - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="10" fill="#334155">{g_val}</text>')
        svg.append(f'<text x="{pad_l + plot_w + 8}" y="{y + 4:.1f}" text-anchor="start" font-size="10" fill="#0284C7">{pct_val}%</text>')

    # Axes labels
    svg.append(f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t + plot_h}" stroke="#475569" stroke-width="1.5"/>')
    svg.append(f'<line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{pad_l + plot_w}" y2="{pad_t + plot_h}" stroke="#475569" stroke-width="1.5"/>')
    svg.append(f'<line x1="{pad_l + plot_w}" y1="{pad_t}" x2="{pad_l + plot_w}" y2="{pad_t + plot_h}" stroke="#0284C7" stroke-width="1.5"/>')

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

        h_tot = (tot_cnt / max_g) * plot_h
        h_d = (d_cnt / max_g) * plot_h
        h_i = (i_cnt / max_g) * plot_h

        y_d = pad_t + plot_h - h_d
        y_i = y_d - h_i

        es_lbl = html.escape(str(r['ES_ID']))
        seq_tip = html.escape(str(r['Exact_Sign_Sequence'])[:120])

        # Stacked bars: Direct (+) in deep blue, Inverse (-) in coral red
        if d_cnt > 0:
            svg.append(f'<rect x="{cx - bar_w/2:.1f}" y="{y_d:.1f}" width="{bar_w:.1f}" height="{max(1.0, h_d):.1f}" fill="#2563EB" rx="2"><title>{es_lbl}: {d_cnt} Direct (+) | L={seq_len} | {seq_tip}</title></rect>')
        if i_cnt > 0:
            svg.append(f'<rect x="{cx - bar_w/2:.1f}" y="{y_i:.1f}" width="{bar_w:.1f}" height="{max(1.0, h_i):.1f}" fill="#DC2626" rx="2"><title>{es_lbl}: {i_cnt} Inverse (-) | L={seq_len} | {seq_tip}</title></rect>')

        # Top value label & length badge
        top_y = pad_t + plot_h - h_tot - 5
        svg.append(f'<text x="{cx:.1f}" y="{max(pad_t + 8, top_y):.1f}" text-anchor="middle" font-size="9.5" font-weight="bold" fill="#0F172A">{tot_cnt}</text>')

        # X-axis ES_ID and Length badge
        svg.append(f'<text x="{cx:.1f}" y="{pad_t + plot_h + 15}" text-anchor="middle" font-size="9.5" font-weight="bold" fill="#0F172A">{es_lbl}</text>')
        svg.append(f'<text x="{cx:.1f}" y="{pad_t + plot_h + 28}" text-anchor="middle" font-size="8.5" fill="#475569">L={seq_len}</text>')

        # Cumulative coverage point
        cy_pct = pad_t + plot_h - (cov_pct / 100.0) * plot_h
        pts.append((cx, cy_pct, cov_pct, es_lbl))

    # Draw cumulative coverage polyline
    if len(pts) > 1:
        poly_str = " ".join(f"{x:.1f},{y:.1f}" for x, y, _, _ in pts)
        svg.append(f'<polyline fill="none" stroke="#0284C7" stroke-width="2.2" points="{poly_str}"/>')
    for x, y, pct, lbl in pts:
        svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="#FFFFFF" stroke="#0284C7" stroke-width="2"><title>{lbl}: {pct:.1f}% Cumulative Coverage</title></circle>')

    # Legend at bottom
    leg_y = chart_h - 14
    svg.append(f'<rect x="{pad_l}" y="{leg_y - 9}" width="11" height="11" fill="#2563EB" rx="2"/>')
    svg.append(f'<text x="{pad_l + 15}" y="{leg_y}" font-size="10" fill="#0F172A">{html.escape(leg_dir)}</text>')

    svg.append(f'<rect x="{pad_l + 145}" y="{leg_y - 9}" width="11" height="11" fill="#DC2626" rx="2"/>')
    svg.append(f'<text x="{pad_l + 160}" y="{leg_y}" font-size="10" fill="#0F172A">{html.escape(leg_inv)}</text>')

    svg.append(f'<circle cx="{pad_l + 300}" cy="{leg_y - 4}" r="4" fill="#FFFFFF" stroke="#0284C7" stroke-width="2"/>')
    svg.append(f'<text x="{pad_l + 310}" y="{leg_y}" font-size="10" fill="#0284C7" font-weight="bold">{html.escape(leg_cum)}</text>')

    svg.append(f'<text x="{pad_l + 495}" y="{leg_y}" font-size="10" fill="#475569">{html.escape(leg_len)}</text>')

    svg.append('</svg></div>')
    return "\n".join(svg)


def generate_conflict_free_heatmap_html(df_mat, df_es, lang='en'):
    """
    Generates an interactive HTML Heatmap for ES_Conflict_Free_Matrix.
    Color-codes Direct (+) matches in Blue, Inverse (-) matches in Red/Coral, and empty cells in light gray.
    """
    if df_mat is None or df_mat.empty:
        return ""

    es_seq_map = {}
    if df_es is not None and not df_es.empty:
        for _, r in df_es.iterrows():
            es_seq_map[str(r['ES_ID'])] = f"L={r['Length']} | {r['Exact_Sign_Sequence']}"

    es_cols = [c for c in df_mat.columns if c.startswith('ES_')]
    title = "ES_Conflict_Free_Matrix Heatmap (Datasets × Selected ES Signatures)" if lang == 'en' else "מפת חום (Heatmap) – מטריצת הקצאה נקייה מסתירות (דאטה-סטים × חתימות ES)"
    sub = "Blue = Direct Match (+)  |  Red = Inverse Match (-)  |  Hover over any cell to inspect the assigned G-vector & ES signature" if lang == 'en' else "כחול = התאמה ישרה (+)  |  אדום = התאמה הפוכה (-)  |  עבור עם העכבר על כל תא לצפייה בווקטור ה-G ובחתימת ה-ES"

    html_parts = [
        '<div style="background:#FFFFFF; border:1px solid #CBD5E1; border-radius:8px; padding:12px; margin:10px 0;">',
        f'<div style="font-weight:bold; font-size:0.98rem; color:#0F172A; margin-bottom:4px;">{html.escape(title)}</div>',
        f'<div style="font-size:0.82rem; color:#475569; margin-bottom:10px;">{html.escape(sub)}</div>',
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
                bg = '#DBEAFE'
                fg = '#1E40AF'
                fw = 'bold'
                tip = html.escape(f"Dataset: {ds_name} | {col} -> {val} [Direct +] | {seq_info}")
            elif '(-)' in val:
                bg = '#FEE2E2'
                fg = '#991B1B'
                fw = 'bold'
                tip = html.escape(f"Dataset: {ds_name} | {col} -> {val} [Inverse -] | {seq_info}")
            else:
                bg = '#FFFFFF'
                fg = '#CBD5E1'
                fw = 'normal'
                val = '·'
                tip = html.escape(f"Dataset: {ds_name} | {col}: Unassigned")
            html_parts.append(
                f'<td title="{tip}" style="padding:4px 5px; border:1px solid #E2E8F0; background:{bg}; color:{fg}; font-weight:{fw}; white-space:nowrap;">{html.escape(val)}</td>'
            )
        html_parts.append('</tr>')

    html_parts.append('</tbody></table></div></div>')
    return "\n".join(html_parts)


def generate_html_summary_report(output_path, summary, params, df_es, df_mat, df_dataset, df_anc):
    """
    Generates a standalone, comprehensive HTML report summarizing the run,
    execution parameters, metrics, visual charts, heatmap, and core tables.
    """
    bar_svg = generate_es_bar_chart_svg(df_es, lang='en')
    heatmap_html = generate_conflict_free_heatmap_html(df_mat, df_es, lang='en')

    def df_to_styled_html(df, max_rows=200):
        if df is None or df.empty:
            return "<p>No data available.</p>"
        sub_df = df.head(max_rows)
        return sub_df.to_html(index=False, border=0, classes="report-table")

    def _fmt_r2(val):
        return f"{val:.4f}" if val is not None else "N/A"

    def _fmt_pct(val):
        return f"{val}%" if val is not None else "N/A"

    min_tp = params.get('min_tail_pct', 0.5)
    max_tp = params.get('max_tail_pct', 20.0)
    param_mode = params.get('param_mode', 'Auto')
    alpha_val = params.get('alpha', 0.05)
    max_p_ds_val = summary.get('max_p_ds')
    bonf_val = summary.get('bonferroni_threshold')
    stat_note = summary.get('stat_note', '')
    p_ds_str = f"{max_p_ds_val:.5f}" if max_p_ds_val is not None else "N/A"
    bonf_str = f"{bonf_val:.2e}" if bonf_val is not None else "N/A"
    mode_label = f"Auto (Statistical, &alpha;={alpha_val})" if param_mode == "Auto" else "Manual (Custom Range)"
    stat_note_html = f'<div style="background:#FEF3C7; border:1px solid #F59E0B; color:#92400E; padding:10px 14px; border-radius:6px; margin-bottom:16px; font-size:0.88rem;"><strong>Statistical Notice:</strong> {stat_note}</div>' if stat_note else ""
    ds_cov = summary.get('datasets_covered', 0)
    ds_tot = summary['total_samples']
    ds_cov_pct = summary.get('datasets_covered_pct', 0.0)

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
    Min Dataset Recurrence &ge; <code>{params['min_g_recurrence']}</code> &bull;
    max P<sub>ds</sub>(L<sub>min</sub>) = <code>{p_ds_str}</code> &bull;
    Bonferroni &alpha;/M = <code>{bonf_str}</code> &bull;
    Tail Detection = <code>Geometric Elbow ({min_tp}%&ndash;{max_tp}%)</code> &bull;
    Representative Rule = <code>Best-Fit to ES (1:1 per Dataset)</code> &bull;
    Mining Mode = <code>{summary.get('mining_mode', 'Standard')}</code> &bull;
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

  <h2>2. Visual Overview: Selected ES Signatures & Cumulative Coverage</h2>
  {bar_svg}

  <h2>3. Conflict-Free Allocation Heatmap (Datasets &times; ES Signatures)</h2>
  {heatmap_html}

  <h2>4. Optimal ES Set Cover Table (Optimal_ES_SetCover)</h2>
  <div class="table-wrap">{df_to_styled_html(df_es)}</div>

  <h2>5. Unified Per-Dataset Coverage &amp; R² Fidelity (Per_Dataset_Coverage_and_R2)</h2>
  <div class="table-wrap">{df_to_styled_html(df_dataset)}</div>

  <h2>6. Anchor Strategies Benchmark Overview</h2>
  <div class="table-wrap">{df_to_styled_html(df_anc)}</div>
</div>
</body>
</html>"""

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_doc)
    return output_path


def run_user_pipeline(
    file_paths=None,
    folder_path=None,
    min_es_length=3,
    max_es_length=8,
    min_g_recurrence=2,
    mining_mode='Auto',
    min_tail_pct=0.5,
    max_tail_pct=20.0,
    param_mode='Auto',
    alpha=0.05,
    length_mode=None,
    recurrence_mode=None,
    alpha_length=None,
    alpha_recurrence=None,
    use_bonferroni=True,
    exact_subset_limit=3500000,
    run_all_strategies=False,
    output_dir='output',
    progress_callback=None
):
    """
    Executes the complete pipeline on user-supplied SA datasets and produces the streamlined deliverables:
    1. Optimal_ES_Result.xlsx (5 focused sheets: Summary, Optimal_ES_SetCover, ES_Conflict_Free_Matrix, Per_Dataset_Coverage_and_R2, Per_G_Coverage_Detail)
    2. Analysis_Summary_Report.html (Visual HTML summary report)
    3. Anchor_Strategies_Comparison.xlsx (Overview benchmark sheet)
    4. ES_Combinations.csv (Recurring candidate signatures in >= eff_min_recurrence distinct datasets)
    Plus Deliverables_Bundle.zip.

    Full Granular Parameter Control:
    - length_mode ('Auto' | 'Manual', defaults to param_mode): Auto derives L_min at alpha_length and L_max = max_tail.
    - recurrence_mode ('Auto' | 'Manual', defaults to param_mode): Auto derives r_min at alpha_recurrence with optional Bonferroni (use_bonferroni).
    - exact_subset_limit: Combinatorial subset ceiling for Auto mining mode (default 3,500,000).
    """
    def log(msg, pct=None):
        if progress_callback:
            progress_callback(pct, msg)
        print(f"[{time.strftime('%H:%M:%S')}] {msg}")

    t0 = time.time()
    os.makedirs(output_dir, exist_ok=True)
    base_mode = 'Manual' if str(param_mode).strip().lower() == 'manual' else 'Auto'
    eff_length_mode = base_mode if length_mode is None else ('Manual' if str(length_mode).strip().lower() == 'manual' else 'Auto')
    eff_rec_mode = base_mode if recurrence_mode is None else ('Manual' if str(recurrence_mode).strip().lower() == 'manual' else 'Auto')
    eff_param_mode = 'Auto' if (eff_length_mode == 'Auto' and eff_rec_mode == 'Auto') else ('Manual' if (eff_length_mode == 'Manual' and eff_rec_mode == 'Manual') else 'Hybrid')

    alpha_len = max(1e-6, min(0.5, float(alpha if alpha_length is None else alpha_length)))
    alpha_rec = max(1e-6, min(0.5, float(alpha if alpha_recurrence is None else alpha_recurrence)))
    use_bonferroni = bool(use_bonferroni)
    exact_subset_limit = max(1000, int(exact_subset_limit))

    min_es_length = max(2, int(min_es_length))
    max_es_length = max(min_es_length, int(max_es_length))
    min_g_recurrence = max(1, int(min_g_recurrence))
    min_tail_pct = max(0.1, float(min_tail_pct))
    max_tail_pct = max(min_tail_pct, min(50.0, float(max_tail_pct)))

    log(f"Ingesting Surprisal Analysis datasets (Geometric Elbow tails: {min_tail_pct}%–{max_tail_pct}%)...", 0.05)

    roi_info, g_data = ingest_user_data(
        file_paths=file_paths,
        folder_path=folder_path,
        min_tail_pct=min_tail_pct,
        max_tail_pct=max_tail_pct
    )

    total_g = len(g_data)
    total_rois = len(roi_info)
    total_available_var = sum(g['weight'] for g in g_data)

    # Compute feature sharing statistics & per-dataset panel sizes N_ds (supports heterogeneous panels!)
    ds_sets_map = {
        r_id: (set(info.get('proteins', [])) or set().union(*(g['prots'] for g in g_data if g['roi'] == r_id)))
        for r_id, info in roi_info.items()
    }
    ds_sets = list(ds_sets_map.values())
    all_features = set().union(*ds_sets) if ds_sets else set()
    shared_all_features = set.intersection(*ds_sets) if ds_sets else set()
    n_proteins = len(all_features)
    n_proteins_per_ds = {r_id: len(pset) for r_id, pset in ds_sets_map.items()}

    # Build tail sizes per dataset (G0 already excluded during ingestion)
    tail_sizes_per_ds = defaultdict(list)
    for g in g_data:
        tail_sizes_per_ds[g['roi']].append(g['count'])
    max_tail_len = max((g['count'] for g in g_data), default=2)

    stat_note = ""
    if eff_length_mode == 'Auto':
        stat_l_min, stat_p_ds = compute_min_es_length(tail_sizes_per_ds, n_proteins=n_proteins_per_ds, alpha=alpha_len)
        max_es_length = max(2, int(max_tail_len))
        if stat_l_min is not None:
            min_es_length = int(stat_l_min)
        else:
            min_es_length = max(2, min(3, max_es_length))
            stat_p_ds = compute_p_ds_for_length(tail_sizes_per_ds, n_proteins=n_proteins_per_ds, L=min_es_length)
            stat_note = (
                f"No ES length achieved max P_ds <= {alpha_len} (panel N={n_proteins}, max tail={max_tail_len}); "
                f"evaluated from L={min_es_length}..{max_es_length}."
            )
        max_p_ds_val = round(max(stat_p_ds.values()), 6) if stat_p_ds else None
        log(
            f"Loaded {total_g:,} G-vectors across {total_rois} dataset(s) (N={n_proteins:,}). "
            f"Auto Length L_min={min_es_length}, L_max={max_es_length} (max P_ds={max_p_ds_val}, alpha_L={alpha_len}).",
            0.15
        )
    else:
        stat_p_ds = compute_p_ds_for_length(tail_sizes_per_ds, n_proteins=n_proteins_per_ds, L=min_es_length)
        max_p_ds_val = round(max(stat_p_ds.values()), 6) if stat_p_ds else None
        log(
            f"Loaded {total_g:,} G-vectors across {total_rois} dataset(s) (N={n_proteins:,}). "
            f"Manual Length: L={min_es_length}..{max_es_length} (max P_ds={max_p_ds_val}).",
            0.15
        )

    # Scalable Candidate ES Mining with User Control
    log(f"Mining canonical Exact Sign Signatures (lengths {min_es_length} to {max_es_length}, mode={mining_mode})...", 0.25)
    seen_combos, resolved_mining_mode = mine_candidate_signatures(
        g_data=g_data,
        min_es_length=min_es_length,
        max_es_length=max_es_length,
        mining_mode=mining_mode,
        exact_subset_limit=exact_subset_limit
    )

    total_mined = len(seen_combos)
    bonferroni_threshold = (alpha_rec / max(1, total_mined)) if use_bonferroni else alpha_rec
    candidate_lengths = sorted({len(ct) for ct in seen_combos.keys()}) or list(range(min_es_length, max_es_length + 1))

    if eff_rec_mode == 'Auto':
        raw_r_by_len, p_val_by_len = compute_min_recurrence_per_length(
            tail_sizes_per_ds,
            n_proteins=n_proteins_per_ds,
            lengths=candidate_lengths,
            n_candidates=max(1, total_mined),
            alpha=alpha_rec,
            use_bonferroni=use_bonferroni,
            conditional=True
        )
        r_min_by_len = {}
        for L, r_l in raw_r_by_len.items():
            if total_rois == 1:
                r_min_by_len[L] = 1
            elif r_l is not None:
                r_min_by_len[L] = max(2, int(r_l))
            else:
                r_min_by_len[L] = total_rois + 1

        achievable_rs = [r for r in r_min_by_len.values() if r <= total_rois]
        eff_min_recurrence = r_min_by_len.get(min_es_length, min(achievable_rs) if achievable_rs else total_rois + 1)
        p_val_at_r_min = p_val_by_len.get(min_es_length)
        r_min_summary = format_r_min_by_len(r_min_by_len, total_rois)

        if not achievable_rs and total_rois > 1:
            corr_lbl = "Bonferroni (alpha/M)" if use_bonferroni else "unadjusted alpha"
            p_disp = f"{p_val_at_r_min:.2e}" if p_val_at_r_min is not None else "N/A"
            extra_msg = (
                f"Even recurrence across all {total_rois} dataset(s) did not pass {corr_lbl} significance "
                f"(P(X>={total_rois})={p_disp} > {bonferroni_threshold:.2e}). "
                f"Switch Recurrence to Manual, disable Bonferroni, or raise alpha_r to inspect exploratory patterns."
            )
            stat_note = (stat_note + " " + extra_msg).strip()
        log(
            f"Mined {total_mined:,} candidate signatures via {resolved_mining_mode}. "
            f"Auto Per-Length Recurrence: {r_min_summary} "
            f"(Bonferroni={'ON' if use_bonferroni else 'OFF'}, threshold={bonferroni_threshold:.2e}).",
            0.40
        )
    else:
        eff_min_recurrence = 1 if total_rois == 1 else min_g_recurrence
        r_min_by_len = {L: eff_min_recurrence for L in candidate_lengths}
        _, stat_p_tail = compute_min_recurrence(
            stat_p_ds, n_candidates=max(1, total_mined), alpha=alpha_rec, use_bonferroni=use_bonferroni
        )
        p_val_at_r_min = stat_p_tail.get(eff_min_recurrence)
        r_min_summary = f">={eff_min_recurrence} (Manual)"
        log(f"Mined {total_mined:,} candidate signatures via {resolved_mining_mode} (Manual r_min={eff_min_recurrence}).", 0.40)

    # Single-pass O(1)-pruned module construction & ES_Combinations.csv export:
    # Discards >95% of non-recurring candidates before allocating any dict or set!
    log("Filtering recurring Full-ES Containment modules with Best-Fit 1-to-1 per-dataset grouping...", 0.45)
    g_rois = [g['roi'] for g in g_data]
    g_keys = [g['gkey'] for g in g_data]
    gkey_to_idx = {g['gkey']: g['g_idx'] for g in g_data}
    combo_records = []
    eligible_modules = []

    for ct, glist in seen_combos.items():
        req_r = r_min_by_len.get(len(ct), eff_min_recurrence)
        if len(glist) < req_r:
            continue
        # Handle integer g_idx (fast path) or legacy string gkey transparently
        if isinstance(glist[0], int):
            gidxs = set(glist)
        else:
            gidxs = {gkey_to_idx[gk] for gk in glist if gk in gkey_to_idx}
        if len(gidxs) < req_r:
            continue
        distinct_rois = {g_rois[gi] for gi in gidxs}
        if len(distinct_rois) < req_r:
            continue

        mod_dict = dict(ct)
        hits = {}
        fit_scores = {}
        hits_by_roi = defaultdict(list)
        for gi in gidxs:
            g = g_data[gi]
            orient, n_common, matched = match_es_g(mod_dict, g['signs'], g['prots'])
            if orient is not None:
                hits[gi] = (orient, n_common, matched)
                fit_scores[gi] = compute_es_g_fit(mod_dict, g)
                hits_by_roi[g_rois[gi]].append(gi)

        if len(hits_by_roi) < req_r:
            continue

        unique_gkeys = sorted(g_keys[gi] for gi in hits.keys())
        combo_records.append({
            'Length': len(mod_dict),
            'Distinct_Datasets_Count': len(hits_by_roi),
            'Frequency_Count': len(unique_gkeys),
            'Exact_Sign_Sequence': tuple_to_str(mod_dict),
            'Covered_G_Vectors': "; ".join(unique_gkeys)
        })

        # Pre-sort candidate Gs inside each dataset strictly by Best-Fit to the ES:
        # (1) highest overlap_ratio = |P_e| / |P_g| (exact Jaccard since P_e <= P_g)
        # (2) highest tail energy alignment = sum_{p in P_e} |G_p|^2 / sum_{p in P_g} |G_p|^2
        # (3) highest mean |G_p| loading strength on the ES markers
        # (4) deterministic tie-breakers: higher variance weight, then lower G_Num
        roi_groups = []
        tot_var = 0.0
        for r_id, gi_list in hits_by_roi.items():
            gi_list.sort(key=lambda gi: (
                -round(fit_scores[gi][0], 6),
                -round(fit_scores[gi][1], 6),
                -round(fit_scores[gi][2], 6),
                -g_data[gi]['weight'],
                g_data[gi]['g_num']
            ))
            roi_groups.append((r_id, gi_list))
            tot_var += g_data[gi_list[0]]['weight']

        eligible_modules.append({
            'ct': ct,
            'mod': mod_dict,
            'len': len(mod_dict),
            'req_r': req_r,
            'hits': hits,
            'fit_scores': fit_scores,
            'roi_groups': roi_groups,
            'initial_count': len(roi_groups),
            'initial_var': tot_var
        })

    # 1. Export ES_Combinations.csv (Strictly filtered to recurring combinations in >= r_min(L) distinct datasets)
    df_combos = pd.DataFrame(combo_records, columns=[
        'Length', 'Distinct_Datasets_Count', 'Frequency_Count', 'Exact_Sign_Sequence', 'Covered_G_Vectors'
    ])
    if not df_combos.empty:
        df_combos.sort_values(by=['Distinct_Datasets_Count', 'Length', 'Frequency_Count'], ascending=[False, False, False], inplace=True)
    es_combinations_csv_path = os.path.join(output_dir, "ES_Combinations.csv")
    df_combos.to_csv(es_combinations_csv_path, index=False)
    log("Generated deliverable: ES_Combinations.csv (filtered full-containment recurring signatures)", 0.50)

    # 2. Evaluate Anchor Strategies (Strict Full-ES Containment + 1-to-1 Orthogonal Matching + Best-Fit Representative Selection)
    log(f"Evaluating Greedy Set Cover across {len(eligible_modules):,} exact recurring modules ({r_min_summary})...", 0.55)
    def evaluate_strategy(name, seed_filter, scoring_func):
        t_strat = time.time()
        covered = set()
        selected = []
        g_assignment = {}
        used_mids = set()

        def pick_one_per_roi(m, current_covered):
            """
            Strict 1-to-1 per-dataset rule with Best-Fit Representative Selection:
            - Same ES claims AT MOST ONE uncovered G-vector per dataset (orthogonal G-vectors cannot share one ES).
            - Each G-vector can be claimed by AT MOST ONE ES globally (via `current_covered`).
            - Representative is chosen DURING the algorithm as the highest Best-Fit uncovered G in that dataset.
            """
            picked = []
            for _, gi_list in m['roi_groups']:
                for gi in gi_list:
                    if gi not in current_covered:
                        picked.append(gi)
                        break
            return picked

        n_mods = len(eligible_modules)

        # Optional seed iteration (e.g., Dominant Co-expression Seed)
        if seed_filter and n_mods > 0:
            best_seed_mid = None
            best_seed_new = []
            best_seed_rank = (-1e18, -1.0, -1)
            for mid, m in enumerate(eligible_modules):
                if not seed_filter(m):
                    continue
                ng = pick_one_per_roi(m, covered)
                if len(ng) < m['req_r']:
                    continue
                sc = scoring_func(m, ng)
                mean_fit = sum(m['fit_scores'][gi][0] for gi in ng) / len(ng)
                rk = (round(sc, 9), round(mean_fit, 6), m['len'])
                if rk > best_seed_rank:
                    best_seed_rank = rk
                    best_seed_mid = mid
                    best_seed_new = ng
            if best_seed_mid is not None:
                best_seed = eligible_modules[best_seed_mid]
                best_new_set = set(best_seed_new)
                covered.update(best_new_set)
                used_mids.add(best_seed_mid)
                lbl = f"ES_{len(selected)+1}"
                for gi in best_new_set:
                    g_assignment[gi] = (lbl, best_seed['hits'][gi])
                selected.append({
                    'lbl': lbl,
                    'mod': best_seed['mod'],
                    'new_g': best_new_set,
                    'len': best_seed['len'],
                    'var_gain': sum(g_data[gi]['weight'] for gi in best_new_set),
                    'mean_fit_pct': round(sum(best_seed['fit_scores'][gi][0] for gi in best_new_set) / len(best_new_set) * 100.0, 1)
                })

        # Exact Incremental Dirty-Set Max-Heap:
        # Mathematically identical to full O(K*M) greedy scan (even under non-monotonic Best-Fit weights),
        # because a module's picked set changes ONLY when one of its currently-picked G-vectors is covered.
        heap = []
        version = [0] * n_mods
        cur_ng = [None] * n_mods
        g_watchers = defaultdict(list)

        for mid, m in enumerate(eligible_modules):
            if mid in used_mids:
                continue
            ng = pick_one_per_roi(m, covered)
            if len(ng) < m['req_r']:
                continue
            cur_ng[mid] = ng
            sc = scoring_func(m, ng)
            mean_fit = sum(m['fit_scores'][gi][0] for gi in ng) / len(ng)
            heap.append((-round(sc, 9), -round(mean_fit, 6), -m['len'], mid, 0))
            for gi in ng:
                g_watchers[gi].append(mid)

        heapq.heapify(heap)

        # Stop immediately when no remaining ES recurs in >= req_r distinct datasets (no forced 100% fill)
        while heap and len(covered) < total_g:
            neg_sc, neg_fit, neg_len, mid, ver = heapq.heappop(heap)
            if ver != version[mid] or mid in used_mids:
                continue
            best_new = cur_ng[mid]
            best_mod = eligible_modules[mid]
            if not best_new or len(best_new) < best_mod['req_r']:
                continue

            best_new_set = set(best_new)
            covered.update(best_new_set)
            used_mids.add(mid)
            lbl = f"ES_{len(selected)+1}"
            for gi in best_new_set:
                g_assignment[gi] = (lbl, best_mod['hits'][gi])
            selected.append({
                'lbl': lbl,
                'mod': best_mod['mod'],
                'new_g': best_new_set,
                'len': best_mod['len'],
                'var_gain': sum(g_data[gi]['weight'] for gi in best_new_set),
                'mean_fit_pct': round(sum(best_mod['fit_scores'][gi][0] for gi in best_new_set) / len(best_new_set) * 100.0, 1)
            })

            # Recompute ONLY modules whose currently-picked representative G-vector was just covered
            dirty = set()
            for gi in best_new_set:
                watchers = g_watchers.pop(gi, None)
                if watchers:
                    dirty.update(watchers)

            for d_mid in dirty:
                if d_mid in used_mids:
                    continue
                old_ng = cur_ng[d_mid]
                version[d_mid] += 1
                dm = eligible_modules[d_mid]
                ng = pick_one_per_roi(dm, covered)
                if len(ng) < dm['req_r']:
                    cur_ng[d_mid] = None
                    continue
                cur_ng[d_mid] = ng
                sc = scoring_func(dm, ng)
                mean_fit = sum(dm['fit_scores'][gi][0] for gi in ng) / len(ng)
                heapq.heappush(heap, (-round(sc, 9), -round(mean_fit, 6), -dm['len'], d_mid, version[d_mid]))
                old_set = set(old_ng) if old_ng else set()
                for gi in ng:
                    if gi not in old_set:
                        g_watchers[gi].append(d_mid)

        # Compute Coverage, Variance, and R² STRICTLY on the identified representative G-vectors
        roi_g_assigned = defaultdict(set)
        for gi in covered:
            g = g_data[gi]
            roi_g_assigned[g['roi']].add(g['g_num'])

        r2_diffs, r2_opts, r2_fulls = [], [], []
        r2_per_sample = {}
        for r_id, rdata in roi_info.items():
            sel_nums = sorted(roi_g_assigned.get(r_id, set()))
            if rdata['G_all'] is not None and rdata['L_all'] is not None and rdata['X_log'] is not None:
                X_log = rdata['X_log']
                G_all = rdata['G_all']
                L_all = rdata['L_all']
                r2_f = rdata['r2_full']
                sel_cols = [0] + sel_nums
                r2_o = compute_r2_vectorized(X_log, G_all[:, sel_cols], L_all[:, sel_cols])
                delta = r2_f - r2_o
                r2_fulls.append(r2_f)
                r2_opts.append(r2_o)
                r2_diffs.append(delta)
                r2_per_sample[r_id] = (r2_f, r2_o, delta, sel_nums)
            else:
                r2_per_sample[r_id] = (None, None, None, sel_nums)

        tot_var = sum(g_data[gi]['weight'] for gi in covered)
        ds_covered = sum(1 for r_id in roi_info if roi_g_assigned.get(r_id))
        has_r2 = len(r2_diffs) > 0

        return {
            'Anchor_Strategy': name,
            'ES_Count': len(selected),
            'Covered_Gs': len(covered),
            'Datasets_Covered': ds_covered,
            'Datasets_Covered_%': round(ds_covered / total_rois * 100, 2) if total_rois > 0 else 0.0,
            'Coverage_%': round(len(covered) / total_g * 100, 2) if total_g > 0 else 0.0,
            'Variance_%': round(tot_var / total_available_var * 100, 2) if total_available_var > 0 else 0.0,
            'Mean_R2_full': round(float(np.mean(r2_fulls)), 4) if has_r2 else None,
            'Mean_R2_opt': round(float(np.mean(r2_opts)), 4) if has_r2 else None,
            'Mean_Delta_R2': round(float(np.mean(r2_diffs)), 4) if has_r2 else None,
            'Excellent_%': round(float(np.mean(np.array(r2_diffs) < 0.05) * 100), 1) if has_r2 else None,
            'Acceptable_%': round(float(np.mean((np.array(r2_diffs) >= 0.05) & (np.array(r2_diffs) <= 0.15)) * 100), 1) if has_r2 else None,
            'Alert_%': round(float(np.mean(np.array(r2_diffs) > 0.15) * 100), 1) if has_r2 else None,
            'Exec_Time_s': round(time.time() - t_strat, 2),
            'selected': selected,
            'g_assignment': g_assignment,
            'r2_per_sample': r2_per_sample
        }

    strategies_eval = []
    if run_all_strategies:
        # 1. SVD Variance Driver
        strategies_eval.append(evaluate_strategy(
            "1. SVD Variance Driver", None,
            lambda m, new_g: sum(g_data[gi]['weight'] for gi in new_g)
        ))
        # 2. Max Frequency / Universality
        strategies_eval.append(evaluate_strategy(
            "2. Max Frequency / Universality", None,
            lambda m, new_g: float(len(new_g))
        ))
        # 3. Deep Specificity
        mid_len = max(5, (min_es_length + max_es_length) // 2)
        strategies_eval.append(evaluate_strategy(
            "3. Deep Specificity", None,
            lambda m, new_g: sum(g_data[gi]['weight'] for gi in new_g) * (1.5 if m['len'] >= mid_len else 1.0)
        ))
        # 4. Dominant Co-expression Seed (rank by loading magnitudes, not alphabetical slice)
        pair_counts = defaultdict(int)
        for g in g_data:
            mags = g.get('magnitudes', {})
            prots_sample = sorted(g['prots'], key=lambda p: (-mags.get(p, 1.0), p))[:40]
            for p1, p2 in combinations(sorted(prots_sample), 2):
                if g['signs'][p1] == g['signs'][p2]:
                    pair_counts[(p1, p2)] += 1
        top_pair = max(pair_counts.items(), key=lambda x: x[1])[0] if pair_counts else None
        seed_func = (lambda m: top_pair[0] in m['mod'] and top_pair[1] in m['mod']) if top_pair else None
        strategies_eval.append(evaluate_strategy(
            f"4. Dominant Seed ({top_pair[0]} & {top_pair[1]})" if top_pair else "4. Dominant Co-expression Seed",
            seed_func,
            lambda m, new_g: sum(g_data[gi]['weight'] for gi in new_g) * np.sqrt(len(new_g))
        ))
    # Winning / Default Strategy: Hybrid Multi-Objective (Variance x Count)
    hybrid_res = evaluate_strategy(
        "5. Hybrid Multi-Objective (Variance x Count)", None,
        lambda m, new_g: sum(g_data[gi]['weight'] for gi in new_g) * np.sqrt(len(new_g))
    )
    strategies_eval.append(hybrid_res)

    target_strat = hybrid_res

    def _na(val, suffix=""):
        if val is None:
            return "N/A"
        return f"{val}{suffix}" if suffix else val

    # Export streamlined Anchor_Strategies_Comparison.xlsx (Only Overview sheet, no duplicate Strat_5)
    anchor_xlsx_path = os.path.join(output_dir, "Anchor_Strategies_Comparison.xlsx")
    wb_anc = openpyxl.Workbook()
    ws_ov = wb_anc.active
    ws_ov.title = "Anchor_Strategies_Overview"
    headers_ov = [
        'Anchor_Strategy', 'ES_Count', 'Datasets_Covered', 'Covered_Gs', 'Coverage_%',
        'Variance_%', 'Mean_R2_full', 'Mean_R2_opt', 'Mean_Delta_R2',
        'Excellent_%', 'Acceptable_%', 'Alert_%', 'Exec_Time_s'
    ]
    ws_ov.append(headers_ov)
    for s in strategies_eval:
        ws_ov.append([
            s['Anchor_Strategy'], s['ES_Count'], s['Datasets_Covered'], s['Covered_Gs'], s['Coverage_%'],
            s['Variance_%'], _na(s['Mean_R2_full']), _na(s['Mean_R2_opt']), _na(s['Mean_Delta_R2']),
            _na(s['Excellent_%']), _na(s['Acceptable_%']), _na(s['Alert_%']), s['Exec_Time_s']
        ])
    wb_anc.save(anchor_xlsx_path)
    log("Generated deliverable: Anchor_Strategies_Comparison.xlsx", 0.70)

    # Attach statistically significant longer extensions (L > L_core) for each selected ES
    # without altering the minimal 1-to-1 Greedy Set Cover assignments.
    longer_cands = [
        (m['len'], m['initial_count'], m['mod'], set(m['mod'].keys()))
        for m in eligible_modules
        if m['len'] > min_es_length
    ]
    for es in target_strat['selected']:
        es_mod = es['mod']
        es_len = es['len']
        exts = []
        for m_len, m_cnt, m_mod, m_keys in longer_cands:
            if m_len > es_len and match_es_g(es_mod, m_mod, m_keys)[0] is not None:
                exts.append((m_cnt, m_len, m_mod))
        if exts:
            exts.sort(key=lambda x: (-x[0], -x[1]))
            max_ext_len = max(x[1] for x in exts)
            top_cnt, top_len, top_mod = exts[0]
            es['longer_ext_summary'] = f"{len(exts)} (up to L={max_ext_len})"
            es['top_longer_ext'] = f"L={top_len} ({top_cnt} DS): {tuple_to_str(top_mod, max_items=25)}"
        else:
            es['longer_ext_summary'] = "0"
            es['top_longer_ext'] = "-"

    # 3. Build Streamlined Master Excel Deliverable: Optimal_ES_Result.xlsx (5 Non-Redundant Sheets)
    log("Constructing Streamlined Master Workbook: Optimal_ES_Result.xlsx...", 0.80)
    headers_es = [
        'Rank', 'ES_Label', 'Sequence_Length', 'New_G_Covered',
        'Direct_Matches_(+)', 'Inverse_Matches_(-)', 'Cumulative_G_Covered',
        'Coverage_%', 'New_Variance_Weight', 'Cumulative_Variance_%',
        'Datasets_Covered_Count', 'Mean_Fit_%', 'Exact_Sign_Sequence',
        'Longer_Extensions', 'Top_Longer_Extension'
    ]

    wb = openpyxl.Workbook()
    # Sheet 1: Summary
    ws_sum = wb.active
    ws_sum.title = 'Summary'
    ws_sum.append(['SURPRISAL ANALYSIS (SA) – MINIMAL EXACT SIGN SIGNATURES (ES) REPORT'])
    ws_sum.append(['Automatic Geometric Elbow Tails, Strict 1-to-1 Best-Fit Allocation & Representative-Only Metrics'])
    ws_sum.append([])
    ws_sum.append(['Metric', 'Value'])
    ws_sum.append(['Parameter Selection Mode', f"{eff_param_mode} (Length={eff_length_mode}, alpha_L={alpha_len}; Recurrence={eff_rec_mode}, alpha_r={alpha_rec}, Bonferroni={'ON' if use_bonferroni else 'OFF'})"])
    ws_sum.append(['Optimization Strategy Applied', target_strat['Anchor_Strategy']])
    ws_sum.append(['Mining Mode', resolved_mining_mode])
    ws_sum.append(['Exact Mining Auto Threshold (Subsets)', f"{exact_subset_limit:,}"])
    ws_sum.append(['Tail Detection Algorithm', f"Automatic Geometric Elbow ({min_tail_pct}%–{max_tail_pct}%)"])
    ws_sum.append(['Representative Selection Rule', 'Best-Fit to ES during algorithm (Overlap -> Energy -> Magnitude), 1:1 per dataset'])
    ws_sum.append(['Min / Max Sequence Length (L_min – L_max)', f"{min_es_length} – {max_es_length}"])
    ws_sum.append(['Max Chance Match Per Dataset P_ds(L_min)', f"{max_p_ds_val:.6f}" if max_p_ds_val is not None else 'N/A'])
    ws_sum.append(['Candidate Signatures Tested (M)', total_mined])
    ws_sum.append(['Multiple-Testing Correction', f"Bonferroni (alpha_r / M = {bonferroni_threshold:.3e})" if use_bonferroni else f"Unadjusted (alpha_r = {bonferroni_threshold:.3e})"])
    ws_sum.append(['Min Distinct Dataset Recurrence (r_min)', r_min_summary])
    ws_sum.append(['Chance Recurrence Tail P(X >= r_min)', f"{p_val_at_r_min:.3e}" if p_val_at_r_min is not None else 'N/A'])
    ws_sum.append(['Total Datasets Analyzed', total_rois])
    ws_sum.append(['Datasets Covered (>= 1 ES)', f"{target_strat['Datasets_Covered']} / {total_rois} ({target_strat['Datasets_Covered_%']}%)"])
    ws_sum.append(['Total G-Vectors Across Datasets', total_g])
    ws_sum.append(['Total Unique Genes / Proteins', len(all_features)])
    ws_sum.append(['Genes / Proteins Shared Across All Datasets', len(shared_all_features)])
    ws_sum.append(['Minimal ES Signatures Selected', target_strat['ES_Count']])
    ws_sum.append(['Representative G-Vectors Covered', target_strat['Covered_Gs']])
    ws_sum.append(['Representative G-Vector Coverage %', f"{target_strat['Coverage_%']}%"])
    ws_sum.append(['Representative Variance Explained %', f"{target_strat['Variance_%']}%"])
    ws_sum.append(['Mean R2 Full Reconstruction', _na(target_strat['Mean_R2_full'])])
    ws_sum.append(['Mean R2 Optimal Reconstruction (Representatives Only)', _na(target_strat['Mean_R2_opt'])])
    ws_sum.append(['Mean Delta R2 Compression Loss', _na(target_strat['Mean_Delta_R2'])])
    ws_sum.append(['High Fidelity Datasets (<0.05 Delta R2)', _na(target_strat['Excellent_%'], '%')])

    # Sheet 2: Optimal_ES_SetCover
    ws_opt = wb.create_sheet(title='Optimal_ES_SetCover')
    ws_opt.append(headers_es)
    cum_g_local = 0
    cum_var_local = 0.0
    for rk, es in enumerate(target_strat['selected'], 1):
        cum_g_local += len(es['new_g'])
        cum_var_local += es['var_gain']
        d_cnt = sum(1 for gi in es['new_g'] if target_strat['g_assignment'][gi][1][0] == '+')
        i_cnt = sum(1 for gi in es['new_g'] if target_strat['g_assignment'][gi][1][0] == '-')
        ds_cnt = len(set(g_data[gi]['roi'] for gi in es['new_g']))
        ws_opt.append([
            rk, es['lbl'], es['len'], len(es['new_g']), d_cnt, i_cnt,
            cum_g_local, round(cum_g_local / total_g * 100, 2) if total_g > 0 else 0.0,
            round(es['var_gain'], 4), round(cum_var_local / total_available_var * 100, 2) if total_available_var > 0 else 0.0,
            ds_cnt, es['mean_fit_pct'], tuple_to_str(es['mod']),
            es.get('longer_ext_summary', '0'), es.get('top_longer_ext', '-')
        ])

    # Sheet 3: ES_Conflict_Free_Matrix (Direct reflection of algorithm's 1-to-1 Best-Fit assignments)
    ws_mat = wb.create_sheet(title='ES_Conflict_Free_Matrix')
    mat_cols = ['Dataset', 'Cells_or_Observations', 'Total_G'] + [es['lbl'] for es in target_strat['selected']]
    ws_mat.append(mat_cols)
    for r_id, s in roi_info.items():
        row = [r_id, s['n_cells'], len([g for g in g_data if g['roi'] == r_id])]
        for es in target_strat['selected']:
            cands = [gi for gi in es['new_g'] if g_data[gi]['roi'] == r_id]
            assert len(cands) <= 1, f"Invariant violation: ES {es['lbl']} assigned to >1 G in {r_id}"
            if cands:
                rep_gi = cands[0]
                g_item = g_data[rep_gi]
                orient = target_strat['g_assignment'][rep_gi][1][0]
                row.append(f"G{g_item['g_num']}({orient})")
            else:
                row.append("")
        ws_mat.append(row)

    # Sheet 4: Per_Dataset_Coverage_and_R2 (Strictly computed on identified representative G-vectors)
    ws_ds = wb.create_sheet(title='Per_Dataset_Coverage_and_R2')
    ws_ds.append([
        'Dataset', 'Cells_or_Observations', 'Total_G', 'Covered_G', 'Coverage_%',
        'Variance_Captured_%', 'R2_Full', 'R2_Optimal', 'Delta_R2_Loss',
        'Fidelity_Tier', 'Assigned_ES_Signatures', 'Detailed_G_Assignments'
    ])
    dataset_preview_rows = []
    for r_id, s in roi_info.items():
        sample_gs = [g for g in g_data if g['roi'] == r_id]
        cov_gs = [g for g in sample_gs if g['g_idx'] in target_strat['g_assignment']]
        var_cap = sum(g['weight'] for g in cov_gs)
        sample_tot_var = sum(g['weight'] for g in sample_gs)
        assigned_es = sorted(set(target_strat['g_assignment'][g['g_idx']][0] for g in cov_gs), key=lambda x: int(x.split('_')[1]) if '_' in x and x.split('_')[1].isdigit() else x)
        assignments_str = []
        for g in sorted(cov_gs, key=lambda x: x['g_num']):
            lbl, hit = target_strat['g_assignment'][g['g_idx']]
            orient = hit[0]
            pct = (hit[1] / g['count'] * 100) if g['count'] > 0 else 0
            assignments_str.append(f"G{g['g_num']}->{lbl}({orient})[{pct:.0f}%]")

        r2_f, r2_o, delta, _ = target_strat['r2_per_sample'].get(r_id, (None, None, None, []))
        if delta is not None:
            r2_f_val = round(r2_f, 4)
            r2_o_val = round(r2_o, 4)
            delta_val = round(delta, 4)
            interp = 'High Fidelity (<0.05 loss)' if delta < 0.05 else ('Acceptable (0.05-0.15)' if delta <= 0.15 else 'Noticeable Loss (>0.15)')
        else:
            r2_f_val = 'N/A'
            r2_o_val = 'N/A'
            delta_val = 'N/A'
            interp = 'N/A (No L-Matrix)'

        cov_pct_ds = round(len(cov_gs) / len(sample_gs) * 100, 2) if sample_gs else 0.0
        var_pct_ds = round(var_cap / sample_tot_var * 100, 2) if sample_tot_var > 0 else 0.0

        ws_ds.append([
            r_id, s['n_cells'], len(sample_gs), len(cov_gs),
            cov_pct_ds, var_pct_ds,
            r2_f_val, r2_o_val, delta_val,
            interp, "; ".join(assigned_es), ", ".join(assignments_str)
        ])
        dataset_preview_rows.append({
            'Dataset': r_id,
            'Total_G': len(sample_gs),
            'Covered_G': len(cov_gs),
            'Coverage_%': f"{cov_pct_ds:.1f}%",
            'Variance_%': f"{var_pct_ds:.1f}%",
            'R2_Full': r2_f_val,
            'R2_Optimal': r2_o_val,
            'Delta_R2': delta_val,
            'Fidelity_Tier': interp,
            'Assigned_ES': "; ".join(assigned_es)
        })

    # Sheet 5: Per_G_Coverage_Detail
    ws_perg = wb.create_sheet(title='Per_G_Coverage_Detail')
    ws_perg.append([
        'Dataset', 'G_Key', 'G_Num', 'Total_Features_In_G', 'Assigned_ES',
        'Orientation', 'Matched_Features_Count', 'Overlap_%',
        'Variance_Weight', 'Status', 'Matched_Features_List'
    ])
    for g in g_data:
        if g['g_idx'] in target_strat['g_assignment']:
            lbl, hit = target_strat['g_assignment'][g['g_idx']]
            orient, n_m, matched_list = hit
            pct = round(n_m / g['count'] * 100, 1) if g['count'] > 0 else 0
            ws_perg.append([
                g['roi'], g['gkey'], g['g_num'], g['count'], lbl, orient,
                n_m, pct, round(g['weight'], 4), 'Covered', ", ".join(matched_list[:100])
            ])
        else:
            ws_perg.append([
                g['roi'], g['gkey'], g['g_num'], g['count'], 'UNASSIGNED', 'None',
                0, 0.0, round(g['weight'], 4), 'Uncovered', ''
            ])

    opt_es_result_path = os.path.join(output_dir, "Optimal_ES_Result.xlsx")
    wb.save(opt_es_result_path)
    log("Generated streamlined master deliverable: Optimal_ES_Result.xlsx (5 sheets)", 0.88)

    # Prepare DataFrames for GUI preview & HTML report
    es_preview_rows = []
    cum_g = 0
    cum_var = 0.0
    for rk, es in enumerate(target_strat['selected'], 1):
        cum_g += len(es['new_g'])
        cum_var += es['var_gain']
        d_cnt = sum(1 for gi in es['new_g'] if target_strat['g_assignment'][gi][1][0] == '+')
        i_cnt = sum(1 for gi in es['new_g'] if target_strat['g_assignment'][gi][1][0] == '-')
        es_preview_rows.append({
            'Rank': rk,
            'ES_ID': es['lbl'],
            'Length': es['len'],
            'New_Gs_Covered': len(es['new_g']),
            'Direct (+)': d_cnt,
            'Inverse (-)': i_cnt,
            'Cumulative_Gs': cum_g,
            'Coverage_%': f"{(cum_g / total_g * 100.0):.1f}%" if total_g > 0 else "0.0%",
            'Variance_%': f"{(cum_var / total_available_var * 100.0):.1f}%" if total_available_var > 0 else "0.0%",
            'Mean_Fit_%': f"{es['mean_fit_pct']:.1f}%",
            'Exact_Sign_Sequence': tuple_to_str(es['mod'], max_items=25),
            'Longer_Extensions': es.get('longer_ext_summary', '0'),
            'Top_Longer_Extension': es.get('top_longer_ext', '-')
        })
    df_es = pd.DataFrame(es_preview_rows)

    mat_rows = []
    for r_id, s in roi_info.items():
        row_dict = {'Dataset': r_id, 'Total_G': len([g for g in g_data if g['roi'] == r_id])}
        for es in target_strat['selected']:
            lbl = es['lbl']
            cands = [gi for gi in es['new_g'] if g_data[gi]['roi'] == r_id]
            if cands:
                rep_gi = cands[0]
                g_item = g_data[rep_gi]
                orient = target_strat['g_assignment'][rep_gi][1][0]
                row_dict[lbl] = f"G{g_item['g_num']}({orient})"
            else:
                row_dict[lbl] = ""
        mat_rows.append(row_dict)
    df_mat = pd.DataFrame(mat_rows)

    df_dataset = pd.DataFrame(dataset_preview_rows)

    anc_rows = []
    for s in strategies_eval:
        anc_rows.append({
            'Anchor_Strategy': s['Anchor_Strategy'],
            'ES_Count': s['ES_Count'],
            'Datasets_Covered': f"{s['Datasets_Covered']}/{total_rois}",
            'Covered_Gs': f"{s['Covered_Gs']}/{total_g}",
            'Coverage_%': f"{s['Coverage_%']}%",
            'Variance_%': f"{s['Variance_%']}%",
            'Mean_R2_opt': _na(s['Mean_R2_opt']),
            'Mean_Delta_R2': _na(s['Mean_Delta_R2']),
            'High_Fidelity_%': _na(s['Excellent_%'], '%')
        })
    df_anc = pd.DataFrame(anc_rows)

    duration_sec = round(time.time() - t0, 2)
    summary = {
        'total_samples': total_rois,
        'datasets_covered': target_strat['Datasets_Covered'],
        'datasets_covered_pct': target_strat['Datasets_Covered_%'],
        'total_g': total_g,
        'total_unique_features': len(all_features),
        'shared_all_datasets': len(shared_all_features),
        'param_mode': eff_param_mode,
        'length_mode': eff_length_mode,
        'recurrence_mode': eff_rec_mode,
        'alpha': alpha_len,
        'alpha_length': alpha_len,
        'alpha_recurrence': alpha_rec,
        'use_bonferroni': use_bonferroni,
        'exact_subset_limit': exact_subset_limit,
        'min_es_length': min_es_length,
        'max_es_length': max_es_length,
        'min_g_recurrence': eff_min_recurrence if eff_min_recurrence <= total_rois else None,
        'r_min_by_len': {L: (r if r <= total_rois else None) for L, r in r_min_by_len.items()},
        'r_min_summary': r_min_summary,
        'run_all_strategies': bool(run_all_strategies),
        'max_p_ds': max_p_ds_val,
        'n_candidates_tested': total_mined,
        'bonferroni_threshold': bonferroni_threshold,
        'p_val_at_r_min': p_val_at_r_min,
        'stat_note': stat_note,
        'mining_mode': resolved_mining_mode,
        'min_tail_pct': min_tail_pct,
        'max_tail_pct': max_tail_pct,
        'es_count': target_strat['ES_Count'],
        'g_covered': target_strat['Covered_Gs'],
        'coverage_pct': target_strat['Coverage_%'],
        'variance_explained_pct': target_strat['Variance_%'],
        'avg_r2_full': target_strat['Mean_R2_full'],
        'avg_r2_optimal': target_strat['Mean_R2_opt'],
        'avg_delta_r2': target_strat['Mean_Delta_R2'],
        'high_fidelity_pct': target_strat['Excellent_%'],
        'duration_sec': duration_sec,
        'opt_es_result_path': opt_es_result_path,
        'es_combinations_csv_path': es_combinations_csv_path,
        'anchor_xlsx_path': anchor_xlsx_path,
    }

    # 4. Generate HTML Summary Report
    html_report_path = os.path.join(output_dir, "Analysis_Summary_Report.html")
    generate_html_summary_report(
        output_path=html_report_path,
        summary=summary,
        params={
            'param_mode': eff_param_mode,
            'length_mode': eff_length_mode,
            'recurrence_mode': eff_rec_mode,
            'alpha': alpha_len,
            'alpha_length': alpha_len,
            'alpha_recurrence': alpha_rec,
            'use_bonferroni': use_bonferroni,
            'exact_subset_limit': exact_subset_limit,
            'min_es_length': min_es_length,
            'max_es_length': max_es_length,
            'min_tail_pct': min_tail_pct,
            'max_tail_pct': max_tail_pct,
            'min_g_recurrence': eff_min_recurrence if eff_min_recurrence <= total_rois else f"None (>{total_rois})"
        },
        df_es=df_es,
        df_mat=df_mat,
        df_dataset=df_dataset,
        df_anc=df_anc
    )
    summary['html_report_path'] = html_report_path
    log("Generated visual summary report: Analysis_Summary_Report.html", 0.94)

    # 5. Create ZIP Bundle containing all deliverables
    zip_bundle_path = os.path.join(output_dir, "Deliverables_Bundle.zip")
    with zipfile.ZipFile(zip_bundle_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.write(opt_es_result_path, arcname="Optimal_ES_Result.xlsx")
        zf.write(html_report_path, arcname="Analysis_Summary_Report.html")
        zf.write(anchor_xlsx_path, arcname="Anchor_Strategies_Comparison.xlsx")
        zf.write(es_combinations_csv_path, arcname="ES_Combinations.csv")
    summary['zip_bundle_path'] = zip_bundle_path
    log(f"All deliverables generated in {summary['duration_sec']}s!", 1.00)

    return summary, df_es, df_mat, df_dataset, df_anc
