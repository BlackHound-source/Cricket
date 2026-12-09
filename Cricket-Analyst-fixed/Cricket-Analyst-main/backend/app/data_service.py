from __future__ import annotations
import io, json, zipfile, os, tempfile, hashlib, threading
import numpy as np
from pathlib import Path
import pandas as pd
from .config import *
from . import legacy_engine as engine

CANON = [
    'date', 'season', 'competition', 'match_key', 'innings', 'over', 'delivery_idx',
    'venue', 'city', 'batting_team', 'bowling_team', 'batter', 'bowler',
    'batter_id', 'bowler_id', 'batter_runs', 'total_runs', 'runs_conceded',
    'legal', 'batter_ball', 'wides', 'noballs', 'wicket', 'bowler_wickets',
    'is_four', 'is_six', 'over_number', 'player_dismissed', 'dismissal_kind',
]

ALIASES = {
    'date': ['date', 'start_date', 'match_date'],
    'season': ['season', 'year'],
    'competition': ['competition', 'event', 'tournament', 'league'],
    'match_key': ['match_key', 'matchid', 'match_id', 'id'],
    'innings': ['innings', 'inning', 'inning_no'],
    'over': ['over', 'overs', 'over_number'],
    'venue': ['venue', 'stadium', 'ground'],
    'batting_team': ['batting_team', 'bat_team', 'team_batting'],
    'bowling_team': ['bowling_team', 'bowl_team', 'team_bowling'],
    'batter': ['batter', 'batsman', 'striker'],
    'bowler': ['bowler', 'bowling_player'],
    'batter_id': ['batter_id', 'batsman_id', 'striker_id'],
    'bowler_id': ['bowler_id', 'bowling_player_id'],
    'batter_runs': ['batter_runs', 'batsman_runs', 'runs_off_bat', 'runs_batter', 'batsmanrun'],
    'total_runs': ['total_runs', 'total_run', 'runs_total', 'totalrun'],
    # Do NOT alias total_runs here: bowler-conceded runs must exclude byes/legbyes/penalties.
    'runs_conceded': ['runs_conceded', 'bowler_runs', 'runs_bowler'],
    'legal': ['legal', 'is_legal_ball', 'is_legal'],
    'batter_ball': ['batter_ball', 'is_batter_ball'],
    'wicket': ['wicket', 'is_wicket', 'iswicketdelivery', 'player_dismissed_flag', 'wicket_any'],
    'bowler_wickets': ['bowler_wickets', 'credited_wickets', 'wicket_bowler_credited'],
    'wides': ['wides', 'iswide', 'is_wide'],
    'noballs': ['noballs', 'isnoball', 'is_noball'],
    'player_dismissed': ['player_dismissed', 'dismissed_player', 'wicket_player_out'],
    'dismissal_kind': ['dismissal_kind', 'kind', 'wicket_kind'],
}

_DATA_LOCK = threading.RLock()
_DELIVERIES_CACHE: dict = {'mtime': None, 'version': 0, 'df': None}


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=f'.{path.name}.', suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text)
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def _atomic_write_df_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=f'.{path.name}.', suffix='.tmp')
    os.close(fd)
    try:
        df.to_csv(tmp_name, index=False)
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def _atomic_write_df_parquet(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=f'.{path.name}.', suffix='.tmp')
    os.close(fd)
    try:
        df.to_parquet(tmp_name, index=False, compression='snappy')
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def _compact_dtypes(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for c in CANON:
        if c not in out.columns:
            out[c] = '' if c in (
                'season', 'competition', 'match_key', 'venue', 'city',
                'batting_team', 'bowling_team', 'batter', 'bowler',
                'batter_id', 'bowler_id', 'player_dismissed', 'dismissal_kind'
            ) else 0
    out['date'] = pd.to_datetime(out['date'], errors='coerce')
    int_cols = [
        'innings', 'over', 'delivery_idx', 'batter_runs', 'total_runs',
        'runs_conceded', 'legal', 'batter_ball', 'wides', 'noballs',
        'wicket', 'bowler_wickets', 'is_four', 'is_six', 'over_number',
    ]
    for c in int_cols:
        out[c] = pd.to_numeric(out[c], errors='coerce').fillna(0).astype('int32')
    str_cols = [
        'season', 'competition', 'match_key', 'venue', 'city',
        'batting_team', 'bowling_team', 'batter', 'bowler',
        'batter_id', 'bowler_id', 'player_dismissed', 'dismissal_kind',
    ]
    for c in str_cols:
        out[c] = out[c].fillna('').astype(str)
    return out[CANON]


def _pick(df, key, default=None):
    low = {str(c).strip().lower(): c for c in df.columns}
    for a in ALIASES.get(key, [key]):
        if a in low:
            return df[low[a]]
    return pd.Series(default, index=df.index)


def normalize_csv(raw: bytes, filename: str) -> pd.DataFrame:
    df = pd.read_csv(io.BytesIO(raw), low_memory=False)
    if df.empty:
        raise ValueError('The CSV contains no rows.')
    d = pd.DataFrame(index=df.index)
    d['date'] = pd.to_datetime(_pick(df, 'date'), errors='coerce')
    d['season'] = _pick(df, 'season', '').astype(str)
    d.loc[d.season.str.strip().isin(['', 'nan', 'None']), 'season'] = (
        d.loc[d.season.str.strip().isin(['', 'nan', 'None']), 'date']
        .dt.year.astype('Int64').astype(str)
    )
    d['competition'] = _pick(df, 'competition', '').fillna('').astype(str)
    blank_comp = d.competition.str.strip().isin(['', 'nan', 'None'])
    inferred_comp = 'IPL' if 'ipl' in str(filename).lower() else 'UNKNOWN'
    d.loc[blank_comp, 'competition'] = inferred_comp

    for k, default in [
        ('venue', ''), ('batting_team', ''), ('bowling_team', ''),
        ('batter', ''), ('bowler', ''), ('batter_id', ''), ('bowler_id', ''),
        ('player_dismissed', ''), ('dismissal_kind', ''),
    ]:
        d[k] = _pick(df, k, default).fillna(default).astype(str)

    raw_match_key = _pick(df, 'match_key', '').fillna('').astype(str)
    d['match_key'] = np.where(
        d['competition'].str.strip().str.lower().eq('ipl'),
        raw_match_key,
        d['competition'].astype(str) + ':' + raw_match_key,
    )
    missing_key = raw_match_key.str.strip().eq('')
    if missing_key.any():
        pair = pd.DataFrame({
            'a': d['batting_team'],
            'b': d['bowling_team'],
        }).apply(lambda x: '|'.join(sorted([x.a, x.b])), axis=1)
        venue_norm = d['venue'].str.strip().str.lower()
        d.loc[missing_key, 'match_key'] = (
            'upload:'
            + d.loc[missing_key, 'date'].astype(str)
            + ':' + pair.loc[missing_key]
            + ':' + venue_norm.loc[missing_key]
        )

    d['innings'] = pd.to_numeric(_pick(df, 'innings', 1), errors='coerce').fillna(1).astype(int)
    d['over'] = pd.to_numeric(_pick(df, 'over', 0), errors='coerce').fillna(0).astype(int)
    d['delivery_idx'] = df.groupby([d.match_key, d.innings, d.over], dropna=False).cumcount()
    d['city'] = ''

    for k, default in [
        ('batter_runs', 0), ('total_runs', None), ('runs_conceded', None),
        ('legal', 1), ('batter_ball', 1), ('wides', 0), ('noballs', 0),
        ('wicket', 0), ('bowler_wickets', None),
    ]:
        d[k] = pd.to_numeric(_pick(df, k, default), errors='coerce')

    extras_col = pd.to_numeric(_pick(df, 'extras', 0), errors='coerce').fillna(0)
    d['total_runs'] = d.total_runs.fillna(d.batter_runs + extras_col)

    byes_col = pd.to_numeric(_pick(df, 'byes', 0), errors='coerce').fillna(0)
    legbyes_col = pd.to_numeric(_pick(df, 'legbyes', 0), errors='coerce').fillna(0)
    penalty_col = pd.to_numeric(_pick(df, 'penalty', 0), errors='coerce').fillna(0)
    d['runs_conceded'] = d.runs_conceded.fillna(
        (d.total_runs - byes_col - legbyes_col - penalty_col).clip(lower=0)
    )

    d['legal'] = d.legal.fillna(1).astype(int)
    d['batter_ball'] = d.batter_ball.fillna(1).astype(int)
    d['wides'] = d.wides.fillna(0)
    d['noballs'] = d.noballs.fillna(0)

    lowcols = {str(c).strip().lower(): c for c in df.columns}
    has_player_dismissed = d['player_dismissed'].str.strip().ne('')
    if has_player_dismissed.any() or 'player_dismissed' in lowcols or 'dismissed_player' in lowcols:
        # Attribute batting dismissal strictly to the dismissed batter (not non-striker run-outs).
        dismissed_any = d['player_dismissed'].str.strip().ne('')
        batter_is_out = d['player_dismissed'].map(engine.norm) == d['batter'].map(engine.norm)
        d['wicket'] = np.where(dismissed_any, batter_is_out.astype(int), 0)
        kind = d['dismissal_kind'].str.strip().str.lower()
        non_credit = {'run out', 'retired hurt', 'obstructing the field', 'retired out'}
        if not any(c in lowcols for c in ['bowler_wickets', 'credited_wickets']):
            d['bowler_wickets'] = (dismissed_any & ~kind.isin(non_credit)).astype(int)
    else:
        kind = d['dismissal_kind'].str.strip().str.lower()
        non_credit = {'run out', 'retired hurt', 'obstructing the field', 'retired out'}
        if kind.ne('').any() and not any(c in lowcols for c in ['bowler_wickets', 'credited_wickets']):
            d['bowler_wickets'] = ((d.wicket.fillna(0) > 0) & ~kind.isin(non_credit)).astype(int)

    d['wicket'] = d.wicket.fillna(0).astype(int)
    d['bowler_wickets'] = d.bowler_wickets.fillna(d.wicket).astype(int)

    wide_raw = _pick(df, 'wides', 0).fillna(0).astype(str).str.lower()
    nb_raw = _pick(df, 'noballs', 0).fillna(0).astype(str).str.lower()
    wide_flag = wide_raw.isin(['1', '1.0', 'true', 'yes']) | (pd.to_numeric(wide_raw, errors='coerce').fillna(0) > 0)
    nb_flag = nb_raw.isin(['1', '1.0', 'true', 'yes']) | (pd.to_numeric(nb_raw, errors='coerce').fillna(0) > 0)
    d['legal'] = np.where(wide_flag | nb_flag, 0, d.legal).astype(int)
    d['batter_ball'] = np.where(wide_flag, 0, d.batter_ball).astype(int)
    d['is_four'] = (d.batter_runs == 4).astype(int)
    d['is_six'] = (d.batter_runs == 6).astype(int)
    d['over_number'] = d.over

    d = d[d.date.notna() & d.batter.ne('') & d.bowler.ne('')].copy()
    if d.empty:
        raise ValueError('Could not identify valid ball-by-ball rows. Check date, batter, bowler and run columns.')
    return _compact_dtypes(d)


def parse_json_bytes(raw: bytes, source: str) -> pd.DataFrame:
    obj = json.loads(raw)
    engine.CUTOFF = pd.Timestamp.max
    rows = engine.parse_match(obj, source)
    if not rows:
        return pd.DataFrame()
    first = rows[0]
    teams = sorted({str(first.get('batting_team', '')), str(first.get('bowling_team', ''))})
    date = pd.to_datetime(first.get('date'), errors='coerce')
    comp = str(first.get('competition', 'UNKNOWN'))
    venue = str(first.get('venue', '')).strip().lower()
    info = obj.get('info', {}) or {}
    toss = info.get('toss', {}) or {}
    sig_payload = json.dumps({
        'comp': comp,
        'date': str(date.date()),
        'teams': teams,
        'venue': venue,
        'match_type_number': info.get('match_type_number'),
        'toss': toss,
        'sample': [(r.get('batter'), r.get('bowler'), r.get('batter_runs'), r.get('total_runs')) for r in rows[:6]],
    }, sort_keys=True)
    digest = hashlib.sha256(sig_payload.encode('utf-8')).hexdigest()[:8]
    stable_key = f"{comp}:{date.date()}:{'|'.join(teams)}:{venue}:{digest}"
    for row in rows:
        row['match_key'] = stable_key
        row.setdefault('player_dismissed', '')
        row.setdefault('dismissal_kind', '')
    return _compact_dtypes(pd.DataFrame(rows))


def ingest_file(filename: str, raw: bytes, _depth: int = 0) -> tuple[pd.DataFrame, str]:
    ext = Path(filename).suffix.lower()
    frames = []
    imported_files = []
    rejected_files = []

    if ext == '.csv':
        df_csv = normalize_csv(raw, filename)
        frames = [df_csv]
        imported_files.append({'file': filename, 'rows': int(len(df_csv))})
    elif ext == '.json':
        df_json = parse_json_bytes(raw, filename)
        if df_json is not None and not df_json.empty:
            frames = [df_json]
            imported_files.append({'file': filename, 'rows': int(len(df_json))})
    elif ext == '.zip':
        if _depth > 2:
            raise ValueError('ZIP nesting depth exceeds maximum allowed limit (2).')
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            total_uncompressed = sum(info.file_size for info in z.infolist())
            if total_uncompressed > MAX_UNCOMPRESSED_MB * 1024 * 1024:
                raise ValueError(
                    f'ZIP uncompressed size ({total_uncompressed / (1024 * 1024):.1f} MB) '
                    f'exceeds {MAX_UNCOMPRESSED_MB} MB limit.'
                )
            names = [n for n in z.namelist() if not n.endswith('/') and not n.startswith('__MACOSX')]
            root_canonical = next((n for n in names if Path(n).name.lower() == 'deliveries.csv'), None)
            preferred_ipl = next((n for n in names if Path(n).name.lower() == 'deliveries_updated_ipl_upto_2025.csv'), None)
            if root_canonical:
                names = [root_canonical]
            elif preferred_ipl:
                names = [preferred_ipl]
            for name in names:
                b = z.read(name)
                low = name.lower()
                try:
                    if low.endswith('.csv'):
                        parsed = normalize_csv(b, name)
                        frames.append(parsed)
                        imported_files.append({'file': name, 'rows': int(len(parsed))})
                    elif low.endswith('.json'):
                        parsed = parse_json_bytes(b, name)
                        if parsed is not None and not parsed.empty:
                            frames.append(parsed)
                            imported_files.append({'file': name, 'rows': int(len(parsed))})
                    elif low.endswith('.zip'):
                        nested, _ = ingest_file(name, b, _depth=_depth + 1)
                        frames.append(nested)
                        nested_report = nested.attrs.get('import_report', {})
                        imported_files.extend(nested_report.get('imported_files', [{'file': name, 'rows': int(len(nested))}]))
                        rejected_files.extend(nested_report.get('rejected_files', []))
                except Exception as exc:
                    rejected_files.append({'file': name, 'error': str(exc)})
    else:
        raise ValueError('Upload CSV, JSON or ZIP.')

    frames = [x for x in frames if x is not None and not x.empty]
    if not frames:
        detail = f" Rejected: {rejected_files[:5]}" if rejected_files else ""
        raise ValueError('No usable match or delivery records were found in this upload.' + detail)

    out = pd.concat(frames, ignore_index=True, sort=False)
    out['date'] = pd.to_datetime(out.date, errors='coerce')
    out = out.dropna(subset=['date', 'batter', 'bowler']).drop_duplicates(
        ['match_key', 'innings', 'over', 'delivery_idx']
    )
    out = _compact_dtypes(out)
    report = {
        'imported_files': imported_files,
        'rejected_files': rejected_files,
        'imported_count': len(imported_files),
        'rejected_count': len(rejected_files),
        'rows': int(len(out)),
        'matches': int(out.match_key.nunique()),
    }
    out.attrs['import_report'] = report
    summary = f'{len(out):,} delivery rows across {out.match_key.nunique():,} matches'
    if rejected_files:
        summary += f' ({len(rejected_files)} file(s) failed validation)'
    return out, summary


def append_deliveries(incoming: pd.DataFrame) -> pd.DataFrame:
    with _DATA_LOCK:
        incoming_clean = _compact_dtypes(incoming)
        if DELIVERIES_PARQUET.exists() or DELIVERIES_FILE.exists():
            old = deliveries()
            merged = pd.concat([old, incoming_clean], ignore_index=True, sort=False)
        else:
            merged = incoming_clean
        merged['date'] = pd.to_datetime(merged.date, errors='coerce')
        merged = merged.drop_duplicates(['match_key', 'innings', 'over', 'delivery_idx'], keep='last')
        merged = _compact_dtypes(merged)

        _atomic_write_df_parquet(merged, DELIVERIES_PARQUET)
        _atomic_write_df_csv(merged, DELIVERIES_FILE)

        meta = metadata()
        meta.update({
            'delivery_rows': int(len(merged)),
            'matches': int(merged.match_key.nunique()),
            'first_date': str(merged.date.min().date()) if merged.date.notna().any() else '',
            'last_date': str(merged.date.max().date()) if merged.date.notna().any() else '',
            'seasons': sorted(merged.season.dropna().astype(str).unique().tolist()),
            'competitions': sorted(merged.competition.dropna().astype(str).unique().tolist()),
            'competition_counts': {
                str(k): {
                    'delivery_rows': int(v),
                    'matches': int(merged.loc[merged.competition == k, 'match_key'].nunique()),
                }
                for k, v in merged.groupby('competition').size().items()
            },
            'updated_at': pd.Timestamp.utcnow().isoformat(),
        })
        _atomic_write_text(META_FILE, json.dumps(meta, indent=2))
        _DELIVERIES_CACHE['mtime'] = DELIVERIES_PARQUET.stat().st_mtime
        _DELIVERIES_CACHE['version'] += 1
        _DELIVERIES_CACHE['df'] = merged
        return merged


def seed_bundled_history():
    """Seed or refresh the persistent workspace from the versioned Git archive."""
    if not BUNDLED_HISTORY_ARCHIVE.exists():
        return {'seeded': False, 'reason': 'bundled_archive_missing'}
    archive_hash = hashlib.sha256(BUNDLED_HISTORY_ARCHIVE.read_bytes()).hexdigest()
    current_meta = metadata()
    has_store = (
        (DELIVERIES_PARQUET.exists() and DELIVERIES_PARQUET.stat().st_size > 0)
        or (DELIVERIES_FILE.exists() and DELIVERIES_FILE.stat().st_size > 0)
    )
    if has_store and current_meta.get('archive_sha256') == archive_hash:
        return {'seeded': False, 'reason': 'bundled_archive_unchanged', **current_meta}
    with zipfile.ZipFile(BUNDLED_HISTORY_ARCHIVE) as archive:
        with archive.open('deliveries.csv') as stream:
            incoming = pd.read_csv(stream, low_memory=False, parse_dates=['date'])
    required_core = [c for c in CANON if c not in ('player_dismissed', 'dismissal_kind')]
    missing = [c for c in required_core if c not in incoming.columns]
    if missing:
        raise ValueError(f'Bundled archive is missing canonical columns: {missing}')
    merged = append_deliveries(incoming)
    meta = metadata()
    meta.update({
        'source': 'Git-bundled multi-competition T20 archive (2008–2026)',
        'archive_name': BUNDLED_HISTORY_ARCHIVE.name,
        'competitions': sorted(merged.competition.dropna().astype(str).unique().tolist()),
        'competition_counts': {
            str(k): {
                'delivery_rows': int(v),
                'matches': int(merged.loc[merged.competition == k, 'match_key'].nunique()),
            }
            for k, v in merged.groupby('competition').size().items()
        },
        'archive_sha256': archive_hash,
        'seeded_at': pd.Timestamp.utcnow().isoformat(),
    })
    _atomic_write_text(META_FILE, json.dumps(meta, indent=2))
    return {
        'seeded': True,
        'delivery_rows': int(len(merged)),
        'matches': int(merged.match_key.nunique()),
        'years': meta.get('seasons', []),
        'archive_sha256': archive_hash,
    }


def data_version() -> tuple:
    with _DATA_LOCK:
        p_mtime = DELIVERIES_PARQUET.stat().st_mtime if DELIVERIES_PARQUET.exists() else None
        c_mtime = DELIVERIES_FILE.stat().st_mtime if DELIVERIES_FILE.exists() else None
        return (p_mtime, c_mtime, _DELIVERIES_CACHE['version'])


def deliveries() -> pd.DataFrame:
    with _DATA_LOCK:
        if DELIVERIES_PARQUET.exists():
            mtime = DELIVERIES_PARQUET.stat().st_mtime
            if _DELIVERIES_CACHE['df'] is not None and _DELIVERIES_CACHE['mtime'] == mtime:
                return _DELIVERIES_CACHE['df']
            d = pd.read_parquet(DELIVERIES_PARQUET)
            d = _compact_dtypes(d)
            _DELIVERIES_CACHE['mtime'] = mtime
            _DELIVERIES_CACHE['df'] = d
            return d
        if DELIVERIES_FILE.exists():
            mtime = DELIVERIES_FILE.stat().st_mtime
            if _DELIVERIES_CACHE['df'] is not None and _DELIVERIES_CACHE['mtime'] == mtime:
                return _DELIVERIES_CACHE['df']
            d = pd.read_csv(DELIVERIES_FILE, low_memory=False, parse_dates=['date'])
            d = _compact_dtypes(d)
            try:
                _atomic_write_df_parquet(d, DELIVERIES_PARQUET)
                mtime = DELIVERIES_PARQUET.stat().st_mtime
            except Exception:
                pass
            _DELIVERIES_CACHE['mtime'] = mtime
            _DELIVERIES_CACHE['df'] = d
            return d
        return pd.DataFrame(columns=CANON)


def metadata():
    if META_FILE.exists():
        try:
            return json.loads(META_FILE.read_text())
        except Exception:
            pass
    return {'delivery_rows': 0, 'matches': 0, 'seasons': [], 'note': 'No data uploaded yet.'}


def save_squads(raw: bytes, filename: str):
    with _DATA_LOCK:
        s = pd.read_csv(io.BytesIO(raw))
        cols = {c.lower().strip(): c for c in s.columns}

        def get(c, alts=()):
            for a in (c, *alts):
                if a in cols:
                    return s[cols[a]]
            return pd.Series('', index=s.index)

        out = pd.DataFrame({
            'team': get('team', ('franchise', 'team_name')).fillna('').astype(str).str.strip(),
            'player': get('player', ('name', 'player_name')).fillna('').astype(str).str.strip(),
            'role': get('role', ('playing_role',)).fillna('').astype(str).str.strip(),
            'country': get('country', ('nationality',)).fillna('').astype(str).str.strip(),
            'type': get('type', ('player_type', 'status')).fillna('').astype(str).str.strip(),
        })
        out = out[(out.team != '') & (out.player != '')].drop_duplicates(['team', 'player'])
        if out.empty:
            raise ValueError('Squad file needs at least team and player columns.')
        if (out.country == '').any():
            missing_players = out.loc[out.country == '', 'player'].head(5).tolist()
            raise ValueError(
                'Every squad row must include a non-empty country/nationality '
                f'(missing for: {", ".join(missing_players)}).'
            )
        counts = out.groupby('team').player.nunique()
        if (counts < 11).any():
            raise ValueError('Each uploaded team needs at least 11 unique players: ' + str(counts[counts < 11].to_dict()))
        _atomic_write_df_csv(out, SQUADS_FILE)
        return out


def save_fixtures(raw: bytes):
    with _DATA_LOCK:
        f = pd.read_csv(io.BytesIO(raw))
        cols = {c.lower().strip(): c for c in f.columns}

        def get(c, alts=()):
            for a in (c, *alts):
                if a in cols:
                    return f[cols[a]]
            return pd.Series('', index=f.index)

        out = pd.DataFrame({
            'date': pd.to_datetime(get('date'), errors='coerce'),
            'team1': get('team1', ('home_team',)).fillna('').astype(str).str.strip(),
            'team2': get('team2', ('away_team',)).fillna('').astype(str).str.strip(),
            'venue': get('venue', ('stadium', 'ground')).fillna('').astype(str).str.strip(),
            'stage': get('stage', ('match_type',)).fillna('').astype(str).str.strip().replace('', 'LEAGUE'),
        })
        out = out.dropna(subset=['date'])
        out = out[(out.team1 != '') & (out.team2 != '')]
        if out.empty:
            raise ValueError('Fixtures need date, team1 and team2 columns.')
        _atomic_write_df_csv(out, FIXTURES_FILE)
        return out
