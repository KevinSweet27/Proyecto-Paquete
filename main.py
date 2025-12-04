import os
import datetime
from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from passlib.context import CryptContext
from jose import jwt, JWTError
from sqlalchemy import (
    create_engine, Column, Integer, String, TIMESTAMP,
    Text, ForeignKey, DECIMAL
)
from sqlalchemy.orm import declarative_base, sessionmaker, Session

# =========================
# Configuración DB
# =========================
DATABASE_URL = "mysql+pymysql://root@localhost/paquexpress"

engine = create_engine(DATABASE_URL, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()

# =========================
# Modelos SQLAlchemy
# =========================
class Agente(Base):
    __tablename__ = "agente"
    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(150), nullable=False)
    email = Column(String(255), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    creado_at = Column(TIMESTAMP, default=datetime.datetime.utcnow)

class Paquete(Base):
    __tablename__ = "paquete"
    id = Column(Integer, primary_key=True, index=True)
    descripcion = Column(Text)
    direccion_dest = Column(String(300), nullable=False)
    peso = Column(DECIMAL(6,2))
    estado = Column(String(20), default="pendiente")

class DeliveriesEvidence(Base):
    __tablename__ = "deliveries_evidence"
    id = Column(Integer, primary_key=True, index=True)
    package_id = Column(Integer, ForeignKey("paquete.id"))
    latitude = Column(DECIMAL(10,7))
    longitude = Column(DECIMAL(10,7))
    image = Column(Text)  # OK si no son fotos enormes
    date = Column(TIMESTAMP, default=datetime.datetime.utcnow)

# =========================
# Seguridad
# =========================
SECRET_KEY = "TU_SECRET_AQUI_CAMBIAR"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60
pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")

# =========================
# FastAPI
# =========================
app = FastAPI(title="Paquexpress API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# =========================
# Dependencia DB
# =========================
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# =========================
# Auth helpers
# =========================
def create_access_token(data: dict, expires_delta: int = ACCESS_TOKEN_EXPIRE_MINUTES):
    to_encode = data.copy()
    expire = datetime.datetime.utcnow() + datetime.timedelta(minutes=expires_delta)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def auth_user(authorization: str = Header(None, convert_underscores=False)):
    if not authorization:
        raise HTTPException(status_code=401, detail="Falta el header Authorization")

    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Formato inválido: usa Bearer <token>")

    token = authorization.split(" ")[1]

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Token inválido")
        return int(user_id)
    except JWTError:
        raise HTTPException(status_code=401, detail="Token expirado o inválido")

# =========================
# Pydantic models
# =========================
class RegisterIn(BaseModel):
    nombre: str
    email: str
    password: str

class LoginIn(BaseModel):
    email: str
    password: str

class DeliverIn(BaseModel):
    package_id: int
    latitude: float
    longitude: float
    image_base64: str

# =========================
# Endpoints
# =========================
@app.post("/register")
def register(data: RegisterIn, db: Session = Depends(get_db)):
    if db.query(Agente).filter(Agente.email == data.email).first():
        raise HTTPException(status_code=400, detail="Email ya registrado")

    hashed = pwd_ctx.hash(data.password)
    nuevo = Agente(nombre=data.nombre, email=data.email, password_hash=hashed)
    db.add(nuevo)
    db.commit()
    db.refresh(nuevo)
    return {"msg": "Usuario registrado correctamente"}

@app.post("/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.query(Agente).filter(Agente.email == data.email).first()
    if not user:
        raise HTTPException(status_code=400, detail="Usuario no encontrado")
    if not pwd_ctx.verify(data.password, user.password_hash):
        raise HTTPException(status_code=400, detail="Contraseña incorrecta")

    token = create_access_token({"sub": str(user.id)})
    return {"access_token": token, "token_type": "bearer"}

@app.get("/paquetes")
def list_paquetes(user_id: int = Depends(auth_user), db: Session = Depends(get_db)):
    return db.query(Paquete).filter(Paquete.estado != "entregado").all()

@app.post("/deliver")
def deliver(data: DeliverIn, user_id: int = Depends(auth_user), db: Session = Depends(get_db)):
    paquete = db.query(Paquete).filter(Paquete.id == data.package_id).first()
    if not paquete:
        raise HTTPException(status_code=404, detail="Paquete no encontrado")

    evidencia = DeliveriesEvidence(
        package_id=data.package_id,
        latitude=data.latitude,
        longitude=data.longitude,
        image=data.image_base64,
    )
    db.add(evidencia)
    paquete.estado = "entregado"
    db.commit()
    return {"msg": "Entrega registrada con éxito"}

@app.get("/me")
def get_current_user(user_id: int = Depends(auth_user), db: Session = Depends(get_db)):
    user = db.query(Agente).filter(Agente.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    return {
        "id": user.id,
        "nombre": user.nombre,
        "email": user.email,
        "creado_at": user.creado_at
    }

# =========================
# Crear tablas
# =========================
Base.metadata.create_all(bind=engine)
