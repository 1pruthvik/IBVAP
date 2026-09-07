# Estimated Time-To-Fence (TTF)

## Purpose & Scope
Estimated Time-to-Fence (TTF) is the **only predictive component** in the IBVAP architecture. It computes the estimated time (in seconds) before an entity crossing a perimeter region reaches a virtual fence boundary line.

## Mathematical Formulation
```
Approach Velocity:
v_approach = (dist_early - dist_curr) / (t_curr - t_early)   [pixels / sec]

Estimated Time-to-Fence:
TTF = dist_curr / v_approach   [seconds]
```

## Status States
- `estimate_available`: Target is actively closing distance towards the fence line with valid velocity.
- `stationary`: Target velocity is below noise threshold (`< 0.5 px/s`) or stationary.
- `moving_away`: Target distance to the virtual fence is increasing.
- `not_available`: Insufficient trajectory history points or invalid geometry.

## Smoothing Filter
To prevent single-frame tracking noise or camera jitter from fluctuating the prediction, a bounded Moving Average filter (`smoothing_window = 5`) is applied across consecutive TTF calculations per track.

## Technical Honesty & Limitations
> **IMPORTANT DISCLAIMER**:
> Without camera intrinsic/extrinsic calibration and homography transformation, image-plane pixel distance does not strictly equate to physical ground-plane meters. The platform explicitly presents this metric as **"Estimated Time-to-Fence"** to operators, serving as operational decision support rather than an absolute physical guarantee.
