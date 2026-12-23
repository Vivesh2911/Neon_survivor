"""Neon Survivor backend: serves the game and keeps a leaderboard."""
import sqlite3
import time
import uuid
from contextlib import closing
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

BASE = Path(__file__).parent
DB = BASE / "scores.db"
app = FastAPI(title="Neon Survivor API")


def query(sql, args=()):
    with closing(sqlite3.connect(DB)) as con, con:
        return con.execute(sql, args).fetchall()


query("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, started REAL NOT NULL)")
query("""CREATE TABLE IF NOT EXISTS scores (
    name TEXT NOT NULL, score INTEGER NOT NULL, seconds INTEGER NOT NULL, hero TEXT NOT NULL)""")


class Score(BaseModel):
    run_id: str
    name: str = Field(min_length=1, max_length=16)
    score: int = Field(ge=0)
    seconds: int = Field(ge=0)
    hero: str = Field(pattern="^(Volt|Titan)$")


@app.get("/")
def game():
    return FileResponse(BASE / "static" / "index.html")


@app.post("/api/runs")
def start_run():
    run_id = uuid.uuid4().hex
    query("INSERT INTO runs VALUES (?, ?)", (run_id, time.time()))
    return {"run_id": run_id}


@app.post("/api/scores")
def save_score(s: Score):
    name = s.name.strip()
    if not name:
        raise HTTPException(422, "Name is empty")
    # DELETE ... RETURNING makes each run usable only once
    row = query("DELETE FROM runs WHERE id = ? RETURNING started", (s.run_id,))
    if not row:
        raise HTTPException(400, "Unknown or already used run")
    # basic cheat checks: you cannot survive longer than real time, or score impossibly fast
    if s.seconds > time.time() - row[0][0] + 3 or s.score > 400 * s.seconds + 500:
        raise HTTPException(400, "Score rejected")
    query("INSERT INTO scores VALUES (?, ?, ?, ?)", (name, s.score, s.seconds, s.hero))
    return {"saved": True}


@app.get("/api/leaderboard")
def leaderboard():
    rows = query("SELECT name, score, seconds, hero FROM scores ORDER BY score DESC LIMIT 10")
    return [dict(zip(("name", "score", "seconds", "hero"), r)) for r in rows]
