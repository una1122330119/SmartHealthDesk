from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

import config
from control_state import load_control_state, save_control_state
from huawei_shadow import get_shadow_client

app = FastAPI(
    title="SmartHealthDesk Backend",
    description="智能健康桌面管家后端中转接口",
    version="1.0.0",
)

origins = ["*"] if config.CORS_ALLOW_ORIGINS == "*" else [
    item.strip() for item in config.CORS_ALLOW_ORIGINS.split(",") if item.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/healthz")
def healthz():
    return {"success": True, "message": "SmartHealthDesk backend is running"}


@app.get("/api/healthdesk/latest")
def get_latest_healthdesk_data():
    try:
        client = get_shadow_client()
        result = client.get_latest_health_data()
        result["control"] = load_control_state()
        return result
    except Exception as exc:
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": str(exc),
                "message": "查询华为云设备影子失败，请检查 AK/SK、Project ID、Endpoint、Device ID 和权限。",
            },
        )


@app.get("/api/healthdesk/raw")
def get_raw_shadow_data():
    try:
        client = get_shadow_client()
        raw = client.show_device_shadow_raw()
        return {"success": True, "raw": raw}
    except Exception as exc:
        return JSONResponse(status_code=500, content={"success": False, "error": str(exc)})


@app.get("/api/healthdesk/control")
def get_control_state():
    return {
        "success": True,
        "control": load_control_state(),
    }


@app.post("/api/healthdesk/control")
def update_control_state(payload: dict):
    try:
        control = save_control_state(payload)
        return {
            "success": True,
            "control": control,
        }
    except Exception as exc:
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": str(exc),
                "message": "更新控制状态失败",
            },
        )
