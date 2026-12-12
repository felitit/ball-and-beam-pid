"""ToF gözlemleyicili döngünün analizi (tasarım/test aracı; cihaza girmez).

Döngü periyodik (ToF örneği her `period_ticks` tick'te bir) olduğundan çevrim `period_ticks` tick
üzerinden kaldırılır (lifted): uc = Λ(e^{jθ})·w, Λ P×P. Kritik nokta +1 (w = uc geri beslemesi);
L = -Λ için faz payı en büyük özdeğerin |λ| = 1 geçişinden, kazanç payı Floquet çarpanlarıyla
(plant kazancı ölçeklenerek) hesaplanır. Servo hız sınırı ve ±30° kırpma doğrusal analizde yoktur.
"""

import math
from dataclasses import dataclass

import numpy as np

from ballbeam.observer import ObserverModel, plant_discrete_mm_deg
from ballbeam.params import BeamParams

TS = 0.01


@dataclass(frozen=True)
class Margins:
    phase_deg: float
    gain_up: float          # plant kazancı bu kata çıkarılınca kararsız (Floquet)
    crossover_rad_s: float


def _per_tick(true_p: BeamParams, model: ObserverModel, gains: tuple[float, float, float],
              period: int, plant_delay: int, plant_scale: float, input_delay: int = 0,
              wire: bool = False, tof: bool = True):
    """Tick başına (A, B, C, D) sistemleri; durum [xp (3 + plant_delay), z (3 + D)], giriş w, çıkış uc."""
    kp, ki, kd = gains
    d = model.delay_ticks
    ad_t, bd_t = plant_discrete_mm_deg(true_p, TS)
    bd_t = bd_t * plant_scale
    nh = max(plant_delay, 0)
    nu = max(input_delay, 0)               # plant girisindeki ek gecikme (tick): gecikme payi icin
    npl = 3 + nh + nu
    nz = 3 + d
    use_i = ki > 0.0
    n = npl + nz + (1 if use_i else 0)                  # son durum (ki > 0): integratör
    ad_o = np.array(model.ad).reshape(3, 3)
    bd_o = np.array(model.bd)
    l_vec = np.array(model.gain)

    ap = np.zeros((npl, npl))
    ap[:3, :3] = ad_t
    bp = np.zeros(npl)
    if nh:
        ap[3, 0] = 1.0
        for j in range(4, 3 + nh):
            ap[j, j - 1] = 1.0
    if nu:
        u0 = 3 + nh                                  # u gecmisi: u0 en yeni
        bp[u0] = 1.0
        for j in range(u0 + 1, npl):
            ap[j, j - 1] = 1.0
        ap[:3, npl - 1] = bd_t                       # plant en eski u'yu gorur
    else:
        bp[:3] = bd_t
    hp = np.zeros(npl)
    hp[(2 + nh) if nh else 0] = 1.0                  # y = x(k - plant_delay)

    fz = np.zeros((nz, nz))
    fz[:3, :3] = ad_o
    if d:
        fz[3, 0] = 1.0
        for j in range(4, nz):
            fz[j, j - 1] = 1.0
    hz = np.zeros(nz)
    hz[-1 if d else 0] = 1.0
    gz = np.zeros(nz)
    gz[:3] = bd_o
    kvec = np.zeros(nz)
    kvec[0], kvec[1] = -kp, -kd                      # uc = kvec . z~ (ref = 0)

    systems = []
    for i in range(period):
        a = np.zeros((n, n))
        b = np.zeros(n)
        c = np.zeros(n)
        # z~ = z + Kt*(hp.xp - hz.z) + Kw*(xp[0] - z[0]) ; uc = kvec.z~ ; tel her tick (wire), ToF i == 0'da
        has_t = i == 0 and tof
        if wire and not tof:
            gw, gt = np.array(model.gain_wire), np.zeros(nz)
        elif wire:
            gw = np.array(model.gain_both[nz:]) if has_t else np.array(model.gain_wire)
            gt = np.array(model.gain_both[:nz]) if has_t else np.zeros(nz)
        else:
            gw = np.zeros(nz)
            gt = l_vec if has_t else np.zeros(nz)
        hw_z = np.zeros(nz)
        hw_z[0] = 1.0
        hw_p = np.zeros(npl)
        hw_p[0] = 1.0
        zt = np.zeros((nz, n))
        zt[:, npl:npl + nz] = np.eye(nz) - np.outer(gt, hz) - np.outer(gw, hw_z)
        zt[:, :npl] = np.outer(gt, hp) + np.outer(gw, hw_p)
        # Pid: integ += ki*Ts*(ref - x~) once per tick, uc = kvec.z~ + integ(new)
        c = kvec @ zt
        if use_i:
            c = c - ki * TS * zt[0]
            c[n - 1] += 1.0
        a[:npl, :npl] = ap
        b[:npl] = bp
        a[npl:npl + nz, :] = fz @ zt + np.outer(gz, c)  # z+ = F z~ + G uc
        if use_i:
            a[n - 1, :] = -ki * TS * zt[0]
            a[n - 1, n - 1] += 1.0                   # integ+ = integ - ki*Ts*x~ (ref 0)
        systems.append((a, b.reshape(-1, 1), c.reshape(1, -1)))
    return systems, n


def _lift(systems, n: int):
    """P tick üzerinden kaldırma: s_P = A_l s_0 + B_l W, uc = C_l s_0 + D_l W (uc_i = c_i s_i, doğrudan geçiş yok)."""
    p = len(systems)
    m = np.eye(n)
    nn = np.zeros((n, p))
    c_l = np.zeros((p, n))
    d_l = np.zeros((p, p))
    for i, (a, b, c) in enumerate(systems):
        c_l[i, :] = (c @ m)[0]
        d_l[i, :] = (c @ nn)[0]
        m = a @ m
        nn = a @ nn
        nn[:, i] += b[:, 0]
    return m, nn, c_l, d_l


def monodromy_stable(true_p: BeamParams, model: ObserverModel, gains, period: int,
                     plant_delay: int, plant_scale: float = 1.0, extra_delay_ticks: int = 0,
                     wire: bool = False, tof: bool = True) -> bool:
    """Floquet çarpanlarının hepsi birim çemberin içinde mi (plant kazancı `plant_scale`,
    plant girişine `extra_delay_ticks` ek gecikme)."""
    systems, n = _per_tick(true_p, model, gains, period, plant_delay, plant_scale, extra_delay_ticks, wire, tof)
    a_cl = np.eye(n)
    for a, b, c in systems:
        # kapalı çevrim: w = uc
        a_cl = (a + b @ c) @ a_cl
    return bool(np.max(np.abs(np.linalg.eigvals(a_cl))) < 1.0 - 1e-9)


def loop_margins(true_p: BeamParams, model: ObserverModel, gains, period: int, plant_delay: int,
                 wire: bool = False, tof: bool = True) -> Margins:
    """`wire=True`: tel her tick geçerli (fuzyon, %100 temas); False: yalnız ToF."""
    systems, n = _per_tick(true_p, model, gains, period, plant_delay, 1.0, 0, wire, tof)
    a_l, b_l, c_l, d_l = _lift(systems, n)
    ts_p = TS * period
    best = None
    thetas = np.linspace(1e-3, math.pi, 4000)
    eig_max = []
    lam_vals = []
    for th in thetas:
        z = np.exp(1j * th)
        lam_mat = c_l @ np.linalg.solve(z * np.eye(n) - a_l, b_l) + d_l
        ev = np.linalg.eigvals(-lam_mat)
        lam_vals.append(ev[np.argmax(np.abs(ev))])
    lam = np.array(lam_vals)
    mag = np.abs(lam)
    cross = np.flatnonzero((mag[:-1] >= 1.0) & (mag[1:] < 1.0))
    if cross.size == 0:
        raise ValueError("kesişim yok")
    pms = []
    for i in cross:
        ang = np.degrees(np.angle(lam[i])) + 180.0
        pms.append(((ang + 180.0) % 360.0) - 180.0)
        best = thetas[i] / ts_p
    pm = float(min(abs(v) for v in pms))
    lo, hi = 1.0, 1.0
    while monodromy_stable(true_p, model, gains, period, plant_delay, hi, 0, wire, tof) and hi < 100:
        lo, hi = hi, hi * 1.25
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        if monodromy_stable(true_p, model, gains, period, plant_delay, mid, 0, wire, tof):
            lo = mid
        else:
            hi = mid
    return Margins(pm, lo, float(best))
