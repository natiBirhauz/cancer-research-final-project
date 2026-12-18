"""Data-driven minimal recurrence (replaces the fixed "at least 2 datasets")."""

def compute_min_recurrence(p_ds, n_candidates, alpha=0.05):
    """
    Minimal recurrence (r_min): in how many datasets must an ES appear so that
    this is unlikely to be chance?  Replaces the fixed "at least 2 datasets".

    Input:
      p_ds         : {dataset: P_ds}  chance that a random ES of the chosen length matches
                     each dataset (the second output of compute_min_es_length)
      n_candidates : M, number of candidate ES that were tested (mined signatures)
      alpha        : significance level (default 0.05)

    Calculation:
      1. The number of datasets in which a random ES appears is a sum of independent
         yes/no events with probabilities P_ds (one per dataset). We compute its exact
         distribution with a simple dynamic programme (no scipy needed).
      2. Because we test M candidates, we correct for multiple testing (Bonferroni):
         an ES is significant only if  P(X >= r) <= alpha / M.
      3. r_min = smallest r that satisfies this.

    Output:
      (r_min, {r: P(X >= r)})   -- r_min is None if even "all datasets" is not significant
                                   (too few datasets to say anything).
    """
    dist = [1.0]                      # dist[k] = P(exactly k datasets matched)
    for p in p_ds.values():
        new = [0.0] * (len(dist) + 1)
        for k, v in enumerate(dist):
            new[k] += v * (1 - p)
            new[k + 1] += v * p
        dist = new
    tail = {r: sum(dist[r:]) for r in range(len(dist))}   # P(X >= r)
    threshold = alpha / max(1, n_candidates)
    for r in range(1, len(dist)):
        if tail[r] <= threshold:
            return r, tail
    return None, tail

if __name__ == "__main__":
    # Example: 6 datasets, each with a ~3.7% chance that a random ES of length L_min matches it,
    # 101 candidate ES tested (numbers from Gil's data with elbow tails)
    p_ds = {f"ds{i}": 0.037 for i in range(1, 7)}
    r_min, p_tail = compute_min_recurrence(p_ds, n_candidates=101, alpha=0.05)
    print("r_min =", r_min)
    print("P(random ES appears in >= r datasets):", {r: f"{v:.2g}" for r, v in p_tail.items()})
