# server/app.py - Enterprise with hybrid TTS (ElevenLabs + pyttsx3 fallback)
import os, time, json, uuid
from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel, EmailStr
from sqlalchemy import create_engine, MetaData, Table, Column, Integer, String
from sqlalchemy.orm import sessionmaker
import redis.asyncio as aioredis
from passlib.context import CryptContext
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from llm_tts import speak_hybrid

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://postgres:postgres@postgres:5432/iracing")
REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379/0")
JWT_SECRET = os.environ.get("JWT_SECRET", "change_me")
INVITE_STORE = os.environ.get("INVITE_STORE_PATH", "/data/invite_codes.json")

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")
app = FastAPI(title="iRacing Coach Enterprise (Voice Hybrid)")

# DB
engine = create_engine(DATABASE_URL)
metadata = MetaData()
users = Table(
    "users", metadata,
    Column("id", Integer, primary_key=True),
    Column("pilot_id", String(80), unique=True, index=True),
    Column("username", String(80), unique=True, index=True),
    Column("email", String(200), unique=True, index=True),
    Column("password_hash", String(200))
)
Session = sessionmaker(bind=engine)

# redis
redis = aioredis.from_url(REDIS_URL, decode_responses=True)

class RegisterPayload(BaseModel):
    username: str
    email: EmailStr
    password: str
    invite_code: str

class TelemetryPayload(BaseModel):
    pilot_id: str
    car: str = "unknown"
    track: str = "unknown"
    timestamp: float
    data: dict

@app.on_event("startup")
def startup():
    metadata.create_all(engine)

def _load_invites():
    try:
        with open(INVITE_STORE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

@app.post("/register")
def register(p: RegisterPayload):
    invites = _load_invites()
    if not invites.get(p.invite_code, {}).get('active', False):
        raise HTTPException(status_code=403, detail="Código de invitación inválido o inactivo")
    db = Session()
    try:
        exists = db.query(users).filter((users.c.username==p.username)|(users.c.email==p.email)).first()
        if exists:
            raise HTTPException(status_code=400, detail="Usuario o email ya registrado")
        pilot_id = f"{p.username}-{uuid.uuid4().hex[:6]}"
        ph = pwd_context.hash(p.password)
        ins = users.insert().values(pilot_id=pilot_id, username=p.username, email=p.email, password_hash=ph)
        db.execute(ins)
        db.commit()
        # return pilot_id and a welcome message
        return {"pilot_id": pilot_id, "message": "Registro correcto. Bienvenido."}
    finally:
        db.close()

@app.post("/token")
def token(form_data: OAuth2PasswordRequestForm = Depends()):
    db = Session()
    try:
        row = db.query(users).filter(users.c.username==form_data.username).first()
        if not row or not pwd_context.verify(form_data.password, row.password_hash):
            raise HTTPException(status_code=400, detail="Usuario/contraseña inválidos")
        return {"access_token": form_data.username + "-token"}
    finally:
        db.close()

@app.post("/telemetry")
async def telemetry(payload: TelemetryPayload, background_tasks: BackgroundTasks):
    key = f"pilot:{payload.pilot_id}:last"
    await redis.set(key, json.dumps({"car": payload.car, "track": payload.track, "timestamp": payload.timestamp, "data": payload.data}), ex=30)
    await redis.incr(f"pilot:{payload.pilot_id}:packets")
    background_tasks.add_task(simple_analysis, payload.pilot_id)
    return {"status":"ok"}

async def simple_analysis(pilot_id: str):
    key = f"pilot:{pilot_id}:last"
    raw = await redis.get(key)
    if not raw:
        return
    pkt = json.loads(raw)
    speeds = pkt.get("data", {}).get("speed_samples", [])
    mean_speed = sum(speeds)/len(speeds) if speeds else None
    recs = []
    if mean_speed is not None and mean_speed < 40:
        recs.append("Vas algo lento en este tramo; revisa la tracción en salida.")
    # speak recommendation including pilot username if available in DB
    db = Session()
    username = None
    try:
        row = db.query(users).filter(users.c.pilot_id==pilot_id).first()
        if row:
            username = row.username
    except Exception:
        pass
    finally:
        db.close()
    if recs:
        # speak asynchronously (non-blocking)
        try:
            speak_hybrid(recs[0], pilot_name=username)
        except Exception:
            pass
    await redis.rpush(f"pilot:{pilot_id}:recs", json.dumps({"ts": int(time.time()), "recs": recs}))
    await redis.ltrim(f"pilot:{pilot_id}:recs", -50, -1)

@app.get("/status")
def status():
    return {"status":"ok"}
