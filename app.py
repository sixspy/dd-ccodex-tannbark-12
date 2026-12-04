"""制革鞣制台 · FastAPI 入口。"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend import (
    bath_temp_stub,
    bin_flow,
    cut_ship_flow,
    domain_ref,
    gauge_flow,
    hide_flow,
    identity,
    liquor_seal_flow,
    mutex,
    ph_stub,
    pickle_flow,
    policy,
    store,
    tan_batch_flow,
)
from backend.store import bootstrap

ROOT = Path(__file__).resolve().parent
FRONTEND = ROOT / "frontend"

app = FastAPI(title="制革鞣制台", version="1.0.0")
_conn: sqlite3.Connection | None = None


def conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _conn = bootstrap()
    return _conn


@app.on_event("startup")
def _startup() -> None:
    conn()


def _token(authorization: str | None = None, x_token: str | None = None) -> str | None:
    if x_token:
        return x_token
    if authorization and authorization.lower().startswith("bearer "):
        return authorization.split(" ", 1)[1].strip()
    return None


def _user(authorization: str | None = None, x_token: str | None = None, write: bool = False):
    try:
        return identity.require(conn(), _token(authorization, x_token), write=write)
    except PermissionError as e:
        raise HTTPException(401, str(e)) from e


@app.exception_handler(policy.RuleError)
async def _rule_err(_: Request, exc: policy.RuleError):
    return JSONResponse({"ok": False, "error": str(exc)}, status_code=400)


@app.exception_handler(PermissionError)
async def _perm_err(_: Request, exc: PermissionError):
    return JSONResponse({"ok": False, "error": str(exc)}, status_code=401)


class LoginBody(BaseModel):
    username: str
    password: str


class PoolOpenBody(BaseModel):
    entry_code: str
    lot_id: int
    vat_id: int
    soak_hours: float = 12.0
    note: str = ""


class PickleOpenBody(BaseModel):
    run_code: str
    pool_id: int
    target_ph: float


class PickleReadingBody(BaseModel):
    ph_value: float
    acid_pct: float = 0.0
    source: str = "人工"


class RecipeBody(BaseModel):
    recipe_code: str
    tannin_pct: float
    salt_pct: float
    fatliquor_pct: float
    target_ph: float
    note: str = ""


class SealBody(BaseModel):
    event_code: str
    memo: str = ""


class BatchOpenBody(BaseModel):
    batch_code: str
    vat_id: int
    recipe_id: int
    pool_id: int | None = None
    head_in: int
    note: str = ""


class BatchCloseBody(BaseModel):
    mode: str = Field(description="informal | formal")


class GaugeBody(BaseModel):
    session_code: str
    batch_id: int
    sample_no: str
    thick_mm: float
    note: str = ""


class BinAssignBody(BaseModel):
    batch_id: int
    area_m2: float


class CutOrderBody(BaseModel):
    order_code: str
    bin_id: int
    gauge_id: int
    sample_m2: float
    ship_to: str = ""


@app.get("/api/health")
def health():
    s = store.stats(conn())
    return {"ok": True, "service": "tannbark", **s}


@app.get("/api/meta")
def meta():
    return {
        "ok": True,
        "name": "制革鞣制台",
        "domain": "其它垂类",
        "subdomain": "制革·鞣液封存与成革检选发运",
        "port": 13240,
        "accounts_demo": ["tanner/bark-demo", "viewer/bark-demo"],
        "invariants": [
            "未封存鞣液配方禁止开正式鞣制结批",
            "未合格厚度检禁止裁样发运扣面积",
        ],
        "stats": store.stats(conn()),
    }


@app.post("/api/login")
def login(body: LoginBody):
    try:
        data = identity.login(conn(), body.username, body.password)
        return {"ok": True, **data}
    except PermissionError as e:
        raise HTTPException(401, str(e)) from e


@app.post("/api/logout")
def logout(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    token = _token(authorization, x_token)
    if token:
        identity.logout(conn(), token)
    return {"ok": True}


@app.get("/api/me")
def me(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    user = _user(authorization, x_token)
    return {"ok": True, "user": user}


@app.get("/api/dashboard")
def dashboard(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "data": store.stats(conn())}


@app.get("/api/hides/species")
def api_species(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "items": hide_flow.list_species(conn())}


@app.get("/api/hides/lots")
def api_lots(authorization: str | None = Header(None), x_token: str | None = Header(None), status: str | None = None):
    _user(authorization, x_token)
    return {"ok": True, "items": hide_flow.list_lots(conn(), status)}


@app.post("/api/hides/lots/{lot_id}/lock")
def api_lock_lot(
    lot_id: int,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    user = _user(authorization, x_token, write=True)
    item = hide_flow.lock_lot(conn(), user, lot_id)
    return {"ok": True, "item": item}


@app.get("/api/vats")
def api_vats(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "items": hide_flow.list_vats(conn())}


@app.get("/api/pools")
def api_pools(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "items": hide_flow.list_pools(conn())}


@app.get("/api/pools/reconcile")
def api_pools_reconcile(
    authorization: str | None = Header(None), x_token: str | None = Header(None)
):
    """池账页对账：鼓次外键≠本池主键的错挂显式标红，不刷合法假绿。"""
    _user(authorization, x_token)
    return {"ok": True, "items": hide_flow.pool_reconcile(conn())}


@app.post("/api/pools")
def api_pool_open(
    body: PoolOpenBody,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    user = _user(authorization, x_token, write=True)
    item = hide_flow.open_pool(
        conn(),
        user,
        entry_code=body.entry_code,
        lot_id=body.lot_id,
        vat_id=body.vat_id,
        soak_hours=body.soak_hours,
        note=body.note,
    )
    return {"ok": True, "item": item}


@app.get("/api/pools/{pool_id}")
def api_pool_detail(pool_id: int, authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, **hide_flow.pool_detail(conn(), pool_id)}


@app.post("/api/pools/{pool_id}/release")
def api_pool_release(pool_id: int, authorization: str | None = Header(None), x_token: str | None = Header(None)):
    user = _user(authorization, x_token, write=True)
    item = hide_flow.release_pool(conn(), user, pool_id)
    return {"ok": True, "item": item}


@app.get("/api/pickle/runs")
def api_pickle_runs(
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
    pool_id: int | None = None,
):
    _user(authorization, x_token)
    return {"ok": True, "items": pickle_flow.list_runs(conn(), pool_id)}


@app.post("/api/pickle/runs")
def api_pickle_open(
    body: PickleOpenBody,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    user = _user(authorization, x_token, write=True)
    item = pickle_flow.open_run(
        conn(), user, run_code=body.run_code, pool_id=body.pool_id, target_ph=body.target_ph
    )
    return {"ok": True, "item": item}


@app.post("/api/pickle/runs/{run_id}/readings")
def api_pickle_reading(
    run_id: int,
    body: PickleReadingBody,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    user = _user(authorization, x_token, write=True)
    item = pickle_flow.add_reading(
        conn(),
        user,
        run_id=run_id,
        ph_value=body.ph_value,
        acid_pct=body.acid_pct,
        source=body.source,
    )
    return {"ok": True, "item": item}


@app.get("/api/pickle/runs/{run_id}/readings")
def api_pickle_readings_list(run_id: int, authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "items": pickle_flow.list_readings(conn(), run_id)}


@app.post("/api/pickle/runs/{run_id}/close")
def api_pickle_close(run_id: int, authorization: str | None = Header(None), x_token: str | None = Header(None)):
    user = _user(authorization, x_token, write=True)
    item = pickle_flow.close_run(conn(), user, run_id)
    return {"ok": True, "item": item}


@app.get("/api/liquor/recipes")
def api_recipes(
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
    sealed: bool | None = None,
):
    _user(authorization, x_token)
    return {"ok": True, "items": liquor_seal_flow.list_recipes(conn(), sealed)}


@app.post("/api/liquor/recipes")
def api_recipe_create(
    body: RecipeBody,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    user = _user(authorization, x_token, write=True)
    item = liquor_seal_flow.create_recipe(conn(), user, **body.model_dump())
    return {"ok": True, "item": item}


@app.post("/api/liquor/recipes/{recipe_id}/seal")
def api_recipe_seal(
    recipe_id: int,
    body: SealBody,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    user = _user(authorization, x_token, write=True)
    data = liquor_seal_flow.seal_recipe(
        conn(), user, recipe_id=recipe_id, event_code=body.event_code, memo=body.memo
    )
    return {"ok": True, **data}


@app.get("/api/liquor/seals")
def api_seals(authorization: str | None = Header(None), x_token: str | None = Header(None), recipe_id: int | None = None):
    _user(authorization, x_token)
    return {"ok": True, "items": liquor_seal_flow.list_seal_events(conn(), recipe_id)}


@app.get("/api/tan/batches")
def api_batches(authorization: str | None = Header(None), x_token: str | None = Header(None), vat_id: int | None = None):
    _user(authorization, x_token)
    return {"ok": True, "items": tan_batch_flow.list_batches(conn(), vat_id)}


@app.post("/api/tan/batches")
def api_batch_open(
    body: BatchOpenBody,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    user = _user(authorization, x_token, write=True)
    item = tan_batch_flow.open_batch(conn(), user, **body.model_dump())
    return {"ok": True, "item": item}


@app.post("/api/tan/batches/{batch_id}/close")
def api_batch_close(
    batch_id: int,
    body: BatchCloseBody,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    user = _user(authorization, x_token, write=True)
    item = tan_batch_flow.close_batch(conn(), user, batch_id=batch_id, mode=body.mode)
    return {"ok": True, "item": item}


@app.get("/api/tan/batches/{batch_id}")
def api_batch_detail(batch_id: int, authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, **tan_batch_flow.batch_detail(conn(), batch_id)}


@app.get("/api/gauge/sessions")
def api_gauge_list(authorization: str | None = Header(None), x_token: str | None = Header(None), batch_id: int | None = None):
    _user(authorization, x_token)
    return {"ok": True, "items": gauge_flow.list_sessions(conn(), batch_id)}


@app.post("/api/gauge/sessions")
def api_gauge_record(
    body: GaugeBody,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    user = _user(authorization, x_token, write=True)
    item = gauge_flow.record_gauge(conn(), user, **body.model_dump())
    return {"ok": True, "item": item}


@app.get("/api/bins")
def api_bins(authorization: str | None = Header(None), x_token: str | None = Header(None), status: str | None = None):
    _user(authorization, x_token)
    return {"ok": True, "items": bin_flow.list_bins(conn(), status)}


@app.post("/api/bins/{bin_id}/assign")
def api_bin_assign(
    bin_id: int,
    body: BinAssignBody,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    user = _user(authorization, x_token, write=True)
    item = bin_flow.assign_bin(conn(), user, bin_id=bin_id, batch_id=body.batch_id, area_m2=body.area_m2)
    return {"ok": True, "item": item}


@app.get("/api/bins/{bin_id}")
def api_bin_detail(bin_id: int, authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, **bin_flow.bin_detail(conn(), bin_id)}


@app.get("/api/cut/orders")
def api_cut_orders(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "items": cut_ship_flow.list_orders(conn())}


@app.post("/api/cut/orders")
def api_cut_create(
    body: CutOrderBody,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    user = _user(authorization, x_token, write=True)
    item = cut_ship_flow.create_order(conn(), user, **body.model_dump())
    return {"ok": True, "item": item}


@app.post("/api/cut/orders/{order_id}/ship")
def api_cut_ship(order_id: int, authorization: str | None = Header(None), x_token: str | None = Header(None)):
    user = _user(authorization, x_token, write=True)
    item = cut_ship_flow.ship_order(conn(), user, order_id)
    return {"ok": True, "item": item}


@app.get("/api/hides/lots/{lot_id}/ledger")
def api_ledger(lot_id: int, authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "items": cut_ship_flow.ledger_for_lot(conn(), lot_id)}


@app.get("/api/stubs/ph")
def api_ph_stub(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "meta": ph_stub.meta(), "live": ph_stub.probe_live()}


@app.get("/api/stubs/bath-temp")
def api_temp_stub(authorization: str | None = Header(None), x_token: str | None = Header(None), vat_code: str = ""):
    _user(authorization, x_token)
    return {
        "ok": True,
        "meta": bath_temp_stub.meta(),
        "live": bath_temp_stub.read_vat_temp(vat_code),
        "channels": bath_temp_stub.list_channels(),
    }


@app.get("/api/mutex/locks")
def api_locks(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "items": mutex.list_locks(conn())}


@app.get("/api/handbook")
def api_handbook(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "data": domain_ref.handbook(), "glossary": domain_ref.glossary()[:30]}


@app.get("/")
def index_page():
    p = FRONTEND / "index.html"
    return FileResponse(p)


if FRONTEND.is_dir():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND)), name="assets")