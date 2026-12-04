import pytest
from fastapi.testclient import TestClient

from sentinel import simulate
from sentinel.models import AlertKind, Detection, POSEvent, ReviewStatus
from sentinel.rules import RuleEngine
from sentinel.savings import SavingsInputs, project
from sentinel.tracker import IoUTracker
from sentinel.watchlist import Watchlist
from sentinel.zones import Zone, rect


def det(cls, x, y, w=40, h=40, cam="c1", ts=0.0):
    return Detection(cam, cls, (x - w / 2, y - h / 2, x + w / 2, y + h / 2), 0.9, ts)


# ---------------------------------------------------------------- zonas / tracker
def test_zone_contains_and_validation():
    z = Zone("tri", "shelf", [(0, 0), (10, 0), (0, 10)])
    assert z.contains(2, 2) and not z.contains(9, 9)
    with pytest.raises(ValueError):
        Zone("x", "desconocida", [(0, 0), (1, 0), (0, 1)])


def test_tracker_keeps_identity_for_fast_objects():
    tr = IoUTracker()
    ids = set()
    for i in range(10):              # 45 px por cuadro: sin solape IoU
        active, _ = tr.update([det("product", 100 + 45 * i, 100)], float(i))
        ids.add(active[0].track_id)
    assert len(ids) == 1


def test_tracker_finishes_lost_tracks():
    tr = IoUTracker(max_missed=2)
    tr.update([det("person", 50, 50)], 0)
    finished = []
    for t in range(1, 5):
        finished += tr.update([], t)[1]
    assert len(finished) == 1


# ---------------------------------------------------------------- simulación completa
@pytest.fixture(scope="module")
def sim():
    return simulate.run(auto_review=False)


def kinds(out):
    return [a["kind"] for a in out["alertas"]]


def test_simulation_detects_every_scripted_incident(sim):
    k = kinds(sim)
    assert k.count(AlertKind.CONCEALMENT.value) == 2
    assert k.count(AlertKind.SCO_NON_SCAN.value) == 1
    assert k.count(AlertKind.SCO_SCAN_AVOIDANCE.value) == 1
    assert k.count(AlertKind.EXIT_WITHOUT_PAY.value) == 1
    assert k.count(AlertKind.LOITERING.value) == 1
    assert k.count(AlertKind.QUEUE.value) == 1


def test_no_false_positive_for_honest_shoppers(sim):
    # Cliente honesto (t≈11-15 s), el que devuelve al anaquel (t≈47-55 s) y autopago honesto (t<45 s)
    early = [a for a in sim["alertas"] if a["ts"] - simulate.T0 < 60]
    assert early == []


def test_non_scan_counts_missing_items(sim):
    a = next(a for a in sim["alertas"] if a["kind"] == AlertKind.SCO_NON_SCAN.value)
    assert "2 sin escanear" in a["message"]


def test_ops_metrics_per_lane(sim):
    lanes = sim["operacion"]["cajas"]
    assert {"CAJA-1", "CAJA-2", "SCO-1"} <= set(lanes)
    assert lanes["CAJA-1"]["seg_por_articulo"] < lanes["CAJA-2"]["seg_por_articulo"]
    assert sim["operacion"]["cobertura_puestos"]["Asistente SCO-1"] < 100


def test_engine_state_is_isolated_per_camera():
    zones = {"a": [rect("s", "shelf", 0, 0, 500, 500)], "b": [rect("s", "shelf", 0, 0, 500, 500)]}
    eng = RuleEngine(zones)
    ta, tb = IoUTracker(), IoUTracker()
    # cámara a: producto en mano; cámara b: producto suelto con el mismo track_id
    a_act, _ = ta.update([det("person", 100, 100, 90, 200, "a"), det("product", 100, 100, cam="a")], 0)
    eng.process("a", a_act, [], 0)
    b_act, _ = tb.update([det("person", 400, 100, 90, 200, "b"), det("product", 100, 300, cam="b")], 0)
    eng.process("b", b_act, [], 0)
    b_prod = next(t for t in b_act if t.cls == "product")
    assert eng.process("b", [], [b_prod], 1) == []


# ---------------------------------------------------------------- POS
def test_pos_reconcile_ok_when_scans_match():
    eng = RuleEngine({})
    eng.on_pos(POSEvent("SCO-9", 0, "open"))
    eng.lanes["SCO-9"].passes += [1, 2]
    eng.on_pos(POSEvent("SCO-9", 1, "scan", price=3))
    eng.on_pos(POSEvent("SCO-9", 2, "scan", price=3))
    assert eng.on_pos(POSEvent("SCO-9", 3, "pay")) == []


def test_pos_void_counts_as_missing():
    eng = RuleEngine({})
    eng.on_pos(POSEvent("SCO-9", 0, "open"))
    eng.lanes["SCO-9"].passes += [1, 2]
    eng.on_pos(POSEvent("SCO-9", 1, "scan", price=5))
    eng.on_pos(POSEvent("SCO-9", 2, "scan", price=5))
    eng.on_pos(POSEvent("SCO-9", 2.5, "void"))
    out = eng.on_pos(POSEvent("SCO-9", 3, "pay"))
    assert len(out) == 1 and out[0].estimated_value == 5


# ---------------------------------------------------------------- ahorro
def test_savings_projection_math():
    p = project(SavingsInputs(monthly_sales=100_000, shrink_rate=0.02, theft_share=0.5,
                              expected_reduction=0.5, monthly_cost=250))
    assert p["perdida_mensual_por_robo"] == 1000
    assert p["ahorro_mensual_estimado"] == 500
    assert p["beneficio_neto_mensual"] == 250
    assert p["roi_pct"] == 100.0


# ---------------------------------------------------------------- lista de revisión
def test_watchlist_disabled_by_default_and_requires_incident():
    wl = Watchlist()
    with pytest.raises(PermissionError):
        wl.enroll([1, 0], "DEN-1", "art. X", "jefe")
    wl.enabled = True
    with pytest.raises(ValueError):
        wl.enroll([1, 0], "", "art. X", "jefe")
    wl.enroll([1, 0, 0], "DEN-2026-001", "Denuncia formal", "jefe")
    alert = wl.match([0.98, 0.1, 0], "cam", 0)
    assert alert and alert.kind == AlertKind.WATCHLIST_REVIEW and "verificación humana" in alert.message
    assert wl.match([0, 1, 0], "cam", 0) is None
    assert [e["accion"] for e in wl.audit] == ["inscripcion", "coincidencia"]


def test_watchlist_retention_purge():
    wl = Watchlist(enabled=True, retention_days=1)
    wl.enroll([1, 0], "DEN-3", "Denuncia", "jefe")
    import time
    assert wl.purge_expired(time.time() + 2 * 86400) == 1


# ---------------------------------------------------------------- API
def test_api_demo_review_and_savings():
    from sentinel.api import app
    c = TestClient(app)
    assert c.get("/health").json()["ok"]
    assert c.post("/demo/run?auto_review=false").status_code == 200
    alerts = c.get("/alerts").json()
    loss = next(a for a in alerts if a["kind"] == "autopago_no_escaneado")
    r = c.post(f"/alerts/{loss['id']}/review", json={"status": "confirmada", "reviewer": "qa", "recovered_value": 14})
    assert r.json()["status"] == "confirmada"
    s = c.get("/savings").json()
    assert s["real"]["recuperado"] == 14 and s["real"]["confirmadas"] == 1
    assert c.get("/metrics/ops").json()["cajas"]
    assert c.post("/pos/events", json={"lane": "X", "ts": 1, "type": "bogus"}).status_code == 422
    assert c.get("/").status_code == 200


# ---------------------------------------------------------------- login de la app
def test_password_hash_roundtrip_and_rejects_wrong():
    from sentinel.auth import hash_password, verify_password
    h = hash_password("clave-segura-123", iterations=1000)
    assert h.startswith("pbkdf2_sha256$1000$")
    assert verify_password("clave-segura-123", h)
    assert not verify_password("otra", h)
    assert not verify_password("x", "basura")


def test_token_signature_and_expiry():
    from sentinel.auth import User, UserStore
    st = UserStore(secret=b"s" * 32)
    tok, exp = st.issue(User("a@b.com", "Ana", "operador"), now=1000)
    assert st.verify(tok, now=1001)["email"] == "a@b.com"
    assert st.verify(tok, now=exp + 1) is None
    payload, sig = tok.split(".")
    assert st.verify(payload + "." + sig[:-2] + "AA", now=1001) is None


def test_lockout_after_failed_attempts():
    from sentinel.auth import MAX_FAILS, UserStore, hash_password
    st = UserStore.from_config([{"email": "Ana@Tienda.com", "name": "Ana", "role": "supervisor",
                                 "password_hash": hash_password("clave-segura-123", iterations=1000)}])
    for _ in range(MAX_FAILS):
        assert st.authenticate("ana@tienda.com", "mala") is None
    assert st.locked_for("ana@tienda.com") > 0


def test_api_login_flow_demo():
    from fastapi.testclient import TestClient
    from sentinel import api
    from sentinel.auth import DEMO_EMAIL, DEMO_PASSWORD
    c = TestClient(api.app)
    assert c.post("/auth/login", json={"email": DEMO_EMAIL, "password": "x"}).status_code == 401
    r = c.post("/auth/login", json={"email": DEMO_EMAIL.upper(), "password": DEMO_PASSWORD})
    assert r.status_code == 200 and r.json()["demo"] is True
    tok = r.json()["token"]
    me = c.get("/auth/me", headers={"Authorization": f"Bearer {tok}"})
    assert me.json()["user"]["email"] == DEMO_EMAIL
    assert c.get("/alerts", headers={"Authorization": "Bearer roto.token"}).status_code == 401


def test_api_requires_session_when_users_configured(monkeypatch):
    from fastapi.testclient import TestClient
    from sentinel import api
    from sentinel.auth import UserStore, hash_password
    store = UserStore.from_config([{"email": "jefe@tienda.com", "name": "Jefe", "role": "admin",
                                    "password_hash": hash_password("clave-segura-123", iterations=1000)}])
    monkeypatch.setattr(api.state, "users", store)
    c = TestClient(api.app)
    assert c.get("/alerts").status_code == 401
    r = c.post("/auth/login", json={"email": "jefe@tienda.com", "password": "clave-segura-123"})
    assert r.status_code == 200 and r.json()["user"]["role"] == "admin"
    ok = c.get("/alerts", headers={"Authorization": f"Bearer {r.json()['token']}"})
    assert ok.status_code == 200
