"""
POLICY REGENERATION — CRICKET SQUAD XI & FEATURE-SUBSET OPTIMIZER
=================================================================
Uses the latest Policy Regeneration algorithm (LearnedQuadraticValueCritic,
ImpactModel, and common_factor_combine) to evolve and select high-performing
k-player Playing-XI subsets from a franchise squad while respecting role and
overseas constraints.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple
import numpy as np


@dataclass(frozen=True)
class Feature:
    feature_id: int
    feature_name: str
    feature_type: str
    feature_representation: np.ndarray
    feature_weight: float
    algebraic_base: float = 2.0


class FeatureSpace:
    def __init__(self, features: Sequence[Feature]) -> None:
        self._features = {f.feature_id: f for f in features}
        self._ordered_ids = sorted(self._features.keys())

    @property
    def feature_ids(self) -> List[int]:
        return list(self._ordered_ids)

    def get(self, fid: int) -> Feature:
        return self._features[fid]

    def distance(self, fid_a: int, fid_b: int) -> float:
        va = np.asarray(self._features[fid_a].feature_representation, dtype=np.float64)
        vb = np.asarray(self._features[fid_b].feature_representation, dtype=np.float64)
        return float(np.linalg.norm(va - vb))

    def algebraic_bases(self) -> Dict[int, float]:
        return {fid: self._features[fid].algebraic_base for fid in self._ordered_ids}


@dataclass
class Policy:
    policy_id: str
    feature_ids: Tuple[int, ...]
    parent_ids: Tuple[str, ...] = ()
    generation_created: int = 0
    reward: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.feature_ids = tuple(sorted(set(int(f) for f in self.feature_ids)))

    def copy(self) -> "Policy":
        return Policy(
            self.policy_id,
            tuple(self.feature_ids),
            tuple(self.parent_ids),
            self.generation_created,
            self.reward,
            dict(self.metadata),
        )


@dataclass
class Population:
    policies: List[Policy]
    generation: int = 0


class LearnedQuadraticValueCritic:
    """
    Value critic V_psi(x) = bias + linear^T x + quad^T x^2 fitted strictly from
    observed squad-combination evaluation scores.
    """

    def __init__(self, n_features: int, l2_reg: float = 1e-2) -> None:
        self.n_features = n_features
        self.l2_reg = l2_reg
        self.bias = 0.0
        self.linear_coefs = np.zeros(n_features, dtype=np.float64)
        self.quad_coefs = np.zeros(n_features, dtype=np.float64)

    def fit(self, X: np.ndarray, returns: np.ndarray) -> None:
        if len(X) < 4:
            return
        X = np.asarray(X, dtype=np.float64)
        y = np.asarray(returns, dtype=np.float64)
        Phi = np.column_stack([np.ones(len(X)), X, X ** 2])
        reg = np.eye(Phi.shape[1]) * self.l2_reg
        reg[0, 0] = 0.0
        w = np.linalg.solve(Phi.T @ Phi + reg, Phi.T @ y)
        self.bias = float(w[0])
        self.linear_coefs = w[1 : 1 + self.n_features].copy()
        self.quad_coefs = w[1 + self.n_features :].copy()

    def evaluate(self, a: np.ndarray) -> float:
        a = np.asarray(a, dtype=np.float64)
        return float(
            self.bias + np.dot(self.linear_coefs, a) + np.dot(self.quad_coefs, a ** 2)
        )

    def partial_derivative(self, a: np.ndarray, j: int) -> float:
        a = np.asarray(a, dtype=np.float64)
        return float(self.linear_coefs[j] + 2.0 * self.quad_coefs[j] * a[j])


@dataclass(frozen=True)
class FeatureImpactRecord:
    feature_id: int
    effective_impact: float
    g2: float


class ImpactModel:
    def __init__(self, value_function: LearnedQuadraticValueCritic, feature_space: FeatureSpace) -> None:
        self.value_function = value_function
        self.feature_space = feature_space
        bases = feature_space.algebraic_bases()
        self.a_point = np.array([bases[fid] for fid in feature_space.feature_ids], dtype=np.float64)

    def compute_for_policy(self, policy: Policy, all_features: bool = False) -> Dict[int, FeatureImpactRecord]:
        active = set(policy.feature_ids)
        a_masked = np.where([fid in active for fid in self.feature_space.feature_ids], self.a_point, 0.0)
        raw_val = self.value_function.evaluate(a_masked)
        targets = self.feature_space.feature_ids if all_features else list(policy.feature_ids)
        recs: Dict[int, FeatureImpactRecord] = {}
        for fid in targets:
            base_a = self.feature_space.get(fid).algebraic_base
            deriv = self.value_function.partial_derivative(a_masked, fid)
            eff = 0.0 if deriv == 0.0 else float(abs(raw_val / deriv))
            g2 = float(np.log(eff + 1e-8) / np.log(base_a))
            recs[fid] = FeatureImpactRecord(fid, eff, g2)
        return recs


def common_factor_combine(g2_1: float, g2_2: float, base_a: float) -> float:
    gc = float(np.sqrt(max(0.0, g2_1 * g2_2)))
    return float(base_a ** gc)


def select_parents(pop: Population, n_parents: int, rng: np.random.Generator) -> List[Policy]:
    policies = pop.policies
    selected: List[Policy] = []
    used = set()
    for _ in range(min(n_parents, len(policies))):
        pool = [p for p in policies if p.policy_id not in used]
        if not pool:
            break
        k = min(3, len(pool))
        contenders = [pool[int(i)] for i in rng.choice(len(pool), size=k, replace=False)]
        winner = max(contenders, key=lambda p: (float(p.reward if p.reward is not None else -1e9), p.policy_id))
        selected.append(winner)
        used.add(winner.policy_id)
    return selected


def regenerate_offspring(
    parents: Sequence[Policy],
    fs: FeatureSpace,
    imp: ImpactModel,
    offspring_id: str,
    generation: int,
    k_feat: int,
) -> Optional[Policy]:
    if len(parents) < 2:
        return None
    p1, p2 = parents[0], parents[1]
    f1, f2 = set(p1.feature_ids), set(p2.feature_ids)
    f_c, f_u = sorted(f1 & f2), sorted((f1 | f2) - (f1 & f2))
    r1, r2 = imp.compute_for_policy(p1), imp.compute_for_policy(p2)
    c_scores = {f: common_factor_combine(r1[f].g2, r2[f].g2, fs.get(f).algebraic_base) for f in f_c}
    chosen = list(sorted(f_c, key=lambda f: (-c_scores[f], f))[:k_feat])
    u_g2 = {f: (r1[f].g2 if f in r1 else r2[f].g2) for f in f_u}
    for f in sorted(f_u, key=lambda x: (-u_g2[x], x)):
        if len(chosen) >= k_feat:
            break
        chosen.append(f)
    if len(chosen) < k_feat:
        all_r = imp.compute_for_policy(p1, all_features=True)
        rem = sorted([f for f in fs.feature_ids if f not in chosen], key=lambda x: (-all_r[x].g2, x))
        chosen.extend(rem[: k_feat - len(chosen)])
    return Policy(offspring_id, tuple(sorted(chosen)), (p1.policy_id, p2.policy_id), generation)


def optimize_xi_with_policy_regeneration(
    scored_squad_rows: List[Dict[str, Any]],
    k_select: int = 11,
    population_size: int = 12,
    n_generations: int = 10,
    seed: int = 1701,
) -> Dict[str, Any]:
    """
    Use the latest Policy Regeneration (common_factor + LearnedQuadraticValueCritic)
    to search for an optimal k_select=11 Playing-XI subset from scored_squad_rows.
    """
    n = len(scored_squad_rows)
    if n <= k_select:
        return {
            "xi_indices": list(range(n)),
            "best_reward": float(sum(float(r.get("score", 0.0)) for r in scored_squad_rows)),
            "generations": 0,
            "offspring_accepted": 0,
            "method": "policy_regeneration_common_factor",
        }

    rng = np.random.default_rng(seed)
    feats = []
    for idx, r in enumerate(scored_squad_rows):
        rep = np.array([
            float(r.get("bat_score", 0.0)) / 100.0,
            float(r.get("bowl_score", 0.0)) / 100.0,
            float(r.get("score", 0.0)) / 100.0,
            1.0 if r.get("overseas") else 0.0,
        ], dtype=np.float64)
        feats.append(Feature(
            feature_id=idx,
            feature_name=str(r.get("player", f"P{idx}")),
            feature_type=str(r.get("role", "BAT")),
            feature_representation=rep,
            feature_weight=float(r.get("score", 0.0)),
            algebraic_base=2.0,
        ))
    fs = FeatureSpace(feats)

    def eval_subset(fids: Sequence[int]) -> float:
        combo = [scored_squad_rows[i] for i in fids]
        roles = [str(x.get("role", "UNKNOWN")) for x in combo]
        overseas = sum(1 for x in combo if bool(x.get("overseas", False)))
        base_score = sum(float(x.get("score", 0.0)) for x in combo)
        # Soft penalty for constraint violations so Policy Regeneration steers toward valid XIs
        penalty = 0.0
        if overseas > 4:
            penalty += 150.0 * (overseas - 4)
        wk_cnt = roles.count("WK")
        if wk_cnt < 1:
            penalty += 120.0
        elif wk_cnt > 2:
            penalty += 60.0 * (wk_cnt - 2)
        bat_unit = sum(1 for r in roles if r in ("BAT", "WK", "AR"))
        bowl_unit = sum(1 for r in roles if r in ("BOWL", "AR"))
        if bat_unit < 6:
            penalty += 80.0 * (6 - bat_unit)
        if bowl_unit < 5:
            penalty += 80.0 * (5 - bowl_unit)
        if roles.count("BAT") < 2:
            penalty += 60.0 * (2 - roles.count("BAT"))
        if roles.count("BOWL") < 2:
            penalty += 60.0 * (2 - roles.count("BOWL"))
        if "UNKNOWN" in roles:
            penalty += 40.0 * roles.count("UNKNOWN")
        return float(base_score - penalty)

    def encode_mask(fids: Sequence[int]) -> np.ndarray:
        v = np.zeros(n, dtype=np.float64)
        for i in fids:
            v[i] = 2.0
        return v

    pop_policies: List[Policy] = []
    buf_X: List[np.ndarray] = []
    buf_R: List[float] = []
    for i in range(population_size):
        fids = tuple(sorted(int(x) for x in rng.choice(n, size=k_select, replace=False)))
        rew = eval_subset(fids)
        pop_policies.append(Policy(f"init_{i}", fids, generation_created=0, reward=rew))
        buf_X.append(encode_mask(fids))
        buf_R.append(rew)

    pop = Population(pop_policies, generation=0)
    critic = LearnedQuadraticValueCritic(n, l2_reg=1e-2)
    critic.fit(np.asarray(buf_X), np.asarray(buf_R))

    accepted_count = 0
    for gen in range(n_generations):
        pop.generation = gen
        imp = ImpactModel(critic, fs)
        for o_idx in range(max(2, population_size // 2)):
            parents = select_parents(pop, 2, rng)
            offspring = regenerate_offspring(
                parents, fs, imp, f"cf_g{gen}_{o_idx}", gen, k_select
            )
            if offspring is None:
                continue
            rew = eval_subset(offspring.feature_ids)
            offspring.reward = rew
            buf_X.append(encode_mask(offspring.feature_ids))
            buf_R.append(rew)
            worst_idx = min(
                range(len(pop.policies)),
                key=lambda i: (float(pop.policies[i].reward or -1e9), pop.policies[i].policy_id),
            )
            if rew > float(pop.policies[worst_idx].reward or -1e9):
                pop.policies[worst_idx] = offspring
                accepted_count += 1
        critic.fit(np.asarray(buf_X[-500:]), np.asarray(buf_R[-500:]))

    best_pol = max(pop.policies, key=lambda p: (float(p.reward or -1e9), p.policy_id))
    return {
        "xi_indices": list(best_pol.feature_ids),
        "best_reward": round(float(best_pol.reward or 0.0), 3),
        "generations": n_generations,
        "offspring_accepted": accepted_count,
        "method": "policy_regeneration_common_factor",
    }
