"""Ball-and-beam model parameters and plant models (SI units)."""
from dataclasses import dataclass

import numpy as np
from scipy import signal


@dataclass(frozen=True)
class BeamParams:
    m: float = 0.0113    # ball mass [kg]: 14 mm celik bilye, 4/3*pi*0,007^3*7850 (tartiyla dogrula)
    r: float = 0.007     # ball radius [m]: 14 mm cap (kumpas 14,00 +-0,05)
    d: float = 0.004     # rail half-spacing [m]; d=0 -> flat rolling
    L: float = 0.5       # beam length [m]
    g: float = 9.81      # gravity [m/s^2]
    k_s: float = 0.15    # beam rad per servo rad (r_b = 200 mm referans poz)
    tau: float = 0.05    # servo time constant [s]

    def __post_init__(self):
        if self.d >= self.r:
            raise ValueError(f"rail half-spacing d={self.d} must be < ball radius r={self.r}")


def ball_gain(p: BeamParams) -> float:
    """Ball acceleration per beam angle, small angle [m/s^2 per rad].

    Solid ball rolling on two rails with half-spacing d: J = 2/5 m r^2,
    effective contact radius r_eff^2 = r^2 - d^2,
    K_b = m g / (m + J / r_eff^2) = g / (1 + 0.4 r^2 / r_eff^2).
    """
    r_eff_sq = p.r**2 - p.d**2
    return p.g / (1.0 + 0.4 * p.r**2 / r_eff_sq)


BAND_FRACTION = 0.02  # kiriş boyunun %2'si


def band_mm(p: BeamParams) -> float:
    """Top duruyor / yerleşme süresi bandı [mm] (Global Constraints: kiriş boyunun %2'si)."""
    return BAND_FRACTION * p.L * 1000.0


def _plant_ss(p: BeamParams) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Continuous model, states [x, v, phi], input servo angle u, output x."""
    a = np.array([[0.0, 1.0, 0.0],
                  [0.0, 0.0, ball_gain(p) * p.k_s],
                  [0.0, 0.0, -1.0 / p.tau]])
    b = np.array([[0.0], [0.0], [1.0 / p.tau]])
    c = np.array([[1.0, 0.0, 0.0]])
    return a, b, c


def plant_tf(p: BeamParams) -> signal.TransferFunction:
    """Servo angle [rad] -> ball position x [m]."""
    k = ball_gain(p) * p.k_s
    return signal.TransferFunction([k / p.tau], [1.0, 1.0 / p.tau, 0.0, 0.0])


def plant_ss_discrete(p: BeamParams, ts: float):
    """ZOH discretization; returns (Ad, Bd, Cd)."""
    a, b, c = _plant_ss(p)
    ad, bd, cd, _, _ = signal.cont2discrete((a, b, c, np.zeros((1, 1))), ts, method="zoh")
    return ad, bd, cd
