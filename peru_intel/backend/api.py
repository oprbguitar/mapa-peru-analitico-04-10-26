"""API v1 — contratos estables (solo lectura salvo /settings y /ai/ask).

Route 360 (u otro sistema) podrá consultar /api/v1/intel/*; este sistema nunca escribe en Route 360.
Cada respuesta con cifras incluye `provenance` (quién lo publicó, período, nivel, transformación, descarga).
"""
from __future__ import annotations

import json
import threading
import time

from .. import config
from ..ai import agents, router
from ..analytics import connectivity, context, crime, forecast, index, observatory, patterns, routes
from ..ai import gateway, voice
from ..map import geocode
from ..storage import warehouse
from ..climate import enso, enso_events
from ..vision import cameras as vcams
from ..vision import device as vdev
from ..vision import discovery as vdisc
from ..vision import events as vevents
from ..vision import live as vlive
from ..live import adsb, celestrak, eonet, firms, seismic, telecom, waterways, weather
from ..live import ais as ais_live
from ..live.traffic import PROVIDER as TRAFFIC
from ..live.worker import WORKERS, all_status
from ..map import basemaps, territory
from ..weather import combine as wx_combine
from ..weather import overlays as wx_overlays
from ..weather import providers as wx_providers
from ..map.ruc360_adapter import ADAPTER
from ..sources import registry
from .. import simulation
from ..simulation import accessibility as sim_access
from ..simulation import queue as sim_queue
from ..simulation import operations as sim_ops
from ..simulation import scenarios as sim_scen
from .. import activities, connections, jev, municipal, notify, reports, users
from ..simulation import runs as sim_runs

simulation.apply_public_limits()   # en línea: techos ligeros para no degradar el visor
from ..storage import sqlite_store


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def _one(q: dict, k: str, default=None):
    v = q.get(k)
    return (v[0] if isinstance(v, list) else v) if v else default


def _int(q, k, default=None):
    v = _one(q, k)
    try:
        return int(v) if v not in (None, "") else default
    except ValueError:
        raise ApiError(400, f"{k} debe ser entero")


def _live(name: str) -> dict:
    w = WORKERS[name]
    snap = w.demand()
    meta = registry.provenance(w.source_id)
    return snap | {"provenance": meta}


# ── rutas GET ───────────────────────────────────────────────────────────────
def route_get(path: str, q: dict):
    parts = [p for p in path.split("/") if p]
    # /api/v1/...
    if parts[:2] != ["api", "v1"]:
        raise ApiError(404, "ruta no encontrada")
    p = parts[2:]
    if p == ["health"]:
        return {"ok": True, "app": "Mapa Perú Analítico", "time": time.time(), "version": __import__("peru_intel").__version__}
    if p == ["meta", "sources"]:
        registry.sync()
        return {"sources": registry.all_sources(), "kinds": KINDS}
    if p == ["meta", "status"]:
        _technical_notices()
        return {"live": all_status(), "ai": router.status(), "traffic": {"configured": TRAFFIC.configured()},
                "layers": ADAPTER.get_available_layers(), "data": _data_status()}
    if p == ["meta", "settings"]:
        return _settings_public()
    if p == ["meta", "models"]:
        from ..ai import model_keys
        return model_keys.public()
    if p[:2] == ["local", "people"] or p == ["local", "street"]:
        from ..local import people_local
        if p == ["local", "people", "status"]:
            return people_local.status() | {"local": simulation.is_local()}
        _local_only()
        try:
            if p == ["local", "street"]:
                return people_local.streets_near(float(_one(q, "lat")), float(_one(q, "lon")), float(_one(q, "r", 250) or 250))
            if p == ["local", "people", "ruc10"]:
                from ..analytics import companies
                return companies.naturals_in_district(_one(q, "dep") or "", _one(q, "prov") or "", _one(q, "dist") or "", _int(q, "limit", 150))
            if p == ["local", "people", "district"]:
                return people_local.district_stats(_one(q, "ubigeo") or "")
        except PermissionError as e:
            raise ApiError(403, str(e))
        except (TypeError, ValueError) as e:
            raise ApiError(400, str(e))
        raise ApiError(404, "ruta no encontrada")
    if p[:2] == ["intel", "ops"] and len(p) == 3:
        from ..simulation import joint_ops
        if p[2] == "catalog":
            return joint_ops.catalog()
        if p[2] == "target":
            from ..simulation import sim_target
            try:
                return sim_target.target(float(_one(q, "lat")), float(_one(q, "lon")), (_one(q, "salt") or "")[:40])
            except (TypeError, ValueError) as e:
                raise ApiError(400, f"lat y lon numéricos dentro del Perú: {e}")
        cats = [c for c in (_one(q, "cat") or "").split(",") if c] or None
        try:
            if p[2] == "facilities":
                return joint_ops.facilities(_bbox_values(q) if _one(q, "bbox") else None, cats, _int(q, "limit", 4000))
            if p[2] == "nearest":
                return joint_ops.nearest(float(_one(q, "lat")), float(_one(q, "lon")), cats, _int(q, "n", 3),
                                         float(_one(q, "max_km", 400) or 400))
        except (TypeError, ValueError) as e:
            raise ApiError(400, f"lat y lon numéricos: {e}")
    if p[:2] == ["intel", "coverage"] and len(p) == 3:
        from ..analytics import coverage
        try:
            if p[2] == "comisaria":
                return coverage.comisaria(_one(q, "id", ""), float(_one(q, "max_km", 25) or 25))
            if p[2] == "nearest":
                return coverage.nearest(_one(q, "lat"), _one(q, "lon"), _int(q, "n", 3), _one(q, "speed"), _one(q, "circuity"),
                                        _one(q, "territorial") == "1")
            if p[2] == "radar":
                return coverage.radar(_bbox_values(q))
        except (coverage.CoverageError, TypeError, ValueError) as e:
            raise ApiError(400, str(e))
    if len(p) == 4 and p[:3] == ["intel", "weather", "gibs-range"]:
        from ..weather import overlays as _ov
        r = _ov.gibs_ranges(p[3])
        if r is None:
            raise ApiError(404, "capa no disponible")
        return r
    if len(p) == 4 and p[:3] == ["intel", "weather", "colormap"]:
        from ..weather import overlays as _ov
        cm = _ov.colormap(p[3])
        if not cm:
            raise ApiError(404, "paleta no disponible")
        return cm
    if p[:1] in (["imagery"], ["flights"], ["street"]):
        return _territorial_get(p, q)
    if p[:1] == ["sim"]:
        return _sim_get(p[1:], q)
    if p == ["jev", "contract"]:
        return jev.contract()
    if p == ["notifications"]:
        me = users.require("notifications")
        return notify.listing(user=me["id"], audiences=users.audiences(me), kind=_one(q, "type"), limit=_int(q, "limit", 50))
    if p == ["auth", "me"]:
        me = users.current.get()
        local = simulation.is_local()
        return {"enabled": local and users.enabled(), "user": users.public(me) if local else None, "roles": users.ROLES,
                "perms": sorted(users.PERMS.get(me["role"], ())) if me else [], "local": local}
    if p == ["users"]:
        _local_only()
        return {"users": users.listing(), "roles": users.ROLES}
    if p[:1] == ["reports"]:
        _sim_local()
        try:
            if len(p) == 3 and p[1] == "run":
                return reports.run_report(p[2])
            if len(p) == 3 and p[1] == "scenario":
                return reports.scenario_report(p[2])
            if p == ["reports", "compare"]:
                return reports.compare_report([x for x in (_one(q, "ids") or "").split(",") if x])
        except ValueError as e:
            raise ApiError(404, str(e))
        raise ApiError(404, "ruta no encontrada")
    if p == ["municipal"]:
        if not simulation.is_local():
            return {"configured": False}
        return municipal.get_config()
    if p[:1] == ["municipal"] and p[1:] in (["profile"], ["kit"]):
        _local_only()
        ub = _one(q, "ubigeo") or municipal.get_config().get("ubigeo") or ""
        try:
            crime_data = route_get(f"/api/v1/intel/regions/{ub}/crime", {}) if ub else None
        except ApiError:
            crime_data = None
        try:
            return municipal.profile(ub, crime_data) if p[1] == "profile" else municipal.kit(crime_data)
        except municipal.MunicipalError as e:
            raise ApiError(400, str(e))
    if p == ["admin", "connections"]:
        _local_only()
        users.require("admin")
        return connections.cards()
    if p == ["users", "directory"]:
        _local_only()
        return {"users": [users.public(users.PERSONAL)] if not users.enabled() else users.directory()}
    if p == ["activities"]:
        _local_only()
        return {"items": activities.listing(), "states": activities.STATES}
    if p == ["intel", "weather", "clouds"]:
        from ..weather import clouds
        return _provider_call(clouds.manifest)
    if p and p[:2] == ["intel", "peru360"] or p[:2] == ["intel", "overlays"] or p[:2] == ["intel", "companies"] or \
            p[:2] == ["intel", "buildings"]:
        return _peru360_get(p, q)
    if p == ["map", "base"]:
        return ADAPTER.load_base_map()
    if p[:2] == ["map", "resolve"]:
        lat, lon = float(_one(q, "lat")), float(_one(q, "lon"))
        return ADAPTER.resolve_coordinates(lat, lon) or {"found": False}
    if p == ["map", "basemaps"]:
        return {"layers": basemaps.catalog(), "provenance": registry.provenance("esri_imagery", "eox_sentinel", "opentopomap",
                                                                               "terrain_tiles", "ign_carta")}
    if p[:2] == ["map", "search"]:
        return {"results": ADAPTER.resolve_ubigeo(_one(q, "q", ""))}
    if p[:2] == ["map", "geocode"]:
        return {"results": geocode.geocode(_one(q, "q", "")), "provenance": registry.provenance("limites_inei", "nominatim")}
    if p == ["admin", "engineering", "ai"]:
        return gateway.public_view()
    if p == ["admin", "engineering", "ai", "ollama"]:
        prov = gateway.provider(_one(q, "id", "ollama-local"))
        return gateway.ollama_state(prov) if prov else {"running": False}
    if p == ["ai", "voice", "tools"]:
        return {"tools": voice.tools_openai(), "examples": ["Ubica El Agustino y infórmame", "Enciende las comisarías",
                                                            "Muéstrame denuncias de hurto del año 2024", "Abre el módulo de El Niño",
                                                            "Traza una ruta de Miraflores a Chosica", "Reproduce la historia del Niño de 1998",
                                                            "Vista amplia"]}
    if p[:1] != ["intel"]:
        raise ApiError(404, "ruta no encontrada")
    p = p[1:]
    if p == ["crime", "families"]:
        return {"families": crime.FAMILIES, "sidpol": crime.sidpol_extent(), "indicators": _indicator_list()}
    if p == ["crime", "choropleth"]:
        ds = _one(q, "dataset", "sidpol")
        level = _one(q, "level", "departamento")
        if ds == "sidpol":
            return crime.sidpol_choropleth(level, _int(q, "year"), _one(q, "months"), _one(q, "modalidad"),
                                          _int(q, "compare"))
        if ds == "indicador":
            return crime.indicator_choropleth(_int(q, "code", 10), level, _int(q, "year"))
        if ds == "mpfn":
            return crime.mpfn_choropleth(_int(q, "year"), _one(q, "tid") == "1", _one(q, "generico"))
        if ds == "devida":
            return crime.devida_choropleth(_one(q, "indicador", "coca_ha"), _int(q, "year"))
        if ds == "indice":
            return _index_choropleth()
        raise ApiError(400, "dataset desconocido")
    if len(p) == 3 and p[0] == "regions" and p[2] == "crime":
        return crime.region_profile(p[1], _int(q, "year"), _one(q, "months")) | {"index": index.for_region(p[1]) if len(p[1]) == 2 else None}
    if len(p) == 3 and p[0] == "regions" and p[2] == "forecast":
        return forecast.forecast(p[1] if p[1] != "PE" else None, _one(q, "modalidad"))
    if p == ["index"]:
        return index.compute()
    if p == ["history"]:
        return {"series": crime.monthly_series(_one(q, "ubigeo"), _one(q, "modalidad")),
                "provenance": registry.provenance("mininter_sidpol")}
    if p == ["context"]:
        try:
            return context.point(float(_one(q, "lat")), float(_one(q, "lon")), _one(q, "online", "1") == "1")
        except (TypeError, ValueError) as e:
            raise ApiError(400, f"lat y lon numéricos: {e}")
    if p == ["context", "media"]:
        return context.media(str(_one(q, "q", ""))[:80])
    if p[:1] == ["patterns"]:
        return _patterns(p[1:], q)
    if p == ["routes"]:
        def end(k: str, txt: str):
            if _one(q, f"{k}lat"):
                return {"lat": float(_one(q, f"{k}lat")), "lon": float(_one(q, f"{k}lon")), "name": _one(q, f"{k}name")}
            if not _one(q, txt):
                raise ValueError("falta origen o destino")
            return _one(q, txt)
        try:
            return routes.plan(end("a", "from"), end("b", "to"))
        except ValueError as e:
            raise ApiError(400, str(e))
    if p == ["layers", "services"]:
        return _bbox_layer("servicios", q, "cat, nombre, lat, lon, detalle, fuente, kind", "renipress", "osm_servicios", limit=4000)
    if p == ["layers", "emergencies"]:
        return _emergency_layer(q)
    if p == ["layers", "roads"]:
        if not warehouse.has("mtc_vias"):
            return {"available": False, "reason": "python -m peru_intel ingest emergencias --dir <carpeta>"}
        rows = warehouse.query("SELECT id, fecha, evento, fenomeno, ruta, tramo, sector, estado, hechos, lat, lon FROM mtc_vias ORDER BY fecha DESC")
        return {"available": True, "items": [r | {"fecha": str(r["fecha"])} for r in rows], "provenance": registry.provenance("mtc_emergencias_viales")}
    if p == ["layers", "mobile-coverage"]:
        try:
            bounds = _bbox_values(q)
            return connectivity.coverage(_one(q, "operator", "all"), _one(q, "technology", "4g"),
                                         _one(q, "scope", "cg"), bounds, status=_one(q, "status", "covered"))
        except ValueError as e:
            raise ApiError(400, str(e))
    if p == ["layers", "radios"]:
        from ..live import feeds
        return feeds.radios()
    if p == ["layers", "launches"]:
        from ..live import feeds
        return feeds.launches()
    if p == ["layers", "waterways"]:
        try:
            return waterways.within_view(_bbox_values(q))
        except ValueError as e:
            raise ApiError(400, str(e))
    if p == ["layers", "telecom"]:
        try:
            return telecom.within_view(_bbox_values(q), [c for c in (_one(q, "cat") or "").split(",") if c])
        except ValueError as e:
            raise ApiError(400, str(e))
    if len(p) == 2 and p[0] == "observatory":
        try:
            return observatory.observatory(p[1], _one(q, "modalidad"))
        except ValueError as e:
            raise ApiError(400, str(e))
    if p == ["institutions"]:
        return _institutions(_one(q, "cat"), _one(q, "ubigeo"))
    if p == ["enso"]:
        return enso.overview()
    if p[:2] == ["enso", "compare"] and len(p) == 3:
        try:
            return enso_events.compare(p[2])
        except ValueError as e:
            raise ApiError(404, str(e))
    if p[:2] == ["enso", "events"] and len(p) == 3:
        try:
            return enso_events.period_events(p[2])
        except ValueError as e:
            raise ApiError(404, str(e))
    if p == ["ocean"]:
        return _live("ocean") | {"provenance": registry.provenance("openmeteo_marine", "noaa_cpc_semanal")}
    if p == ["weather", "grid"]:
        return _live("wxgrid") | {"provenance": registry.provenance("openmeteo")}
    if p[:1] == ["vision"]:
        return _vision_get(p[1:], q)
    if p == ["flights"]:
        return _live("flights") | {"provenance": registry.provenance("adsb_lol", "airplanes_live", "adsb_fi")}
    if len(p) == 2 and p[0] == "flights":
        return {"details": adsb.details(_one(q, "callsign", ""), p[1]), "track": adsb.track(p[1])}
    if p == ["vessels"]:
        return _live("vessels")
    if p == ["ports"]:
        return _static("puertos.json", "apn_wpi_puertos") | {"vessels": _port_vessels()}
    if p == ["datacenters"]:
        return _static("datacenters.json", "osm_datacenters")
    if p == ["satellites"]:
        g = _one(q, "group", "stations")
        try:
            return celestrak.group(g) | {"groups": celestrak.GROUPS, "provenance": registry.provenance("celestrak")}
        except ValueError as e:
            raise ApiError(400, str(e))
    if p == ["seismic"]:
        return _live("seismic") | {"provenance": registry.provenance("igp_sismos", "usgs_sismos")}
    if p == ["eonet"]:
        return _live("eonet")
    if p == ["fires"]:
        return _live("fires")
    if p == ["weather"]:
        models = _live("weather_models")
        obs = _live("weather_obs")
        return {"observed": obs, "models": models,
                "provenance": registry.provenance("senamhi_estaciones", "modelo_gfs", "modelo_ecmwf")}
    if p == ["weather", "point"]:
        try:
            lat, lon = float(_one(q, "lat")), float(_one(q, "lon"))
        except (TypeError, ValueError):
            raise ApiError(400, "lat y lon numéricos")
        prov = [x for x in (_one(q, "providers") or "").split(",") if x] or None
        try:
            return wx_combine.point(lat, lon, prov)
        except ValueError as e:
            raise ApiError(400, str(e))
    if p == ["weather", "providers"]:
        return {"providers": [wx_providers.PROVIDERS[i].describe() for i in wx_providers.PROVIDERS],
                "order": wx_combine.order(), "quota": wx_combine.quota_status()}
    if p == ["weather", "layers"]:
        return wx_overlays.catalog() | {"provenance": registry.provenance("nasa_gibs", "senamhi_idesep")}
    if p == ["traffic"]:
        return {"configured": TRAFFIC.configured(), "provider": TRAFFIC.name, "tiles": "/api/v1/intel/traffic/tiles/{z}/{x}/{y}.png",
                "legend": [["fluido", ">= 85 % de la velocidad libre"], ["medio", "65–85 %"], ["lento", "40–65 %"], ["congestionado", "< 40 %"]],
                "provenance": registry.provenance("tomtom_traffic")}
    if p == ["traffic", "point"]:
        try:
            return TRAFFIC.point(float(_one(q, "lat")), float(_one(q, "lon")))
        except RuntimeError as e:
            raise ApiError(409, str(e))
    if p == ["events"]:
        return {"live": all_status(), "alerts": [dict(r) for r in sqlite_store.connect().execute(
            "SELECT * FROM alerts ORDER BY id DESC LIMIT 100")]}
    if p == ["ai", "status"]:
        return router.status()
    raise ApiError(404, "ruta no encontrada")


def route_post(path: str, body: dict):
    p = [x for x in path.split("/") if x][2:]
    if p == ["intel", "ops", "plan"]:
        from ..simulation import joint_ops
        try:
            return joint_ops.plan(body)
        except joint_ops.PlanError as e:
            raise ApiError(400, str(e))
    if p == ["intel", "ai", "ask"]:
        ub = str(body.get("ubigeo") or "")
        if len(ub) not in (2, 4, 6) or not ub.isdigit():
            raise ApiError(400, "ubigeo inválido")
        return agents.ask(ub, str(body.get("question") or "")[:500])
    if p[:3] == ["admin", "engineering", "ai"] and len(p) == 4:
        users.require("admin")
        try:
            return gateway.admin(p[3], body)
        except gateway.GatewayError as e:
            raise ApiError(403 if e.code == "TOOL_DENIED" else 409 if e.code in ("RESOURCE_DENIED", "BUDGET_DENIED") else 400,
                           f"{e.code}: {e}")
    if p == ["ai", "voice", "command"]:
        try:
            return voice.command(str(body.get("text") or ""), body.get("context") if isinstance(body.get("context"), dict) else None)
        except gateway.GatewayError as e:
            raise ApiError(400, f"{e.code}: {e}")
    if p == ["ai", "voice", "realtime"]:
        try:
            return voice.realtime_session()
        except gateway.GatewayError as e:
            raise ApiError(409, f"{e.code}: {e}")
    if p == ["ai", "voice", "realtime", "settle"]:
        return voice.realtime_settle(str(body.get("reservation") or ""), body.get("usage") or {})
    if p == ["ai", "voice", "route"]:
        out = {}
        for f in ("voz_stt", "voz_tts", "voz_realtime", "voz_comandos"):
            try:
                r = gateway.route(f, estimate_usd=0)
                gateway.settle(r["reservation"], r["provider"], state="CANCELLED", note="consulta de ruta")
                out[f] = {"provider": r["provider"]["id"], "name": r["provider"]["name"], "adapter": r["provider"]["adapter"],
                          "mode": r["effective_mode"], "voice": r["provider"].get("voice")}
            except gateway.GatewayError as e:
                out[f] = {"error": e.as_dict()}
        return out
    if p == ["intel", "ai", "explain"]:
        return _explain(body)
    if p == ["intel", "ai", "enso"]:
        return agents.ask_enso(str(body.get("question") or "")[:500])
    if p[:2] == ["intel", "vision"]:
        return _vision_post(p[2:], body)
    if p == ["sim", "accessibility", "run"]:
        _sim_local()
        try:
            return _sim_run(sim_runs.run_accessibility, body)
        except sim_access.SimError as e:
            raise ApiError(400, str(e))
    if p == ["sim", "agents", "run"]:
        _sim_local()
        try:
            return _sim_run(sim_runs.run_agents, body)
        except sim_access.SimError as e:
            raise ApiError(400, str(e))
    if p == ["sim", "operations", "run"]:
        _sim_local()
        try:
            return _sim_run(sim_runs.run_operations, body)
        except sim_access.SimError as e:
            raise ApiError(400, str(e))
    if p == ["jev", "evaluate"]:
        _sim_local()
        rec = sim_runs.get_run(str(body.get("run_id") or ""))
        if not rec or rec.get("state") != "finalizado":
            raise ApiError(404, "ejecución no encontrada o sin terminar")
        out = jev.evaluate(rec)
        if out["decision"] != "aceptable_para_exploracion":
            notify.emit("predictivo", f"JEV: {out['decision_label']}", f"{out['subject']}: {out['score']} (puntuación interna, no probabilidad)",
                        ref=rec["run_id"], source=out["engine"], uncertainty=out["uncertainty"]["level"], facts=out["facts"],
                        dedupe=f"jev:{rec['run_id']}:{out['decision']}")
        return out
    if p == ["jev", "compare"]:
        _sim_local()
        ids = [str(x) for x in (body.get("run_ids") or [])][:12]
        for sid in [str(x) for x in (body.get("scenario_ids") or [])][:12]:
            try:
                last = sim_scen.get(sid)["versions"][-1]
            except sim_access.SimError:
                continue
            if last.get("run_id"):
                ids.append(last["run_id"])
        recs = []
        for rid in ids:
            rec = sim_runs.get_run(rid)
            if rec and rec.get("state") == "finalizado":
                label = next((s["name"] for s in sim_scen.list_all() if s.get("run_id") == rid), None)
                recs.append(rec | {"label": label or rid})
        if len(recs) < 2:
            raise ApiError(400, "Se necesitan al menos dos escenarios con ejecución terminada")
        return jev.compare(recs)
    if p == ["notifications", "read"]:
        me = users.require("notifications")
        visible = [e["id"] for e in notify.listing(user=me["id"], audiences=users.audiences(me), limit=200)["items"]] if body.get("all") else None
        return {"marked": notify.mark_read(me["id"], body.get("ids"), visible)}
    if p == ["users"]:
        _local_only()
        return users.create(body.get("name"), body.get("role"), body.get("pin"))
    if p == ["municipal"]:
        _local_only()
        users.require("settings")
        try:
            out = municipal.save_config(body, users.actor())
        except municipal.MunicipalError as e:
            raise ApiError(400, str(e))
        sqlite_store.audit(users.actor(), "municipal.configurar", {"name": out["name"], "ubigeo": out["ubigeo"]})
        return out
    if len(p) == 4 and p[:2] == ["admin", "connections"] and p[3] == "test":
        _local_only()
        users.require("admin")
        try:
            out = connections.test(p[2])
        except ValueError as e:
            raise ApiError(404, str(e))
        sqlite_store.audit(users.actor(), "conexion.probar", {"id": p[2], "ok": out["ok"], "status": out["status"]})
        if not out["ok"]:
            notify.emit("tecnico", f"Conexión «{p[2]}» sin respuesta", out.get("error") or out["status"], ref=p[2], source="consola",
                        audience="rol:admin", dedupe=f"conn:{p[2]}:{out['status']}")
        return out
    if len(p) == 3 and p[0] == "users" and p[2] == "role":
        _local_only()
        return users.set_role(p[1], str(body.get("role") or ""))
    if len(p) == 3 and p[0] == "users" and p[2] == "remove":
        _local_only()
        users.remove(p[1])
        return {"ok": True}
    if p == ["activities"]:
        _local_only()
        return activities.create(body)
    if len(p) == 3 and p[0] == "activities" and p[2] == "status":
        _local_only()
        return activities.set_status(p[1], str(body.get("status") or ""), str(body.get("note") or ""))
    if p[:2] == ["sim", "scenarios"]:
        _sim_local()
        try:
            if len(p) == 2:
                s = sim_scen.save(body, by=users.actor())
                sqlite_store.audit(users.actor(), "escenario.guardar", {"id": s["id"], "version": s["versions"][-1]["v"]})
                v = s["versions"][-1]
                notify.emit("actividad", f"Escenario «{s['name']}» guardado (v{v['v']})", v.get("note") or "", ref=s["id"], source="escenarios")
                return s
            if len(p) == 4 and p[3] == "state":
                to = str(body.get("state") or "")
                if to in sim_scen.REVIEW_STATES:
                    users.require("activities.manage")   # validar, revisar y archivar: coordinación o administración
                sc = sim_scen.set_state(p[2], to, users.actor(), str(body.get("note") or ""))
                sqlite_store.audit(users.actor(), "escenario.estado", {"id": p[2], "state": to})
                notify.emit("actividad", f"Escenario «{sc['name']}»: {sim_scen.STATES[to]}", str(body.get("note") or ""),
                            ref=p[2], source="escenarios", audience="rol:coordinador")
                return sc
            if p == ["sim", "scenarios", "import"]:
                sc = sim_scen.import_(body.get("payload"), users.actor())
                sqlite_store.audit(users.actor(), "escenario.importar", {"id": sc["id"], "from": sc["imported_from"]})
                return sc
            if len(p) == 4 and p[3] == "duplicate":
                d = sim_scen.duplicate(p[2], body.get("name"), by=users.actor())
                sqlite_store.audit(users.actor(), "escenario.duplicar", {"id": d["id"], "parent": d["parent"]})
                notify.emit("actividad", f"Escenario «{d['name']}» creado como copia", d["versions"][0]["note"], ref=d["id"], source="escenarios")
                return d
        except sim_access.SimError as e:
            raise ApiError(400, str(e))
        raise ApiError(404, "ruta no encontrada")
    if p == ["sim", "queue", "run"]:
        _sim_local()
        try:
            return _sim_run(sim_runs.run_queue, body)
        except sim_queue.SimUnavailable as e:
            raise ApiError(503, str(e))
        except sim_access.SimError as e:
            raise ApiError(400, str(e))
    if p == ["meta", "models"]:
        users.require("settings")
        from ..ai import model_keys
        action = str(body.get("action") or "")
        try:
            if action == "save":
                out = model_keys.upsert(body)
            elif action == "delete":
                out = model_keys.remove(str(body.get("id")))
            elif action == "activate":
                out = model_keys.activate(str(body.get("id")))
            elif action == "deactivate":
                out = model_keys.deactivate(str(body.get("role")))
            elif action == "test":
                return model_keys.test(str(body.get("id")))
            else:
                raise ApiError(400, "acción no válida")
        except model_keys.ModelKeyError as e:
            raise ApiError(400, str(e))
        sqlite_store.audit("usuario-local", "modelos", {"action": action, "id": body.get("id") or body.get("provider")})
        return out
    if p == ["meta", "settings"]:
        users.require("settings")
        allowed = {"aisstream_key", "tomtom_key", "firms_key", "senamhi_csv_url", "ollama_url", "ollama_model",
                   "external_base_url", "external_api_key", "external_model", "ai_allow_external",
                   "weatherapi_key", "visualcrossing_key", "openweather_key", "tomorrow_key", "weather_order", "go2rtc_url", "mapillary_token",
                   "jev_url"}
        vals = {k: str(v).strip() for k, v in body.items() if k in allowed and v is not None}
        if not vals:
            raise ApiError(400, "sin ajustes válidos")
        config.save_local_settings(vals)
        sqlite_store.audit("usuario-local", "settings", {"keys": sorted(vals)})
        return _settings_public()
    raise ApiError(404, "ruta no encontrada")


# ── auxiliares ──────────────────────────────────────────────────────────────
def _technical_notices() -> None:
    """Un aviso técnico por proveedor activo con error o datos vencidos (sin repetir mientras siga igual)."""
    for st in all_status():
        if st.get("active") and st["status"] in ("error", "desactualizado"):
            what = "no responde" if st["status"] == "error" else f"datos de hace {round((st.get('age_s') or 0) / 60)} min"
            notify.emit("tecnico", f"Capa «{st['layer']}»: {what}", st.get("error") or "Se muestran los últimos datos disponibles con su antigüedad.",
                        ref=st["layer"], source=st.get("source_id") or st["layer"],
                        dedupe=f"tec:{st['layer']}:{st['status']}:{str(st.get('error'))[:40]}")

def _local_only():
    if not simulation.is_local():
        raise ApiError(403, "Disponible solo en la instalación local (INICIAR-MAPA.bat)")


def _sim_local():
    if not simulation.sim_allowed():
        raise ApiError(403, "El laboratorio de simulación está desactivado en esta instalación (PI_SIM_PUBLIC=0)")
    users.require("sim")


_SIM_PUBLIC_LOCK = threading.Lock()


def _sim_run(fn, body):
    """En línea, una sola simulación a la vez: si hay otra en curso se pide reintentar en vez de encolar carga."""
    if simulation.is_local():
        return fn(body)
    if not _SIM_PUBLIC_LOCK.acquire(blocking=False):
        raise ApiError(429, "Hay otra simulación en curso en el servidor en línea; reintenta en unos segundos.")
    try:
        return fn(body)
    finally:
        _SIM_PUBLIC_LOCK.release()


def _sim_get(p: list[str], q: dict) -> dict:
    if p == ["engines"]:
        # «local» habilita el laboratorio en la interfaz: solo si es la instalación local y el rol puede simular
        return {"local": simulation.sim_allowed() and users.can(users.current.get(), "sim"), "public": not simulation.is_local(), "engine_version": simulation.ENGINE_VERSION, "engines": simulation.ENGINES,
                "services": {k: v["label"] for k, v in sim_access.SERVICES.items()}, "rain": list(sim_access.RAIN),
                "defaults": sim_access.DEFAULTS, "limits": sim_access.LIMITS,
                "queue": {"available": sim_queue.available(), "defaults": sim_queue.DEFAULTS, "limits": sim_queue.LIMITS,
                          "within_min": sim_queue.WITHIN_MIN, "bottleneck_pct": sim_queue.BOTTLENECK_UTIL * 100},
                "operations": {"kinds": sim_ops.KINDS, "calls": sim_ops.CALL_LABEL, "defaults": sim_ops.DEFAULTS, "limits": sim_ops.LIMITS}}
    _sim_local()
    if p == ["runs"]:
        return {"runs": sim_runs.list_runs(_int(q, "limit", 20))}
    if p == ["scenarios"]:
        return {"scenarios": sim_scen.list_all(_int(q, "limit", 50))}
    if len(p) == 3 and p[0] == "scenarios" and p[2] == "export":
        try:
            return sim_scen.export(p[1])
        except sim_access.SimError as e:
            raise ApiError(404, str(e))
    if len(p) == 2 and p[0] == "scenarios":
        try:
            return sim_scen.get(p[1])
        except sim_access.SimError as e:
            raise ApiError(404, str(e))
    if len(p) == 2 and p[0] == "runs":
        rec = sim_runs.get_run(p[1])
        if not rec:
            raise ApiError(404, "ejecución no encontrada")
        return rec
    raise ApiError(404, "ruta no encontrada")



KINDS = {
    "oficial": "Dato oficial",
    "vivo_tercero": "Dato en vivo de tercero",
    "calculado": "Dato calculado",
    "estimacion": "Estimación",
    "proyeccion": "Proyección",
    "ia": "Interpretación IA",
}


def _provider_call(fn, *args, **kwargs):
    """Distinguish invalid requests from unavailable upstream providers."""
    import urllib.error
    try:
        return fn(*args, **kwargs)
    except (ValueError, TypeError, KeyError) as exc:
        raise ApiError(400, str(exc)) from exc
    except (urllib.error.URLError, TimeoutError, OSError, RuntimeError) as exc:
        raise ApiError(502, "La fuente no respondió. Reintenta o reduce el área seleccionada.") from exc


_P360_ROUTE_CACHE: dict = {}


def _p360_route(a: str, b: str, profile: str) -> dict:
    """Ruta a pie o en vehículo (OSRM público de FOSSGIS); sin servicio → línea recta rotulada."""
    import json as _json
    import math as _math
    import urllib.parse as _up
    from ..sources.harvester import http_get
    pa, pb = [float(v) for v in a.split(",")], [float(v) for v in b.split(",")]
    if len(pa) != 2 or len(pb) != 2 or not all(-82 < v[0] < -68 and -19 < v[1] < 1 for v in (pa, pb)):
        raise ValueError("a y b = lon,lat dentro del Perú")
    prof = {"foot": "routed-foot/route/v1/foot", "car": "routed-car/route/v1/driving"}.get(profile)
    if not prof:
        raise ValueError("profile = foot | car")
    key = (round(pa[0], 5), round(pa[1], 5), round(pb[0], 5), round(pb[1], 5), profile)
    if key in _P360_ROUTE_CACHE:
        return _P360_ROUTE_CACHE[key]
    url = f"https://routing.openstreetmap.de/{prof}/{pa[0]},{pa[1]};{pb[0]},{pb[1]}?" + _up.urlencode({"overview": "full", "geometries": "geojson"})
    try:
        d = _json.loads(http_get(url, timeout=20, retries=1, min_interval=0.5))
        r = d["routes"][0]
        out = {"coords": r["geometry"]["coordinates"], "km": round(r["distance"] / 1000, 2), "min": round(r["duration"] / 60, 1),
               "engine": "OSRM (routing.openstreetmap.de)", "kind": "calculado", "profile": profile}
    except Exception:  # noqa: BLE001
        km = 6371 * 2 * _math.asin(_math.sqrt(_math.sin(_math.radians(pb[1] - pa[1]) / 2) ** 2 + _math.cos(_math.radians(pa[1])) *
                                             _math.cos(_math.radians(pb[1])) * _math.sin(_math.radians(pb[0] - pa[0]) / 2) ** 2))
        out = {"coords": [pa, pb], "km": round(km, 2), "min": round(km / (4.5 if profile == "foot" else 30) * 60, 1),
               "engine": "línea recta (servicio de rutas no disponible)", "kind": "estimacion", "profile": profile}
    if len(_P360_ROUTE_CACHE) > 500:
        _P360_ROUTE_CACHE.clear()
    _P360_ROUTE_CACHE[key] = out
    return out


def _peru360_get(p, q):
    """Perú 360: capas oficiales por tesela, edificios 3D y empresas (personas jurídicas)."""
    from ..analytics import companies
    from ..map import buildings, overlays
    if p == ["intel", "peru360"]:
        return {"overlays": overlays.catalog(), "companies": companies.status(),
                "buildings": {"tiles": "/api/v1/intel/buildings/{z}/{x}/{y}.pbf", "layer": "PER", "minzoom": 14, "maxzoom": 15},
                "provenance": registry.provenance("osm_peru_pbf", "defensoria_conflictos", "cgr_obras_paralizadas",
                                                  "ingemmet_cartera_minera", "ingemmet_geocatmin", "minam_geoservidor",
                                                  "gfw_tree_loss", "isric_soilgrids", "vida_buildings", "empresas_local")}
    if p == ["intel", "overlays"]:
        return {"items": overlays.catalog()}
    if p == ["intel", "peru360", "route"]:
        return _provider_call(_p360_route, _one(q, "a", ""), _one(q, "b", ""), _one(q, "profile", "foot"))
    if p == ["intel", "buildings"]:
        return _provider_call(buildings.info)
    if p == ["intel", "companies"]:
        bbox = [float(v) for v in (_one(q, "bbox") or "").split(",")]
        if len(bbox) != 4:
            raise ApiError(400, "bbox=oeste,sur,este,norte")
        return _provider_call(companies.in_bbox, bbox, _one(q, "rubro"), _one(q, "comex") == "1", _int(q, "limit", 1500), _one(q, "tipo") or "juridica")
    if len(p) == 3 and p[:2] == ["intel", "companies"]:
        d = companies.ficha(p[2])
        if not d:
            raise ApiError(404, "Empresa no disponible (en línea solo RUC 20; RUC 10 solo en la instalación local)")
        return d | {"provenance": registry.provenance("empresas_local")}
    if len(p) == 4 and p[:2] == ["intel", "companies"] and p[3] == "web":
        return _provider_call(companies.web_contrast, p[2])
    raise ApiError(404, "ruta no encontrada")


def _territorial_get(p, q):
    if p == ["imagery", "search"]:
        from ..imagery import service
        return _provider_call(service.search_imagery, _one(q, "bbox"), _one(q, "geometry"),
                              _one(q, "start"), _one(q, "end"), _one(q, "cloud", 100), _int(q, "limit", 24))
    if p[:2] == ["flights", "history"]:
        from ..live import flight_history
        if len(p) == 2:
            return _provider_call(flight_history.list_tracks, _one(q, "start"), _one(q, "end"))
        if len(p) == 3:
            return _provider_call(flight_history.history, p[2], _one(q, "start"), _one(q, "end"))
    if p == ["street", "images"]:
        from ..live import street_imagery
        return _provider_call(street_imagery.search, _one(q, "bbox"))
    if p == ["street", "near"]:
        from ..live import street_imagery
        return _provider_call(street_imagery.near, _one(q, "lon"), _one(q, "lat"), _one(q, "pano", ""), _one(q, "since", ""))
    if len(p) == 3 and p[:2] == ["street", "meta"]:
        from ..live import street_imagery
        return _provider_call(street_imagery.image, p[2])
    if len(p) == 3 and p[:2] == ["street", "sequence"]:
        from ..live import street_imagery
        return _provider_call(street_imagery.sequence, p[2])
    raise ApiError(404, "ruta territorial no encontrada")


def _settings_public() -> dict:
    keys = ["aisstream_key", "tomtom_key", "firms_key", "senamhi_csv_url", "external_api_key",
            "weatherapi_key", "visualcrossing_key", "openweather_key", "tomorrow_key", "mapillary_token"]
    plain = ["ollama_url", "ollama_model", "external_base_url", "external_model", "ai_allow_external", "weather_order", "go2rtc_url", "jev_url"]
    return {"secrets": {k: bool(config.setting(k)) for k in keys}, "values": {k: config.setting(k) for k in plain},
            "stored_in": "data/config.local.json (ignorado por git; nunca se envía al navegador)"}


def _data_status() -> dict:
    from ..storage import warehouse
    return {t: warehouse.has(t) for t in ("sidpol_denuncias", "mininter_indicadores", "poblacion", "mpfn_delitos", "devida")}


def _indicator_list() -> list[dict]:
    from ..storage import warehouse
    if not warehouse.has("indicadores_catalogo"):
        return []
    levels = {r["indicador"]: r["niveles"] for r in warehouse.query(
        "SELECT indicador, list(DISTINCT nivel) niveles FROM mininter_indicadores WHERE nivel <> 'pais' GROUP BY 1")}
    return [r | {"levels": sorted(levels.get(r["codigo"], []), key=crime.LEVELS.index)}
            for r in warehouse.query("SELECT * FROM indicadores_catalogo ORDER BY codigo")]


def _index_choropleth() -> dict:
    ix = index.compute()
    return {"available": True, "dataset": "indice", "level": "departamento", "title": ix["name"] + " (no oficial)",
            "period": {"label": ", ".join(f"{k}: {v}" for k, v in ix["periods"].items()), "partial": False},
            "measures": {"score": {"label": "Puntaje", "unit": "0–100", "kind": "calculado"}},
            "default_measure": "score", "rows": [{"ubigeo": r["ubigeo"], "nombre": r["nombre"], "score": r["score"],
                                                   "rank": r.get("rank"), "coverage": r["coverage"]} for r in ix["regions"]],
            "disclaimer": ix["disclaimer"], "variables": ix["variables"], "spec_sha256": ix["spec_sha256"],
            "provenance": registry.provenance("indice_situacional_v1", "mininter_sidpol", "mininter_indicadores", "inei_poblacion")}


def _static(name: str, source_id: str) -> dict:
    try:
        data = json.loads((config.NORMALIZED / name).read_text(encoding="utf-8"))
    except OSError:
        return {"available": False, "reason": f"Falta data/normalized/{name} (python -m peru_intel ingest ports)"}
    if isinstance(data, list):
        data = {"items": data}
    return data | {"available": True, "provenance": registry.provenance(source_id)}


def _port_vessels() -> dict:
    """Barcos AIS cerca de cada puerto (si la capa AIS está activa): aproximándose / saliendo / cercanos."""
    w = WORKERS["vessels"]
    if not w.configured() or not w.data:
        return {"available": False, "reason": "AIS sin clave o sin datos recientes"}
    try:
        ports = json.loads((config.NORMALIZED / "puertos.json").read_text(encoding="utf-8"))["ports"]
    except (OSError, ValueError, KeyError):
        return {"available": False}
    out = {}
    for port in ports:
        near = [v for v in w.data.get("items", []) if abs(v["lat"] - port["lat"]) < 0.5 and abs(v["lon"] - port["lon"]) < 0.5]
        dest_match = [v for v in w.data.get("items", []) if port.get("locode") and port["locode"] in (v.get("destination") or "").upper()]
        out[port["locode"] or port["name"]] = {"near": len(near), "declared_destination": len(dest_match)}
    return {"available": True, "by_port": out}


def _institutions(cat: str | None, ubigeo: str | None) -> dict:
    data = _static("instituciones.json", "osm_instituciones")
    if not data.get("available"):
        data["reason"] = "Falta data/normalized/instituciones.json (python -m peru_intel ingest instituciones --download)"
        return data
    cats = [c for c in (cat or "").split(",") if c]
    items = [i for i in data["items"] if (not cats or i["cat"] in cats) and (not ubigeo or (i["ubigeo"] or "").startswith(ubigeo))]
    counts = {c: sum(1 for i in items if i["cat"] == c) for c in data["categories"]}
    return data | {"items": items, "counts": counts}


VISION_GUIDE = {
    "dahua": {
        "title": "Dahua DH-XVR5108HS-X (8 canales, H.265/H.264, RTSP, ONVIF, CGI)",
        "steps": [
            "Conecta el XVR al mismo router que esta PC (cable de red al puerto Ethernet).",
            "En el XVR: Menú principal → Red → TCP/IP. Anota la IP (p. ej. 192.168.1.108) o ponla fija.",
            "Red → Puerto: HTTP 80 y RTSP 554 (valores de fábrica). Activa ONVIF y CGI en «Servicios de plataforma» si tu firmware lo muestra.",
            "Crea un usuario solo de vista en vivo (Sistema → Cuenta) para no usar «admin» en este mapa.",
            "Aquí: «Buscar en mi red» o escribe la IP, usuario y contraseña → «Probar conexión».",
            "Ubica cada canal en el mapa con «Ubicar» y haz clic donde está la cámara.",
            "Video fluido (opcional): instala go2rtc, pulsa «Generar go2rtc.yaml» y ejecútalo; el visor lo usará solo.",
        ],
        "rtsp": "rtsp://usuario:clave@IP:554/cam/realmonitor?channel=1&subtype=1  (subtype=0 principal, 1 secundario)",
        "snapshot": "http://IP/cgi-bin/snapshot.cgi?channel=1 (Digest)",
        "vlc": "Prueba rápida: VLC → Medio → Abrir ubicación de red → pega la URL RTSP con tu clave.",
    },
    "privacy": "Ley N.° 29733: coloca avisos de videovigilancia, no captes espacios privados de terceros y no compartas grabaciones. "
               "Este sistema no hace reconocimiento facial ni identifica personas.",
    "go2rtc": "https://github.com/AlexxIT/go2rtc/releases",
}


def _vision_get(p: list[str], q: dict) -> dict:
    if p == ["cameras"]:
        cams = vcams.list_public()
        for c in cams:
            full = vcams.get(c["id"])
            c["rtsp"] = [{"ch": ch["ch"], "main": vdev.rtsp_url(full, ch["ch"], sub=False), "sub": vdev.rtsp_url(full, ch["ch"])}
                         for ch in c["channels"]]
        return {"cameras": cams, "features": vcams.as_features(), "guide": VISION_GUIDE, "go2rtc": vdev.go2rtc_status(),
                "provenance": registry.provenance("vision_edge")}
    if p == ["discover"]:
        return {"devices": vdisc.discover()}
    if p == ["events"]:
        return vevents.summary(_int(q, "minutes", 60))
    if p == ["selftest"]:
        return vlive.selftest()
    if p == ["streams"]:
        try:
            return vlive.streams()
        except vlive.LiveError as e:
            raise ApiError(400, str(e))
    raise ApiError(404, "ruta no encontrada")


def _vision_post(p: list[str], body: dict) -> dict:
    if p == ["webrtc"]:
        try:
            return vlive.webrtc_answer(str(body.get("cam") or ""), int(body.get("ch") or 0), body.get("sdp"))
        except vlive.LiveError as e:
            raise ApiError(409, str(e))
    try:
        if p == ["cameras"]:
            cam = vcams.upsert(body)
            sqlite_store.audit("usuario-local", "vision.camera.upsert", {"id": cam["id"], "host": cam["host"]})
            return {"camera": cam}
        if p == ["cameras", "delete"]:
            ok = vcams.remove(str(body.get("id") or ""))
            sqlite_store.audit("usuario-local", "vision.camera.delete", {"id": body.get("id")})
            return {"deleted": ok}
        if p == ["probe"]:
            existing = vcams.get(str(body.get("id"))) if body.get("id") else None
            cam = vcams.normalize(body, existing)
            res = vdev.probe(cam)
            dev = res["device"]
            if existing and res["ok"] and (dev.get("channels") or dev.get("model")):  # guarda modelo y nombres de canal leídos
                titles = {c["ch"]: c["name"] for c in dev.get("channels") or []}
                chans = [ch | ({"name": titles[ch["ch"]]} if ch["ch"] in titles and ch["name"].startswith("Canal") else {})
                         for ch in existing["channels"]]
                vcams.upsert({"id": existing["id"], "model": dev.get("model") or existing.get("model"), "channels": chans})
            return res
        if p == ["go2rtc"]:
            cams = [vcams.get(c["id"]) for c in vcams.list_public()]
            out = config.DATA / "vision" / "go2rtc.yaml"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(vdev.go2rtc_yaml(cams), encoding="utf-8")
            return {"path": str(out), "streams": sum(1 for c in cams for ch in c["channels"] if ch["enabled"]),
                    "run": f'go2rtc.exe -config "{out}"', "note": "El archivo contiene tus credenciales; queda solo en esta PC."}
        if p == ["events"]:
            return vevents.ingest(body)
    except vcams.CameraError as e:
        raise ApiError(400, str(e))
    except PermissionError as e:
        raise ApiError(403, str(e))
    raise ApiError(404, "ruta no encontrada")


def vision_snapshot(cam_id: str, ch: int) -> tuple[bytes, str]:
    cam = vcams.get(cam_id)
    if not cam or not any(c["ch"] == ch for c in cam["channels"]):
        raise ApiError(404, "cámara o canal no registrado")
    try:
        return vdev.snapshot(cam, ch)
    except (RuntimeError, OSError) as e:
        raise ApiError(502, str(e))


def _patterns(p: list[str], q: dict) -> dict:
    scope = _one(q, "scope") or None
    if scope and (not scope.isdigit() or len(scope) not in (2, 4, 6)):
        raise ApiError(400, "scope = UBIGEO de 2, 4 o 6 dígitos")
    mod = _one(q, "modalidad") or None
    if p == ["hotspots"]:
        return patterns.hotspots(mod, _int(q, "year"), scope)
    if p == ["changes"]:
        return patterns.change_points(scope, mod)
    if p == ["leadlag"]:
        return patterns.lead_lag(scope, _one(q, "a", "emergencia"), _one(q, "b", "denuncia"), _one(q, "sub_a"), _one(q, "sub_b") or mod)
    if p == ["sequences"]:
        return patterns.sequences(scope, _int(q, "window", 14))
    if p == ["anomalies"]:
        return patterns.anomalies(_one(q, "level", "distrito"), mod, 15, scope)
    if p == ["forecast"]:
        return patterns.compete(scope, mod)
    raise ApiError(404, "patrón desconocido")


def _bbox_layer(table: str, q: dict, cols: str, *sources: str, limit: int = 3000) -> dict:
    if not warehouse.has(table):
        return {"available": False, "reason": f"Falta {table} (python -m peru_intel ingest servicios)"}
    try:
        w, s, e, n = (float(x) for x in (_one(q, "bbox") or "").split(","))
    except ValueError:
        raise ApiError(400, "bbox = oeste,sur,este,norte")
    cats = [c for c in (_one(q, "cat") or "").split(",") if c]
    cat_sql = f" AND cat IN ({','.join('?' for _ in cats)})" if cats else ""
    rows = warehouse.query(f"SELECT {cols} FROM {table} WHERE lon BETWEEN ? AND ? AND lat BETWEEN ? AND ?{cat_sql} LIMIT {int(limit) + 1}",
                           [w, e, s, n, *cats])
    return {"available": True, "items": rows[:limit], "truncated": len(rows) > limit, "provenance": registry.provenance(*sources)}


def _bbox_values(q: dict) -> tuple[float, float, float, float]:
    try:
        bounds = tuple(float(x) for x in (_one(q, "bbox") or "").split(","))
    except ValueError:
        raise ApiError(400, "bbox = oeste,sur,este,norte")
    if len(bounds) != 4:
        raise ApiError(400, "bbox = oeste,sur,este,norte")
    return bounds


def _emergency_layer(q: dict) -> dict:
    if not warehouse.has("indeci_emergencias"):
        return {"available": False, "reason": "python -m peru_intel ingest emergencias"}
    days = max(7, min(_int(q, "days", 90), 3650))
    last = warehouse.query("SELECT max(fecha) f FROM indeci_emergencias")[0]["f"]
    rows = warehouse.query("""SELECT id, fecha, fenomeno, grupo, distrito, afectados, damnificados, fallecidos, viv_destruidas, lat, lon
                              FROM indeci_emergencias WHERE lat IS NOT NULL AND fecha >= CAST(? AS DATE) - CAST(? AS INTEGER) * INTERVAL 1 DAY
                              ORDER BY fecha DESC LIMIT 6000""", [last, days])
    return {"available": True, "window_end": str(last), "days": days, "items": [r | {"fecha": str(r["fecha"])} for r in rows],
            "provenance": registry.provenance("indeci_sinpad")}


EXPLAIN_SYSTEM = """Eres GeoAnalyst. Explicas resultados de análisis territorial en español de Perú, para decidir.
Reglas: usa SOLO los hechos numerados y cita [Fn] tras cada cifra; no inventes; no afirmes causalidad («coincide con»);
solo territorios y agregados, nunca personas. Máximo 160 palabras: 3 viñetas y una recomendación prudente."""


def _explain(body: dict) -> dict:
    """La IA redacta sobre hechos ya calculados (patrones o rutas) y el Verifier revisa cada cifra."""
    facts = []
    for i, f in enumerate((body.get("facts") or [])[:40]):
        try:
            facts.append({"id": f"F{i + 1}", "label": str(f["label"])[:160], "value": float(f["value"]), "unit": str(f.get("unit") or "")[:40],
                          "period": str(f.get("period") or "")[:40], "source": str(f.get("source") or "cálculo")[:60], "kind": "calculado"})
        except (KeyError, TypeError, ValueError):
            continue
    if not facts:
        raise ApiError(400, "sin hechos numéricos para explicar")
    txt = "\n".join(f"[{f['id']}] {f['label']}: {f['value']} {f['unit']} · {f['period']} · {f['source']}" for f in facts)
    try:
        out = gateway.run_chat("explicar_patrones", [{"role": "system", "content": EXPLAIN_SYSTEM},
                                                     {"role": "user", "content": f"Tema: {str(body.get('topic') or '')[:200]}\nHECHOS:\n{txt}"}],
                               max_tokens=500)
        text, engine, kind = out["text"].strip(), f"{out['provider_name']} · {out['model']}", "ia"
    except gateway.GatewayError as e:
        text = "\n".join(f"- {f['label']}: {f['value']:g} {f['unit']} [{f['id']}]." for f in facts[:6])
        engine, kind = f"resumen determinista ({e.code})", "calculado"
    from ..ai import verifier
    return {"answer": {"text": text, "engine": engine, "kind": kind}, "verification": verifier.verify(text, facts), "facts": facts}


def boundaries(level: str) -> bytes | None:
    if level not in territory.LEVELS:
        return None
    p = territory.BOUNDARIES / f"{level}.geojson"
    return p.read_bytes() if p.exists() else None


# referencias para que el linter no marque imports usados solo por los workers
_ = (eonet, firms, seismic, weather, ais_live)
