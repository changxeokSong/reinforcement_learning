"""통계 도구: 평균과 신뢰구간."""
import math

import numpy as np

# 95% 양측 t 분포 임계값 (자유도 1~30). scipy 없이 쓰기 위해 표로 둔다.
T_95 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228,
        2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086,
        2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042]


def mean_ci(values, axis=0):
    """평균과 95% t 신뢰구간의 반폭. 표본 단위는 학습 seed다.

    seed가 n개면 자유도 n-1의 t 분포를 쓴다. n이 작으면 구간이 넓어지는 게 정상이다.
    """
    x = np.asarray(values, dtype=float)
    n = x.shape[axis]
    mean = x.mean(axis=axis)
    if n < 2:
        return mean, np.zeros_like(mean)
    t = T_95[n - 2] if n - 2 < len(T_95) else 1.96
    half = t * x.std(axis=axis, ddof=1) / math.sqrt(n)
    return mean, half
