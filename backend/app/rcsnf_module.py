"""
R-CSNF v3 — RECURRENT CONTINUOUS SCHRÖDINGER NEURAL FIELD FOR CRICKET SEQUENCES
===============================================================================
Uses the RecurrentCSNF spectral ring reservoir to model and forecast sequential
cricket trajectories:
  1. Player recent-match batting/bowling form trajectories (next-match &
     multi-step recursive form forecast).
  2. Team over-by-over innings scoring momentum trajectories.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional
import numpy as np

TWO_PI = 2.0 * np.pi


def softplus(z):
    z_clean = np.nan_to_num(z, nan=0.0, posinf=50.0, neginf=-50.0)
    return np.logaddexp(0.0, z_clean)


class SpectralRingGrid:
    """Periodic 1-D lattice on S^1 with exact Fourier wavenumbers."""

    def __init__(self, n: int = 32, L: float = TWO_PI):
        self.n = n
        self.L = L
        self.x = np.linspace(0.0, L, n, endpoint=False)
        self.dx = L / n
        self.k = 2.0 * np.pi * np.fft.fftfreq(n, d=self.dx)
        self.k_sq = self.k ** 2


@dataclass
class RecurrentWaveConfig:
    z: np.ndarray
    phase: np.ndarray
    omegas: np.ndarray
    omega_weights: np.ndarray
    D_psi: float
    D_phi: float
    alpha_inject: float
    V_amp_psi: float = 0.5
    V_amp_phi: float = 0.5

    def amplitude(self):
        return softplus(self.z)

    def copy(self):
        return RecurrentWaveConfig(
            self.z.copy(),
            self.phase.copy(),
            self.omegas.copy(),
            self.omega_weights.copy(),
            float(self.D_psi),
            float(self.D_phi),
            float(self.alpha_inject),
            float(self.V_amp_psi),
            float(self.V_amp_phi),
        )


def fit_readout(F, Y, lam=1e-3, rcond=1e-4):
    """SVD ridge readout with spectral truncation and numerical guards."""
    if not (np.all(np.isfinite(F)) and np.all(np.isfinite(Y))):
        F = np.nan_to_num(F, nan=0.0, posinf=1.0, neginf=-1.0)
        Y = np.nan_to_num(Y, nan=0.0, posinf=1.0, neginf=-1.0)
    try:
        U, S, Vt = np.linalg.svd(F, full_matrices=False)
    except np.linalg.LinAlgError:
        reg = lam * np.eye(F.shape[1])
        return np.linalg.solve(F.T @ F + reg, F.T @ Y)
    S_filter = S / (S ** 2 + lam)
    cutoff = S[0] * rcond if len(S) > 0 and np.isfinite(S[0]) else 1e-12
    S_filter[S <= cutoff] = 0.0
    return Vt.T @ (S_filter[:, None] * (U.T @ Y))


class RecurrentCSNF:
    def __init__(
        self,
        grid_n: int = 32,
        input_dim: int = 1,
        output_dim: Optional[int] = None,
        num_lags: int = 3,
        packet_width: float = 0.35,
        pool_bins: int = 8,
        t_evolve: float = 1.0,
        evolve_steps: int = 5,
        tau: float = 1.0,
        washout: int = 3,
        ridge_lambda: float = 1e-3,
        rcond: float = 1e-4,
        include_direct_lags: bool = True,
        seed: Optional[int] = 42,
    ):
        assert grid_n % pool_bins == 0, "grid_n must be divisible by pool_bins"
        self.grid_n = grid_n
        self.input_dim = input_dim
        self.output_dim = output_dim
        self.grid = SpectralRingGrid(n=grid_n)
        self.num_lags = num_lags
        self.packet_width = packet_width
        self.pool_bins = pool_bins
        self.t_evolve = t_evolve
        self.evolve_steps = evolve_steps
        self.tau = tau
        self.washout = washout
        self.ridge_lambda = ridge_lambda
        self.rcond = rcond
        self.include_direct_lags = include_direct_lags

        if seed is not None:
            rng = np.random.default_rng(seed)
            z_init = 0.15 * rng.standard_normal(self.grid.n)
            phase_init = 0.25 * rng.standard_normal(self.grid.n)
        else:
            z_init = np.zeros(self.grid.n)
            phase_init = np.zeros(self.grid.n)
        self.cfg = RecurrentWaveConfig(
            z=z_init,
            phase=phase_init,
            omegas=np.array([0.5, 1.25, 2.75]),
            omega_weights=np.array([0.6, 0.3, 0.1]),
            D_psi=0.01,
            D_phi=0.01,
            alpha_inject=0.60,
            V_amp_psi=0.4,
            V_amp_phi=0.4,
        )
        self.weights = None
        self.f_mean = None
        self.y_mean = None
        self.last_state = None
        self.last_lags = None
        self._build_static_operators()

    def _build_static_operators(self):
        n = self.grid.n
        x = self.grid.x
        self._dt = self.t_evolve / self.evolve_steps
        sub_dt = self._dt / self.tau
        self._prop_kinetic_psi = np.exp(-0.5j * self.cfg.D_psi * self.grid.k_sq * sub_dt)
        self._prop_kinetic_phi = np.exp(-0.5j * self.cfg.D_phi * self.grid.k_sq * sub_dt)
        self._V_psi = self.cfg.V_amp_psi * np.cos(2.0 * x)
        self._V_phi = self.cfg.V_amp_phi * np.sin(3.0 * x)
        t_mid = (np.arange(self.evolve_steps) + 0.5) * self._dt
        coup = np.zeros((self.evolve_steps, n), dtype=np.complex128)
        for w, weight in zip(self.cfg.omegas, self.cfg.omega_weights):
            coup += weight * np.exp(1j * (self.cfg.phase[None, :] - w * t_mid[:, None]))
        self._coupling = coup

    def _safe_normalize(self, psi, phi):
        norm_sq = np.vdot(psi, psi).real + np.vdot(phi, phi).real
        if not np.isfinite(norm_sq) or norm_sq < 1e-12:
            psi = np.ones(self.grid.n, dtype=np.complex128) / np.sqrt(self.grid.n)
            phi = np.zeros(self.grid.n, dtype=np.complex128)
            return psi, phi, 1.0
        norm = np.sqrt(norm_sq)
        return psi / norm, phi / norm, norm

    def _encode_lags(self, u_lags):
        u_clean = np.asarray(u_lags, dtype=float)
        if u_clean.ndim == 1:
            u_clean = u_clean[:, None]
        u_clean = np.nan_to_num(u_clean, nan=0.0, posinf=1.0, neginf=-1.0)
        k = u_clean.shape[0]
        weights = np.exp(-0.35 * np.arange(k))
        weights /= np.sum(weights)
        if k > 1:
            diff = u_clean[0] - u_clean[1]
            velocity = np.arctan2(np.sin(diff), np.cos(diff))
        else:
            velocity = np.zeros(self.input_dim)
        i_idx = np.arange(k)[:, None, None]
        f_idx = np.arange(self.input_dim)[None, :, None]
        vals = np.clip(u_clean, 0.0, 1.0)[:, :, None]
        centers = (self.grid.L * (0.15 + 0.70 * vals + (i_idx * 0.15) + f_idx / max(self.input_dim, 1))) % self.grid.L
        d = (self.grid.x[None, None, :] - centers + np.pi) % TWO_PI - np.pi
        packets = np.exp(-0.5 * (d / max(self.packet_width, 1e-4)) ** 2)
        tilt = np.exp(1j * (velocity[None, :, None] * (i_idx + 1) * np.pi * self.grid.x[None, None, :] / self.grid.L))
        phi = np.sum((weights[:, None, None] / self.input_dim) * packets * tilt, axis=(0, 1))
        psi = np.ones(self.grid.n, dtype=np.complex128) / np.sqrt(self.grid.n)
        psi, phi, _ = self._safe_normalize(psi, phi)
        return psi, phi

    def _step(self, prev_U, u_lags):
        n = self.grid.n
        psi_inj, phi_inj = self._encode_lags(u_lags)
        sub_dt = self._dt / self.tau
        a = self.cfg.amplitude()
        if prev_U is None:
            psi, phi = psi_inj, phi_inj
            norm0 = 1.0
        else:
            prev_psi, prev_phi = prev_U[:n], prev_U[n:]
            phase_kick_psi = self.cfg.alpha_inject * np.angle(psi_inj + 1e-12)
            phase_kick_phi = self.cfg.alpha_inject * np.angle(phi_inj + 1e-12)
            psi = (prev_psi * (1.0 - 0.5 * self.cfg.alpha_inject) + psi_inj * 0.5 * self.cfg.alpha_inject) * np.exp(1j * phase_kick_psi)
            phi = (prev_phi * (1.0 - 0.5 * self.cfg.alpha_inject) + phi_inj * 0.5 * self.cfg.alpha_inject) * np.exp(1j * phase_kick_phi)
            psi, phi, norm0 = self._safe_normalize(psi, phi)

        V_psi_local = self._V_psi * sub_dt
        V_phi_local = self._V_phi * sub_dt
        exp_diag_psi = np.exp(-1j * V_psi_local)
        exp_diag_phi = np.exp(-1j * V_phi_local)

        for k_idx in range(self.evolve_steps):
            psi = np.fft.ifft(np.fft.fft(psi) * self._prop_kinetic_psi)
            phi = np.fft.ifft(np.fft.fft(phi) * self._prop_kinetic_phi)
            c_val = a * self._coupling[k_idx] * sub_dt
            c_mag = np.abs(c_val)
            sin_c = np.sin(c_mag)
            psi_new = psi * exp_diag_psi - 1j * sin_c * (c_val / (c_mag + 1e-12)) * phi
            phi_new = phi * exp_diag_phi - 1j * sin_c * (np.conj(c_val) / (c_mag + 1e-12)) * psi
            psi, phi = psi_new, phi_new
            psi = np.fft.ifft(np.fft.fft(psi) * self._prop_kinetic_psi)
            phi = np.fft.ifft(np.fft.fft(phi) * self._prop_kinetic_phi)

        psi, phi, norm_final = self._safe_normalize(psi, phi)
        norm_err = abs(norm_final - norm0) / max(norm0, 1e-12)
        return np.concatenate([psi, phi]), norm_err

    def _features(self, U, lags):
        n = self.grid.n
        psi, phi = U[:n], U[n:]
        p_psi = (np.abs(psi) ** 2).reshape(self.pool_bins, -1).mean(axis=1)
        p_phi = (np.abs(phi) ** 2).reshape(self.pool_bins, -1).mean(axis=1)
        re_psi = psi.real.reshape(self.pool_bins, -1).mean(axis=1)
        im_psi = psi.imag.reshape(self.pool_bins, -1).mean(axis=1)
        re_phi = phi.real.reshape(self.pool_bins, -1).mean(axis=1)
        im_phi = phi.imag.reshape(self.pool_bins, -1).mean(axis=1)
        d_psi = np.fft.ifft(1j * self.grid.k * np.fft.fft(psi))
        flux_psi = np.imag(np.conj(psi) * d_psi).reshape(self.pool_bins, -1).mean(axis=1)
        parts = [p_psi, p_phi[:-1], re_psi, im_psi, re_phi, im_phi, flux_psi]
        if self.include_direct_lags:
            parts.append(np.nan_to_num(np.asarray(lags), nan=0.0, posinf=1.0, neginf=-1.0).reshape(-1))
        return np.nan_to_num(np.concatenate(parts), nan=0.0, posinf=1.0, neginf=-1.0)

    def _build_lag_matrix(self, x_clean, t):
        return np.stack([x_clean[t - lag if (t - lag) >= 0 else 0] for lag in range(self.num_lags)])

    def transform(self, x_seq, init_state=None):
        x_clean = np.asarray(x_seq, dtype=float)
        if x_clean.ndim == 1:
            x_clean = x_clean[:, None]
        x_clean = np.nan_to_num(x_clean, nan=0.0, posinf=1.0, neginf=-1.0)
        feats, norm_errs = [], []
        U = init_state
        lags = None
        for t in range(len(x_clean)):
            lags = self._build_lag_matrix(x_clean, t)
            U, err = self._step(U, lags)
            norm_errs.append(err if np.isfinite(err) else 0.0)
            feats.append(self._features(U, lags))
        self.last_state = U
        self.last_lags = lags
        return np.array(feats), (float(np.max(norm_errs)) if norm_errs else 0.0)

    def fit(self, x_train, y_train):
        Y = np.asarray(y_train, dtype=float)
        if Y.ndim == 1:
            Y = Y[:, None]
        self.output_dim = Y.shape[1]
        F, _ = self.transform(x_train)
        w_start = min(self.washout, max(0, len(F) - 3))
        F = F[w_start:]
        Y = Y[w_start:]
        self.f_mean = np.nan_to_num(F.mean(axis=0), nan=0.0)
        self.y_mean = np.nan_to_num(Y.mean(axis=0), nan=0.0)
        self.weights = fit_readout(F - self.f_mean, Y - self.y_mean, lam=self.ridge_lambda, rcond=self.rcond)
        return self

    def predict_recursive(self, warm_x, horizon: int):
        warm_arr = np.asarray(warm_x, dtype=float)
        if warm_arr.ndim == 1:
            warm_arr = warm_arr[:, None]
        self.transform(warm_arr, init_state=None)
        U = self.last_state.copy()
        lag_buf = self.last_lags.copy()
        feat = self._features(U, lag_buf)
        yhat = (feat - self.f_mean) @ self.weights + self.y_mean
        yhat = np.nan_to_num(yhat, nan=0.0, posinf=1.5, neginf=-0.5)
        preds = [yhat.copy()]
        for _ in range(1, horizon):
            lag_buf = np.vstack([yhat[None, :], lag_buf[:-1]]) if self.num_lags > 1 else yhat[None, :]
            U, _ = self._step(U, lag_buf)
            feat = self._features(U, lag_buf)
            yhat = (feat - self.f_mean) @ self.weights + self.y_mean
            yhat = np.nan_to_num(yhat, nan=0.0, posinf=1.5, neginf=-0.5)
            preds.append(yhat.copy())
        out = np.asarray(preds)
        return out[:, 0] if self.output_dim == 1 else out


def forecast_player_form_rcsnf(
    recent_runs: List[float],
    horizon: int = 3,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    Forecast a player's next `horizon` match batting outputs from their
    chronological match-by-match run sequence using RecurrentCSNF.
    """
    arr = np.asarray(recent_runs, dtype=float)
    if len(arr) < 8:
        return {
            "available": False,
            "reason": "At least 8 chronological matches are required for R-CSNF form forecasting.",
            "forecast_runs": [],
        }
    arr_min = float(np.min(arr))
    arr_max = float(np.max(arr))
    scale = max(arr_max - arr_min, 1.0)
    scaled = np.clip((arr - arr_min) / scale, 0.0, 1.0)
    x_tr = scaled[:-1]
    y_tr = scaled[1:]
    model = RecurrentCSNF(
        grid_n=32,
        input_dim=1,
        output_dim=1,
        num_lags=min(3, max(1, len(x_tr) // 3)),
        pool_bins=8,
        evolve_steps=5,
        washout=min(3, max(1, len(x_tr) // 4)),
        seed=seed,
    )
    model.fit(x_tr, y_tr)
    warm = scaled[-min(6, len(scaled)):]
    preds_scaled = model.predict_recursive(warm, horizon=horizon)
    preds_runs = np.clip(preds_scaled * scale + arr_min, 0.0, 200.0)
    return {
        "available": True,
        "model": "R-CSNF (Recurrent Continuous Schrödinger Neural Field)",
        "history_length": int(len(arr)),
        "horizon": int(horizon),
        "forecast_runs": [round(float(x), 1) for x in preds_runs],
        "recent_mean": round(float(np.mean(arr[-5:])), 1),
    }


def forecast_innings_momentum_rcsnf(
    over_runs: List[float],
    horizon: int = 4,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    Forecast next `horizon` overs' run-rate momentum from an over-by-over
    run sequence using RecurrentCSNF.
    """
    arr = np.asarray(over_runs, dtype=float)
    if len(arr) < 6:
        return {
            "available": False,
            "reason": "At least 6 completed overs are required for R-CSNF momentum forecasting.",
            "forecast_runs_per_over": [],
        }
    scale = max(float(np.max(arr)) - float(np.min(arr)), 6.0)
    arr_min = float(np.min(arr))
    scaled = np.clip((arr - arr_min) / scale, 0.0, 1.0)
    x_tr, y_tr = scaled[:-1], scaled[1:]
    model = RecurrentCSNF(
        grid_n=32,
        input_dim=1,
        output_dim=1,
        num_lags=min(3, max(1, len(x_tr) // 2)),
        pool_bins=8,
        evolve_steps=5,
        washout=min(2, max(1, len(x_tr) // 3)),
        seed=seed,
    )
    model.fit(x_tr, y_tr)
    preds_scaled = model.predict_recursive(scaled[-min(5, len(scaled)):], horizon=horizon)
    preds = np.clip(preds_scaled * scale + arr_min, 0.0, 36.0)
    return {
        "available": True,
        "model": "R-CSNF (Recurrent Continuous Schrödinger Neural Field)",
        "overs_observed": int(len(arr)),
        "horizon": int(horizon),
        "forecast_runs_per_over": [round(float(x), 2) for x in preds],
    }
