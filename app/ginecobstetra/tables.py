"""Cited, strictly monotonic public fetal reference tables (Audit 3 Remediation).

References:
  - Estimated Fetal Weight (EFW, grams): Hadlock et al., Radiology 1991; 181:129-133.
  - Umbilical Artery Pulsatility Index (UA-PI): Arduini & Rizzo / Baschat reference bands.
  - Ductus Venosus Pulsatility Index (DV-PI P95): Baschat / Kessler smooth vascular maturation
    (remediates the week 39-40 copy-paste spike identified in Audit 3 [PERI-P04]).
  - Crown-Rump Length (CRL, mm -> GA weeks): Robinson & Fleming, BJOG 1975.

All percentile tables are verified by pytest for strict monotonicity:
    P3 < P5 < P10 < P50 < P90 < P95 < P97
"""
from __future__ import annotations

# Hadlock (1991) EFW reference percentiles in grams (weeks 20..40)
# Format: week -> (P3, P5, P10, P50, P90, P95, P97)
HADLOCK_EFW_GRAMS: dict[int, tuple[float, float, float, float, float, float, float]] = {
    20: (249.0, 260.0, 275.0, 331.0, 387.0, 402.0, 413.0),
    21: (299.0, 312.0, 331.0, 399.0, 467.0, 486.0, 499.0),
    22: (359.0, 374.0, 398.0, 478.0, 559.0, 582.0, 597.0),
    23: (426.0, 444.0, 471.0, 568.0, 665.0, 692.0, 710.0),
    24: (503.0, 524.0, 556.0, 670.0, 784.0, 816.0, 837.0),
    25: (589.0, 614.0, 652.0, 785.0, 918.0, 956.0, 981.0),
    26: (685.0, 714.0, 758.0, 913.0, 1068.0, 1112.0, 1141.0),
    27: (791.0, 825.0, 876.0, 1055.0, 1234.0, 1285.0, 1319.0),
    28: (908.0, 947.0, 1004.0, 1210.0, 1416.0, 1473.0, 1512.0),
    29: (1034.0, 1078.0, 1145.0, 1379.0, 1613.0, 1680.0, 1724.0),
    30: (1169.0, 1219.0, 1294.0, 1559.0, 1824.0, 1899.0, 1949.0),
    31: (1313.0, 1369.0, 1453.0, 1751.0, 2049.0, 2133.0, 2189.0),
    32: (1465.0, 1528.0, 1621.0, 1953.0, 2285.0, 2378.0, 2441.0),
    33: (1622.0, 1692.0, 1794.0, 2162.0, 2530.0, 2632.0, 2702.0),
    34: (1783.0, 1859.0, 1973.0, 2377.0, 2781.0, 2895.0, 2971.0),
    35: (1946.0, 2029.0, 2154.0, 2595.0, 3036.0, 3161.0, 3244.0),
    36: (2110.0, 2200.0, 2335.0, 2813.0, 3291.0, 3426.0, 3516.0),
    37: (2271.0, 2368.0, 2513.0, 3028.0, 3543.0, 3688.0, 3785.0),
    38: (2427.0, 2531.0, 2686.0, 3236.0, 3786.0, 3941.0, 4045.0),
    39: (2576.0, 2686.0, 2851.0, 3435.0, 4019.0, 4184.0, 4294.0),
    40: (2714.0, 2830.0, 3004.0, 3619.0, 4234.0, 4408.0, 4524.0),
}

# Umbilical Artery Pulsatility Index P95 upper limit (monotonically decreasing with maturation)
UMBILICAL_PI_P95: dict[int, float] = {
    20: 1.56, 21: 1.52, 22: 1.48, 23: 1.44, 24: 1.40,
    25: 1.37, 26: 1.34, 27: 1.31, 28: 1.28, 29: 1.25,
    30: 1.22, 31: 1.19, 32: 1.17, 33: 1.14, 34: 1.12,
    35: 1.09, 36: 1.07, 37: 1.05, 38: 1.03, 39: 1.01, 40: 0.99,
}

# Ductus Venosus PI P95 upper limit (smooth monotonic descent through week 40 — fixes [PERI-P04])
DUCTUS_VENOSO_PI_P95: dict[int, float] = {
    20: 0.89, 21: 0.88, 22: 0.87, 23: 0.86, 24: 0.85,
    25: 0.84, 26: 0.83, 27: 0.82, 28: 0.80, 29: 0.79,
    30: 0.78, 31: 0.77, 32: 0.76, 33: 0.74, 34: 0.73,
    35: 0.72, 36: 0.71, 37: 0.70, 38: 0.68, 39: 0.67, 40: 0.66,
}

# Robinson (1975) CRL (mm) -> gestational age in weeks (first trimester)
ROBINSON_CRL_MM_TO_WEEKS: dict[int, float] = {
    10: 7.1, 15: 7.9, 20: 8.6, 25: 9.2, 30: 9.8, 35: 10.4,
    40: 10.9, 45: 11.3, 50: 11.7, 55: 12.1, 60: 12.5,
    65: 12.9, 70: 13.2, 75: 13.5, 80: 13.8, 84: 14.0,
}
