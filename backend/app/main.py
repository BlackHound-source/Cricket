from __future__ import annotations
import json, io, uuid, threading, time, sqlite3
from collections import defaultdict
from pathlib import Path
import pandas as pd
from fastapi import FastAPI, UploadFile, File, HTTPException, Query, BackgroundTasks, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from . import data_service as ds, analytics as an
from .config import BASE_DIR, MAX_UPLOAD_MB, JOBS_DB_FILE, ANALYST_API_KEY, CORS_ORIGINS

_JOB_DB_LOCK = threading.Lock()
_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: dict[str, list[float]] = defaultdict(list)
_INIT_STATE: dict = {'data_ready': False, 'error': None}


def _init_jobs_db() -> None:
    with _JOB_DB_LOCK:
        with sqlite3.connect(JOBS_DB_FILE) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tournament_jobs (
                    job_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    result_json TEXT,
                    error TEXT
                )
                """
            )
            conn.commit()


def _save_job(job_id: str, status: str, created_at: float, result: dict | None = None, error: str | None = None) -> None:
    _init_jobs_db()
    with _JOB_DB_LOCK:
        with sqlite3.connect(JOBS_DB_FILE) as conn:
            conn.execute(
                """
                INSERT INTO tournament_jobs (job_id, status, created_at, result_json, error)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(job_id) DO UPDATE SET
                    status=excluded.status,
                    result_json=excluded.result_json,
                    error=excluded.error
                """,
                (job_id, status, created_at, json.dumps(result) if result is not None else None, error),
            )
            # Prune jobs older than 24h to keep bounded storage
            cutoff = time.time() - 86400
            conn.execute("DELETE FROM tournament_jobs WHERE created_at < ?", (cutoff,))
            conn.commit()


def _get_job(job_id: str) -> dict | None:
    _init_jobs_db()
    with _JOB_DB_LOCK:
        with sqlite3.connect(JOBS_DB_FILE) as conn:
            row = conn.execute(
                "SELECT status, created_at, result_json, error FROM tournament_jobs WHERE job_id = ?",
                (job_id,),
            ).fetchone()
    if not row:
        return None
    status, created_at, result_json, error = row
    out = {'status': status, 'created_at': created_at}
    if result_json is not None:
        out['result'] = json.loads(result_json)
    if error is not None:
        out['error'] = error
    return out


def _run_tournament_job(job_id: str, iterations: int, batting_bias: float, as_of_date: str | None):
    created_at = time.time()
    _save_job(job_id, 'running', created_at)
    try:
        result = an.tournament_sim(iterations, batting_bias, as_of_date=as_of_date)
        _save_job(job_id, 'completed', created_at, result=result)
    except Exception as exc:
        _save_job(job_id, 'failed', created_at, error=str(exc))


def require_auth_and_rate_limit(request: Request):
    if ANALYST_API_KEY:
        header_key = request.headers.get('X-API-Key', '').strip()
        auth_header = request.headers.get('Authorization', '').strip()
        bearer = auth_header[7:].strip() if auth_header.lower().startswith('bearer ') else ''
        if header_key != ANALYST_API_KEY and bearer != ANALYST_API_KEY:
            raise HTTPException(401, 'Invalid or missing API key.')
    client_ip = request.client.host if request.client else 'local'
    now = time.time()
    with _RATE_LOCK:
        bucket = [t for t in _RATE_BUCKETS[client_ip] if now - t < 60.0]
        if len(bucket) >= 120:
            raise HTTPException(429, 'Rate limit exceeded. Please retry shortly.')
        bucket.append(now)
        _RATE_BUCKETS[client_ip] = bucket


app = FastAPI(
    title='IPL Cricket Intelligence',
    version='2.0.0',
    description='Evidence-led IPL squad, player and match decision support.',
)

allow_creds = '*' not in CORS_ORIGINS
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=allow_creds,
    allow_methods=['GET', 'POST'],
    allow_headers=['Authorization', 'Content-Type', 'X-API-Key'],
)


@app.on_event('startup')
def initialize_bundled_dataset():
    _init_jobs_db()
    try:
        result = ds.seed_bundled_history()
        _INIT_STATE['data_ready'] = bool(ds.deliveries().shape[0] > 0)
        _INIT_STATE['error'] = None
        print('Bundled cricket data initialization:', json.dumps(result, default=str))
    except Exception as exc:
        _INIT_STATE['data_ready'] = False
        _INIT_STATE['error'] = repr(exc)
        print('Bundled cricket data initialization failed:', repr(exc))


class XIRequest(BaseModel):
    team: str
    batting_bias: float = Field(.58, ge=0, le=1)
    conditions: str = 'balanced'
    venue: str = ''
    opponent: str | None = None
    as_of_date: str | None = None


class MatchRequest(BaseModel):
    team1: str
    team2: str
    batting_bias: float = Field(.58, ge=0, le=1)
    venue: str = ''
    pitch: str = 'balanced'
    iterations: int = Field(1000, ge=100, le=10000)
    as_of_date: str | None = None


class TournamentRequest(BaseModel):
    iterations: int = Field(25, ge=1, le=250)
    batting_bias: float = Field(.58, ge=0, le=1)
    as_of_date: str | None = None


class SingleAuctionPlayer(BaseModel):
    team: str
    player: str
    role: str
    country: str
    batting_bias: float = Field(.58, ge=0, le=1)


class MomentumForecastRequest(BaseModel):
    over_runs: list[float]
    horizon: int = Field(4, ge=1, le=10)


@app.get('/api/health')
def health():
    return {
        'status': 'ok',
        'service': 'ipl-cricket-intelligence',
        'data_ready': _INIT_STATE['data_ready'] or len(ds.deliveries()) > 0,
    }


@app.get('/api/ready')
def readiness():
    ready = len(ds.deliveries()) > 0
    if not ready:
        return JSONResponse(
            status_code=503,
            content={'status': 'not_ready', 'data_ready': False, 'error': _INIT_STATE.get('error')},
        )
    return {'status': 'ready', 'data_ready': True}


@app.get('/api/data/status')
def data_status():
    d = ds.deliveries()
    m = ds.metadata()
    s = an.squad_frame()
    return {
        **m,
        'squad_rows': len(s),
        'teams': sorted(s.team.unique().tolist()) if len(s) else [],
        'fixtures_uploaded': Path(ds.FIXTURES_FILE).exists(),
        'years': sorted(d.date.dt.year.dropna().astype(int).unique().tolist()) if len(d) else [],
        'competitions': sorted(d.competition.dropna().astype(str).unique().tolist()) if len(d) else [],
        'data_ready': len(d) > 0,
    }


async def read_upload(file: UploadFile) -> bytes:
    limit_bytes = MAX_UPLOAD_MB * 1024 * 1024
    chunks = []
    total = 0
    chunk_size = 1024 * 1024
    while True:
        chunk = await file.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > limit_bytes:
            raise HTTPException(413, f'File exceeds {MAX_UPLOAD_MB} MB upload limit.')
        chunks.append(chunk)
    return b''.join(chunks)


@app.post('/api/data/squads/upload', dependencies=[Depends(require_auth_and_rate_limit)])
async def upload_squads(file: UploadFile = File(...)):
    try:
        out = ds.save_squads(await read_upload(file), file.filename or 'squads.csv')
        return {'message': 'Squads uploaded.', 'rows': len(out), 'teams': sorted(out.team.unique().tolist())}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post('/api/data/history/upload', dependencies=[Depends(require_auth_and_rate_limit)])
async def upload_history(file: UploadFile = File(...)):
    try:
        raw = await read_upload(file)
        incoming, summary = ds.ingest_file(file.filename or 'history.zip', raw)
        merged = ds.append_deliveries(incoming)
        _INIT_STATE['data_ready'] = len(merged) > 0
        return {
            'message': 'Additional historical match data imported and merged.',
            'upload_summary': summary,
            'import_report': incoming.attrs.get('import_report', {}),
            'total_delivery_rows': int(len(merged)),
            'total_matches': int(merged.match_key.nunique()),
            'competitions': sorted(merged.competition.dropna().astype(str).unique().tolist()),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post('/api/data/fixtures/upload', dependencies=[Depends(require_auth_and_rate_limit)])
async def upload_fixtures(file: UploadFile = File(...)):
    try:
        out = ds.save_fixtures(await read_upload(file))
        return {'message': 'Fixtures uploaded.', 'fixtures': len(out), 'teams': sorted(set(out.team1) | set(out.team2))}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(400, str(e))


@app.get('/api/venues')
def venues():
    d = ds.deliveries()
    if d.empty:
        return {'venues': []}
    x = d[d.venue.fillna('').astype(str).str.strip().ne('')].groupby('venue').match_key.nunique().sort_values(ascending=False)
    return {'venues': [{'name': str(k), 'matches': int(v)} for k, v in x.items()]}


@app.get('/api/teams')
def teams():
    s = an.squad_frame()
    if s.empty:
        return {'teams': []}
    return {'teams': [{'name': t, 'players': int((s.team == t).sum())} for t in sorted(s.team.unique())]}


@app.get('/api/players/search')
def search_players(q: str = Query('', min_length=1), limit: int = 30):
    d = ds.deliveries()
    if d.empty:
        return {'results': []}
    names = sorted(set(d.batter.dropna().astype(str)) | set(d.bowler.dropna().astype(str)))
    ql = q.lower()
    found = [x for x in names if ql in x.lower()][:limit]
    p = an.player_table()
    p = p[p.player.isin(found)]
    return {'results': p.fillna(0).to_dict('records')}


@app.get('/api/players/{name}/profile')
def player_profile(name: str, as_of_date: str | None = None):
    try:
        return an.player_profile(name, as_of_date=as_of_date)
    except Exception as e:
        raise HTTPException(404, str(e))


@app.get('/api/players/{name}/matchups')
def player_matchups(name: str, as_of_date: str | None = None):
    try:
        nm, rows = an.player_matchups(name, as_of_date=as_of_date)
        return {'player': nm, 'matchups': rows}
    except Exception as e:
        raise HTTPException(404, str(e))


@app.post('/api/teams/xi')
def make_xi(req: XIRequest):
    try:
        xi = an.select_xi(req.team, req.batting_bias, req.conditions, req.venue, req.opponent, as_of_date=req.as_of_date)
        d_hist = an.history(as_of_date=req.as_of_date)
        ranked = an._scores_for_players(
            an.get_team(req.team), d_hist, req.batting_bias, req.conditions, req.venue, req.opponent,
            use_cache=(req.as_of_date is None),
        ).sort_values('score', ascending=False).to_dict('records')
        return {
            'team': xi.attrs.get('team', req.team),
            'selection_status': xi.attrs.get('status'),
            'batting_bias': req.batting_bias,
            'conditions': req.conditions,
            'venue': req.venue,
            'xi': xi.to_dict('records'),
            'ranked_squad': ranked,
        }
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post('/api/teams/xi/regenerate', dependencies=[Depends(require_auth_and_rate_limit)])
def regenerate_xi(req: XIRequest):
    try:
        return an.regenerate_xi_policy(
            req.team, req.batting_bias, req.conditions, req.venue, req.opponent, as_of_date=req.as_of_date
        )
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post('/api/matches/simulate', dependencies=[Depends(require_auth_and_rate_limit)])
def match_sim(req: MatchRequest):
    try:
        return an.simulate_fixture(
            req.team1, req.team2, req.batting_bias, req.venue, req.pitch, True, req.iterations, as_of_date=req.as_of_date
        )
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post('/api/matches/momentum-forecast')
def momentum_forecast(req: MomentumForecastRequest):
    try:
        return an.forecast_innings_momentum_rcsnf(req.over_runs, horizon=req.horizon)
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post('/api/tournament/simulate', dependencies=[Depends(require_auth_and_rate_limit)])
def tournament(req: TournamentRequest, background_tasks: BackgroundTasks):
    job_id = uuid.uuid4().hex[:12]
    _save_job(job_id, 'queued', time.time())
    background_tasks.add_task(_run_tournament_job, job_id, req.iterations, req.batting_bias, req.as_of_date)
    return {'job_id': job_id, 'status': 'queued', 'message': 'Full tournament simulation queued.'}


@app.get('/api/tournament/jobs/{job_id}')
def tournament_job(job_id: str):
    job = _get_job(job_id)
    if not job:
        raise HTTPException(404, 'Simulation job not found.')
    return job


@app.get('/api/matchups/team')
def team_matchups(team: str, opponent: str, as_of_date: str | None = None):
    try:
        return {'team': team, 'opponent': opponent, 'matchups': an.matchup_report(team, opponent, as_of_date=as_of_date)}
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post('/api/auction/shortlist', dependencies=[Depends(require_auth_and_rate_limit)])
async def auction_shortlist(team: str, batting_bias: float = Query(.58, ge=0, le=1), file: UploadFile = File(...)):
    try:
        raw = await read_upload(file)
        candidates = pd.read_csv(io.BytesIO(raw))
        cols = {c.lower().strip(): c for c in candidates.columns}

        def col(key, alts=()):
            for k in (key, *alts):
                if k in cols:
                    return candidates[cols[k]]
            return pd.Series('', index=candidates.index)

        frame = pd.DataFrame({
            'player': col('player', ('name', 'player_name')).astype(str),
            'team': team,
            'role': col('role', ('playing_role',)).astype(str),
            'country': col('country', ('nationality',)).astype(str),
            'type': col('type', ('player_type',)).astype(str),
        })
        frame['role_code'] = frame.role.map(an.norm_role)
        country = frame.country.fillna('').astype(str).str.strip().str.lower()
        frame['overseas'] = country.eq('') | (country.ne('') & ~country.str.contains('india'))
        result = an.auction_shortlist(frame, team, batting_bias=batting_bias)
        return {'team': team, 'shortlist': result.to_dict('records'), 'note': 'Ranking reflects squad-role fit and available historical evidence. It is not a valuation or auction-price forecast.'}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post('/api/auction/shortlist/single', dependencies=[Depends(require_auth_and_rate_limit)])
def auction_single(req: SingleAuctionPlayer):
    try:
        frame = pd.DataFrame([{'player': req.player, 'team': req.team, 'role': req.role, 'country': req.country, 'type': ''}])
        frame['role_code'] = frame.role.map(an.norm_role)
        country = frame.country.fillna('').astype(str).str.strip().str.lower()
        frame['overseas'] = country.eq('') | (country.ne('') & ~country.str.contains('india'))
        result = an.auction_shortlist(frame, req.team, batting_bias=req.batting_bias)
        return {'team': req.team, 'shortlist': result.to_dict('records'), 'note': 'Single-player fit assessment against the selected squad.'}
    except Exception as e:
        raise HTTPException(400, str(e))


@app.get('/api/caps/projections')
def cap_projections(season: str | None = None, competition: str = 'IPL', as_of_date: str | None = None):
    d = an.history(as_of_date=as_of_date)
    if d.empty:
        raise HTTPException(400, 'Upload historical delivery data first.')
    if competition:
        comp_mask = d.competition.astype(str).str.contains(competition, case=False, na=False)
        if comp_mask.any():
            d = d[comp_mask]
    if season:
        d = d[d.season.astype(str) == str(season)]
    else:
        latest = str(d.date.dt.year.max())
        d = d[d.date.dt.year.astype(str) == latest]
        season = latest
    if d.empty:
        raise HTTPException(404, f'No deliveries found for competition={competition!r}, season={season!r}.')
    bat = d.groupby('batter').agg(
        runs=('batter_runs', 'sum'), balls=('batter_ball', 'sum'),
        matches=('match_key', 'nunique'), dismissals=('wicket', 'sum'),
    ).reset_index().rename(columns={'batter': 'player'})
    bowl = d.groupby('bowler').agg(
        wickets=('bowler_wickets', 'sum'), balls=('legal', 'sum'),
        matches=('match_key', 'nunique'), runs_conceded=('runs_conceded', 'sum'),
    ).reset_index().rename(columns={'bowler': 'player'})
    bat['strike_rate'] = 100 * bat.runs / bat.balls.clip(lower=1)
    bat['projected_runs'] = bat.runs * (14 / bat.matches.clip(lower=1))
    bowl['economy'] = 6 * bowl.runs_conceded / bowl.balls.clip(lower=1)
    bowl['projected_wickets'] = bowl.wickets * (14 / bowl.matches.clip(lower=1))
    return {
        'season': season or 'all uploaded seasons',
        'competition': competition,
        'orange_cap': bat.sort_values('projected_runs', ascending=False).head(20).round(2).to_dict('records'),
        'purple_cap': bowl.sort_values('projected_wickets', ascending=False).head(20).round(2).to_dict('records'),
        'interpretation': 'Observed and rate-scaled projections, not a forward-looking calibrated season simulation.',
    }


FRONTEND_DIST = BASE_DIR / 'mathsproach-3d' / 'dist'
if FRONTEND_DIST.exists():
    app.mount('/assets', StaticFiles(directory=FRONTEND_DIST / 'assets'), name='assets')

    @app.get('/{full_path:path}')
    def spa(full_path: str):
        candidate = FRONTEND_DIST / full_path
        if candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / 'index.html')
