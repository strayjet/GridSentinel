# Mathematical model

## Assumptions

Voltage magnitudes are 1 pu; line resistance and shunts are neglected; angle differences are small, so `sin(θ_i − θ_j) ≈ θ_i − θ_j`. Only active power in steady state is modelled.

## Units and signs

| Quantity | Unit / convention |
|---|---|
| Power | MW in data and output; per unit (`S_base` = 100 MVA) in the solve |
| Reactance | per unit on `S_base` |
| Angle | radians |
| Injection | generation minus demand |
| Line flow | positive from `from_bus` to `to_bus` |

## Equations

```
F_l = S_base (θ_i − θ_j) / x_l
P / S_base = B θ
B_ii = Σ 1/x over lines at bus i
B_ij = −Σ 1/x over lines between i and j
B = Aᵀ diag(1/x) A
```

Here `P` is in MW and `A` is the line-bus incidence matrix (+1 at `from`, −1 at `to`). `B` is singular, so the reference bus row and column are removed and `θ_ref = 0`.

## Reference bus and redispatch

Bus 1 is preferred. If it has no online generator, the bus with the largest online capacity is used. The reference fixes angles; it does not absorb mismatch. Missing generation `ΔP` is shared by headroom `h = Pmax − P`: `ΔP_g = ΔP h_g / Σh`. A shortfall beyond `Σh` is reported as a deficit. Minimum generator output is 0 MW.

## Numerical checks

| Check | Threshold |
|---|---|
| Total generation minus demand, before solving | 1e-6 MW |
| Largest bus mismatch, after solving | 1e-6 MW |
| Condition number of reduced B | at most 1e12 |
| Overload | loading above 100.0001% |
| Warning | loading 80% or more, not overloaded |

## Severity ranking

Compared in order: islanded or otherwise unsolved; unsupplied load (MW); total line flow above ratings (MW); peak loading; name. Values are rounded to six decimals so round-off does not decide order. This ordering is a design choice, not an industry standard.

## Remedial optimisation

With PTDF matrix `H`, generator and load bus maps `C_g` and `C_d`, demand `d`, shed `s`, and post-event dispatch `P0`:

```
constraints   Σ P_g + Σ s = Σ d
              −R ≤ H (C_g P_g − C_d (d − s)) ≤ R
              0 ≤ P_g ≤ Pmax,  0 ≤ s ≤ d
              t ≥ |P_g − P0|
stage 1       minimise Σ s
stage 2       minimise Σ t, with Σ s ≤ stage-1 value + 1e-7 MW
```

The result is applied and re-solved. It is shown as verified only if no line exceeds its rating. Generator changes are relative to the post-event dispatch. Optimal solutions need not be unique.

## Worked example

Two buses, `x` = 0.2 pu, 50 MW load at bus 2: `θ_2 = −(50/100) × 0.2 = −0.1 rad`, so `F = 100 × 0.1 / 0.2 = 50 MW`.
