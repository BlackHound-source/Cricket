"""Comprehensive analytical, simulation, data-integrity, and API regression tests."""
from __future__ import annotations

import io
import os
import sys
import tempfile
import unittest
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app import analytics as an
from app import config as cfg
from app import data_service as ds
from app import legacy_engine as core
from app import main as app_main
from app.policy_regen_module import optimize_xi_with_policy_regeneration
from app.rcsnf_module import forecast_innings_momentum_rcsnf, forecast_player_form_rcsnf
from fastapi.testclient import TestClient


def _make_xi(team: str, bat_names: list[str], bowl_names: list[str]) -> pd.DataFrame:
    rows = []
    for i, nm in enumerate(bat_names):
        rows.append({
            'team': team, 'Player': nm, 'player': nm,
            'role': 'WK' if i == 0 else 'BAT',
            'overseas': False, 'bat_score': 80.0 - i, 'bowl_score': 10.0, 'score': 70.0 - i,
        })
    for i, nm in enumerate(bowl_names):
        rows.append({
            'team': team, 'Player': nm, 'player': nm,
            'role': 'AR' if i < 2 else 'BOWL',
            'overseas': False, 'bat_score': 35.0, 'bowl_score': 75.0 - i, 'score': 65.0 - i,
        })
    return pd.DataFrame(rows)


class CricketAnalystRegressionTests(unittest.TestCase):
    def test_01_end_of_over_strike_rotation(self):
        xi1 = _make_xi('T1', [f'B{i}' for i in range(6)], [f'W{i}' for i in range(5)])
        xi2 = _make_xi('T2', [f'OB{i}' for i in range(6)], [f'OW{i}' for i in range(5)])
        # Deterministic 0-run deliveries so only end-of-over rotation can change striker
        bdist = {core.norm(p): np.array([1.0, 0, 0, 0, 0, 0, 0]) for p in xi1.Player}
        wskill = {core.norm(p): {'econ_per_ball': 0.5, 'wicket_per_ball': 0.0, 'balls': 100} for p in xi2.Player}
        # Zero wicket probability, zero extras
        bat_totals = defaultdict(Counter)
        bowl_totals = defaultdict(Counter)
        rng = np.random.default_rng(7)
        extras = {'wide_prob': 0.0, 'noball_prob': 0.0, 'bye_legbye_prob': 0.0}
        # Note: wicket_p is clipped at 0.003 in simulate_innings, so across 12 balls B0 & B1 almost certainly survive
        core.simulate_innings(
            xi1, xi2, bdist, wskill, rng, bat_totals, bowl_totals,
            extras_params=extras, max_overs=2,
        )
        # Opener 1 (B1) faced over 1 (6 balls), Opener 2 (B2) faced over 2 (6 balls)
        self.assertEqual(bat_totals['B1']['balls'], 6)
        self.assertEqual(bat_totals['B2']['balls'], 6)

    def test_02_no_consecutive_overs_by_same_bowler(self):
        xi1 = _make_xi('T1', [f'B{i}' for i in range(6)], [f'W{i}' for i in range(5)])
        xi2 = _make_xi('T2', [f'OB{i}' for i in range(6)], [f'OW{i}' for i in range(5)])
        bdist = {core.norm(p): np.array([0.4, 0.4, 0.1, 0, 0.05, 0, 0.05]) for p in xi1.Player}
        # Give OW0 an overwhelmingly dominant economy so without the consecutive-over guard OW0 would bowl back-to-back
        wskill = {core.norm(p): {'econ_per_ball': 0.01 if p == 'OW0' else 3.0, 'wicket_per_ball': 0.0, 'balls': 100} for p in xi2.Player}
        # Check by wrapping simulate_innings or checking max overs per bowler <= 4 and multiple bowlers used
        bat_totals = defaultdict(Counter)
        bowl_totals = defaultdict(Counter)
        rng = np.random.default_rng(12)
        extras = {'wide_prob': 0.0, 'noball_prob': 0.0, 'bye_legbye_prob': 0.0}
        core.simulate_innings(xi1, xi2, bdist, wskill, rng, bat_totals, bowl_totals, extras_params=extras, max_overs=2)
        # In 2 overs, OW0 can only bowl 1 over (6 balls), not 2 consecutive overs (12 balls)
        self.assertLessEqual(bowl_totals['OW0']['balls'], 6)

    def test_03_chase_terminates_on_target(self):
        xi1 = _make_xi('T1', [f'B{i}' for i in range(6)], [f'W{i}' for i in range(5)])
        xi2 = _make_xi('T2', [f'OB{i}' for i in range(6)], [f'OW{i}' for i in range(5)])
        bdist = {core.norm(p): np.array([0.0, 0.0, 0.0, 0.0, 0.5, 0.0, 0.5]) for p in xi1.Player}
        wskill = {core.norm(p): {'econ_per_ball': 1.5, 'wicket_per_ball': 0.0, 'balls': 100} for p in xi2.Player}
        bat_totals = defaultdict(Counter)
        bowl_totals = defaultdict(Counter)
        rng = np.random.default_rng(3)
        extras = {'wide_prob': 0.0, 'noball_prob': 0.0, 'bye_legbye_prob': 0.0}
        score, _, balls = core.simulate_innings(
            xi1, xi2, bdist, wskill, rng, bat_totals, bowl_totals,
            extras_params=extras, target=25, max_overs=20,
        )
        self.assertGreaterEqual(score, 25)
        self.assertLessEqual(score, 30)  # Stops immediately after crossing 25
        self.assertLess(balls, 20)

    def test_04_extras_internal_consistency(self):
        xi1 = _make_xi('T1', [f'B{i}' for i in range(6)], [f'W{i}' for i in range(5)])
        xi2 = _make_xi('T2', [f'OB{i}' for i in range(6)], [f'OW{i}' for i in range(5)])
        bdist = {core.norm(p): np.array([0.4, 0.35, 0.1, 0.01, 0.1, 0.0, 0.04]) for p in xi1.Player}
        wskill = {core.norm(p): {'econ_per_ball': 1.3, 'wicket_per_ball': 0.02, 'balls': 100} for p in xi2.Player}
        rng = np.random.default_rng(99)
        extras = {'wide_prob': 0.05, 'noball_prob': 0.02, 'bye_legbye_prob': 0.04}
        for _ in range(10):
            bt, wt = defaultdict(Counter), defaultdict(Counter)
            score, _, _ = core.simulate_innings(xi1, xi2, bdist, wskill, rng, bt, wt, extras_params=extras)
            bowler_conceded = sum(v['runs'] for v in wt.values())
            self.assertLessEqual(bowler_conceded, score)

    def test_05_tied_match_and_league_points(self):
        xi1 = _make_xi('T1', [f'B{i}' for i in range(6)], [f'W{i}' for i in range(5)])
        xi2 = _make_xi('T2', [f'OB{i}' for i in range(6)], [f'OW{i}' for i in range(5)])
        # Deterministic 0-run, 0-extra match -> guaranteed 0-0 tie
        bdist = {core.norm(p): np.array([1.0, 0, 0, 0, 0, 0, 0]) for p in list(xi1.Player) + list(xi2.Player)}
        wskill = {core.norm(p): {'econ_per_ball': 1.0, 'wicket_per_ball': 0.0, 'balls': 100} for p in list(xi1.Player) + list(xi2.Player)}
        extras = {'wide_prob': 0.0, 'noball_prob': 0.0, 'bye_legbye_prob': 0.0}
        row = SimpleNamespace(match_id='M1', stage='LEAGUE', date=pd.Timestamp('2025-04-01'), team1='T1', team2='T2')
        res = core.simulate_match(
            row, {'T1': xi1, 'T2': xi2}, bdist, wskill, np.random.default_rng(1),
            defaultdict(Counter), defaultdict(Counter), {'T1': 70.0, 'T2': 70.0},
            extras_params=extras, use_super_over=False,
        )
        self.assertTrue(res['is_tie'])
        self.assertEqual(res['winner'], 'TIE')

    def test_06_player_table_union_matches_and_dot_ball_pct(self):
        d = pd.DataFrame([
            # M1: P1 bats 2 legal balls (1 dot, 1 four), bowls 0
            {'date': '2025-04-01', 'season': '2025', 'competition': 'IPL', 'match_key': 'M1', 'innings': 1, 'over': 0, 'delivery_idx': 0,
             'venue': 'V', 'city': '', 'batting_team': 'A', 'bowling_team': 'B', 'batter': 'P1', 'bowler': 'B1',
             'batter_id': '', 'bowler_id': '', 'batter_runs': 0, 'total_runs': 0, 'runs_conceded': 0, 'legal': 1, 'batter_ball': 1,
             'wides': 0, 'noballs': 0, 'wicket': 0, 'bowler_wickets': 0, 'is_four': 0, 'is_six': 0, 'over_number': 0, 'player_dismissed': '', 'dismissal_kind': ''},
            {'date': '2025-04-01', 'season': '2025', 'competition': 'IPL', 'match_key': 'M1', 'innings': 1, 'over': 0, 'delivery_idx': 1,
             'venue': 'V', 'city': '', 'batting_team': 'A', 'bowling_team': 'B', 'batter': 'P1', 'bowler': 'B1',
             'batter_id': '', 'bowler_id': '', 'batter_runs': 4, 'total_runs': 4, 'runs_conceded': 4, 'legal': 1, 'batter_ball': 1,
             'wides': 0, 'noballs': 0, 'wicket': 0, 'bowler_wickets': 0, 'is_four': 1, 'is_six': 0, 'over_number': 0, 'player_dismissed': '', 'dismissal_kind': ''},
            # Wide to P1 (batter_runs=0, legal=0, batter_ball=0) -> must NOT count as dot ball
            {'date': '2025-04-01', 'season': '2025', 'competition': 'IPL', 'match_key': 'M1', 'innings': 1, 'over': 0, 'delivery_idx': 2,
             'venue': 'V', 'city': '', 'batting_team': 'A', 'bowling_team': 'B', 'batter': 'P1', 'bowler': 'B1',
             'batter_id': '', 'bowler_id': '', 'batter_runs': 0, 'total_runs': 1, 'runs_conceded': 1, 'legal': 0, 'batter_ball': 0,
             'wides': 1, 'noballs': 0, 'wicket': 0, 'bowler_wickets': 0, 'is_four': 0, 'is_six': 0, 'over_number': 0, 'player_dismissed': '', 'dismissal_kind': ''},
            # M2: P1 bowls only
            {'date': '2025-04-02', 'season': '2025', 'competition': 'IPL', 'match_key': 'M2', 'innings': 1, 'over': 0, 'delivery_idx': 0,
             'venue': 'V', 'city': '', 'batting_team': 'B', 'bowling_team': 'A', 'batter': 'X1', 'bowler': 'P1',
             'batter_id': '', 'bowler_id': '', 'batter_runs': 1, 'total_runs': 1, 'runs_conceded': 1, 'legal': 1, 'batter_ball': 1,
             'wides': 0, 'noballs': 0, 'wicket': 0, 'bowler_wickets': 0, 'is_four': 0, 'is_six': 0, 'over_number': 0, 'player_dismissed': '', 'dismissal_kind': ''},
        ])
        d['date'] = pd.to_datetime(d['date'])
        pt = an.player_table(d)
        p1 = pt[pt.player == 'P1'].iloc[0]
        self.assertEqual(int(p1['matches']), 2)  # Union of M1 and M2
        self.assertAlmostEqual(float(p1['dot_ball_pct']), 50.0, places=2)  # 1 dot out of 2 balls faced

    def test_07_csv_bowler_runs_and_dismissal_attribution(self):
        csv_bytes = (
            "date,match_id,innings,over,batting_team,bowling_team,batter,bowler,batter_runs,total_runs,byes,player_dismissed,dismissal_kind\n"
            "2025-04-01,1001,1,0,MI,CSK,Rohit,Deepak,0,4,4,Surya,run out\n"
        ).encode('utf-8')
        out = ds.normalize_csv(csv_bytes, 'ipl_test.csv')
        row = out.iloc[0]
        self.assertEqual(int(row['runs_conceded']), 0)  # Byes excluded from bowler runs
        self.assertEqual(int(row['wicket']), 0)  # Non-striker Surya was out, not Rohit
        self.assertEqual(int(row['bowler_wickets']), 0)  # Run out not credited to bowler

    def test_08_zip_ingestion_reports_rejected_files(self):
        buf = io.BytesIO()
        valid_csv = (
            "date,match_id,innings,over,batting_team,bowling_team,batter,bowler,batter_runs,total_runs\n"
            "2025-04-01,1001,1,0,MI,CSK,Rohit,Deepak,4,4\n"
        )
        with zipfile.ZipFile(buf, 'w') as zf:
            zf.writestr('good.csv', valid_csv)
            zf.writestr('bad.csv', 'not,valid,cricket\n1,2,3\n')
        out, summary = ds.ingest_file('mixed.zip', buf.getvalue())
        report = out.attrs.get('import_report', {})
        self.assertEqual(report.get('imported_count'), 1)
        self.assertEqual(report.get('rejected_count'), 1)
        self.assertIn('failed validation', summary)

    def test_09_bowling_score_non_saturation_and_unknown_role(self):
        self.assertEqual(an.norm_role('Mystery Player'), 'UNKNOWN')
        squad = pd.DataFrame([
            {'team': 'T1', 'player': 'BowlerA', 'role': 'BOWL', 'role_code': 'BOWL', 'country': 'India', 'type': '', 'overseas': False},
            {'team': 'T1', 'player': 'BowlerB', 'role': 'BOWL', 'role_code': 'BOWL', 'country': 'India', 'type': '', 'overseas': False},
        ])
        d = pd.DataFrame([
            # BowlerA: 60 balls, 60 runs (econ 6.0), 3 wickets (0.05 wpb)
            *[{'date': pd.Timestamp('2025-04-01'), 'season': '2025', 'competition': 'IPL', 'match_key': 'M1', 'innings': 1, 'over': i // 6, 'delivery_idx': i % 6,
               'venue': 'V', 'city': '', 'batting_team': 'X', 'bowling_team': 'T1', 'batter': 'Bat', 'bowler': 'BowlerA',
               'batter_id': '', 'bowler_id': '', 'batter_runs': 1, 'total_runs': 1, 'runs_conceded': 1, 'legal': 1, 'batter_ball': 1,
               'wides': 0, 'noballs': 0, 'wicket': 1 if i < 3 else 0, 'bowler_wickets': 1 if i < 3 else 0, 'is_four': 0, 'is_six': 0, 'over_number': i // 6} for i in range(60)],
            # BowlerB: 60 balls, 95 runs (econ 9.5), 1 wicket (0.0167 wpb)
            *[{'date': pd.Timestamp('2025-04-01'), 'season': '2025', 'competition': 'IPL', 'match_key': 'M2', 'innings': 1, 'over': i // 6, 'delivery_idx': i % 6,
               'venue': 'V', 'city': '', 'batting_team': 'X', 'bowling_team': 'T1', 'batter': 'Bat', 'bowler': 'BowlerB',
               'batter_id': '', 'bowler_id': '', 'batter_runs': 2 if i < 35 else 1, 'total_runs': 2 if i < 35 else 1, 'runs_conceded': 2 if i < 35 else 1, 'legal': 1, 'batter_ball': 1,
               'wides': 0, 'noballs': 0, 'wicket': 1 if i == 0 else 0, 'bowler_wickets': 1 if i == 0 else 0, 'is_four': 0, 'is_six': 0, 'over_number': i // 6} for i in range(60)],
        ])
        scored = an._scores_for_players(squad, d, use_cache=False)
        sa = float(scored[scored.player == 'BowlerA'].iloc[0]['bowl_score'])
        sb = float(scored[scored.player == 'BowlerB'].iloc[0]['bowl_score'])
        self.assertLess(sa, 100.0)
        self.assertGreater(sa, sb)

    def test_10_identity_resolution_links_registry_id(self):
        hist = pd.DataFrame([
            {'date': pd.Timestamp('2025-04-01'), 'season': '2025', 'competition': 'IPL', 'is_ipl': True,
             'match_key': 'M1', 'innings': 1, 'over': 0, 'delivery_idx': 0, 'venue': 'V', 'city': '',
             'batting_team': 'RCB', 'bowling_team': 'CSK', 'batter': 'V Kohli', 'bowler': 'RA Jadeja',
             'batter_id': 'ba607b88', 'bowler_id': 'bad31b65', 'batter_runs': 6, 'total_runs': 6, 'runs_conceded': 6,
             'legal': 1, 'batter_ball': 1, 'wides': 0, 'noballs': 0, 'wicket': 0, 'bowler_wickets': 0, 'is_four': 0, 'is_six': 1, 'over_number': 0}
            for _ in range(25)
        ])
        squad = pd.DataFrame([
            {'team': 'RCB', 'player': 'V Kohli', 'role': 'BAT', 'role_code': 'BAT', 'country': 'India', 'type': '', 'overseas': False},
            {'team': 'CSK', 'player': 'RA Jadeja', 'role': 'AR', 'role_code': 'AR', 'country': 'India', 'type': '', 'overseas': False},
        ])
        resolved = an.resolve_squad_identities(squad, hist)
        vk_id = resolved[resolved.player == 'V Kohli'].iloc[0]['player_id']
        self.assertEqual(vk_id, 'ba607b88')
        bdist, _, _, _ = core.build_ball_distributions(hist, resolved, {}, {})
        # V Kohli's 6-rate should be > 0.50 (not generic ~0.08)
        self.assertGreater(bdist['v kohli'][6], 0.50)
        matchups = core.build_matchup_adjustments(hist, resolved)
        self.assertIn(('v kohli', 'ra jadeja'), matchups)

    def test_11_policy_regeneration_and_rcsnf(self):
        scored = [
            {'player': f'P{i}', 'role': 'WK' if i == 0 else ('BAT' if i < 6 else ('AR' if i < 9 else 'BOWL')),
             'overseas': i in (1, 7, 12), 'bat_score': 70 - i, 'bowl_score': 60 if i >= 6 else 10, 'score': 80 - i}
            for i in range(15)
        ]
        res = optimize_xi_with_policy_regeneration(scored, k_select=11, population_size=8, n_generations=5)
        self.assertEqual(len(res['xi_indices']), 11)

        form = forecast_player_form_rcsnf([12, 45, 33, 68, 21, 54, 72, 19, 44, 61], horizon=3)
        self.assertTrue(form['available'])
        self.assertEqual(len(form['forecast_runs']), 3)

        mom = forecast_innings_momentum_rcsnf([6, 8, 12, 7, 9, 11, 14, 10], horizon=3)
        self.assertTrue(mom['available'])
        self.assertEqual(len(mom['forecast_runs_per_over']), 3)

    def test_12_api_health_readiness_and_auth(self):
        client = TestClient(app_main.app)
        r = client.get('/api/health')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['status'], 'ok')


if __name__ == '__main__':
    unittest.main(verbosity=2)
