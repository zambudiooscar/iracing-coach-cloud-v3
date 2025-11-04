# server/admin.py
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import os, uuid, json

router = APIRouter()

INVITE_STORE = os.environ.get("INVITE_STORE_PATH", "/data/invite_codes.json")

def _load_store():
    try:
        with open(INVITE_STORE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def _save_store(s):
    os.makedirs(os.path.dirname(INVITE_STORE), exist_ok=True)
    with open(INVITE_STORE, "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=2)

class InviteCreate(BaseModel):
    note: str = ""

@router.post("/admin/invite/create")
def create_invite(ic: InviteCreate):
    store = _load_store()
    code = "INV-" + uuid.uuid4().hex[:8].upper()
    store[code] = {"active": True, "note": ic.note}
    _save_store(store)
    return {"code": code, "active": True}

@router.post("/admin/invite/invalidate")
def invalidate_invite(code: str):
    store = _load_store()
    if code not in store:
        raise HTTPException(status_code=404, detail="Código no encontrado")
    store[code]['active'] = False
    _save_store(store)
    return {"code": code, "active": False}

@router.get("/admin/invite/list")
def list_invites():
    return _load_store()
