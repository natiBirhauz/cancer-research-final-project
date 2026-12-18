"""Data-driven minimal ES length (replaces the fixed 3-8 range)."""
from math import comb


def compute_min_es_length(tail_sizes_per_dataset, n_proteins, alpha=0.05):
    """
    Minimal ES length (L_min), derived from the data instead of a fixed value.

    Idea: a short ES matches many G vectors just by chance. We pick the smallest
    length L for which a RANDOM signature of length L has a small chance (<= alpha)
    of fully matching at least one G vector in a dataset.

    Input:
      tail_sizes_per_dataset : {dataset_name: [tail size of G1, tail size of G2, ...]}
                               (number of proteins in each G's elbow tail; G0 excluded)
      n_proteins             : N, number of proteins in the panel
      alpha                  : allowed chance-match probability per dataset (default 0.05)

    Calculation, for each candidate length L:
      1. Chance that a random ES of length L fully matches ONE G vector with tail size t:
             P_g(L) = C(t, L) / C(N, L)      -> all L proteins fall inside the tail
                    * 2^(1 - L)              -> and their signs agree (direct or fully inverse)
      2. Chance that it matches AT LEAST ONE G vector of a dataset:
             P_ds(L) = 1 - prod_g (1 - P_g(L))
      3. L_min = smallest L for which P_ds(L) <= alpha in the datasets (we take the
         worst / largest P_ds across datasets, to be safe).

    Output:
      (L_min, {dataset: P_ds(L_min)})   -- L_min is None if no length is specific enough
                                           (tails too small / panel too small).
    L_max: no fixed value is needed - an ES cannot be longer than the tail it sits in.
    """
    max_tail = max(t for ts in tail_sizes_per_dataset.values() for t in ts)
    for L in range(2, max_tail + 1):
        p_ds = {}
        for ds, tails in tail_sizes_per_dataset.items():
            p_none = 1.0
            for t in tails:
                p_g = comb(t, L) / comb(n_proteins, L) * 2 ** (1 - L) if t >= L else 0.0
                p_none *= (1 - p_g)
            p_ds[ds] = 1 - p_none
        if max(p_ds.values()) <= alpha:
            return L, p_ds
    return None, p_ds



if __name__ == "__main__":
    # Example: Gil's panel (N=10 proteins), elbow tails of 3-4 proteins per G, 9 G vectors per dataset
    tails = {"ds1": [3]*9, "ds2": [4, 4, 3, 3, 3, 4, 3, 3, 3]}
    L_min, p_ds = compute_min_es_length(tails, n_proteins=10, alpha=0.05)
    print("L_min =", L_min, " chance match per dataset:", {k: round(v, 4) for k, v in p_ds.items()})
