import os
from datetime import datetime, timezone
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from dotenv import load_dotenv

load_dotenv()

# Require Postgres DATABASE_URL
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise ValueError("DATABASE_URL environment variable is required and must be a PostgreSQL connection string")

engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class Match(Base):
    __tablename__ = "matches"
    match_id = Column(String, primary_key=True, index=True)
    game_datetime = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    patch_version = Column(String, index=True)
    region = Column(String, index=True)

    participants = relationship("Participant", back_populates="match", cascade="all, delete-orphan")

class Participant(Base):
    __tablename__ = "participants"
    id = Column(Integer, primary_key=True, autoincrement=True)
    match_id = Column(String, ForeignKey("matches.match_id"), index=True)
    puuid = Column(String, index=True)
    placement = Column(Integer, index=True)
    level = Column(Integer)
    gold_left = Column(Integer)
    augments = Column(JSONB) # Array of augment strings

    match = relationship("Match", back_populates="participants")
    units = relationship("Unit", back_populates="participant", cascade="all, delete-orphan")
    traits = relationship("Trait", back_populates="participant", cascade="all, delete-orphan")
    comp = relationship("Comp", back_populates="participant", uselist=False, cascade="all, delete-orphan")

class Unit(Base):
    __tablename__ = "units"
    id = Column(Integer, primary_key=True, autoincrement=True)
    participant_id = Column(Integer, ForeignKey("participants.id"), index=True)
    champion_name = Column(String, index=True)
    tier = Column(Integer)
    items = Column(JSONB) # Array of item names

    participant = relationship("Participant", back_populates="units")

class Trait(Base):
    __tablename__ = "traits"
    id = Column(Integer, primary_key=True, autoincrement=True)
    participant_id = Column(Integer, ForeignKey("participants.id"), index=True)
    trait_name = Column(String, index=True)
    tier_current = Column(Integer)
    tier_total = Column(Integer)
    style = Column(Integer)

    participant = relationship("Participant", back_populates="traits")

class Comp(Base):
    __tablename__ = "comps"
    id = Column(Integer, primary_key=True, autoincrement=True)
    participant_id = Column(Integer, ForeignKey("participants.id"), unique=True)
    
    # Signatures
    signature_l1 = Column(String, index=True) # Traits only
    signature_l2 = Column(String, index=True) # Carry + Traits
    signature_l3 = Column(String, index=True) # Carry + Items + Traits
    
    carry = Column(String)
    core_items = Column(JSONB)

    participant = relationship("Participant", back_populates="comp")

class IngestionLog(Base):
    __tablename__ = "ingestion_logs"
    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    player_name = Column(String)
    matches_requested = Column(Integer)
    matches_processed = Column(Integer, default=0)
    status = Column(String) # 'In Progress', 'Completed', 'Failed'

def init_db():
    Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()