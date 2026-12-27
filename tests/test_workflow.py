"""Deterministic API workflow checks: model and storage doubles, no external calls."""
import os, sys, types, unittest, copy
from pathlib import Path
from uuid import uuid4
from datetime import datetime, timezone
from unittest.mock import patch
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"codepart"))
os.environ["APP_ENV"]="development"
os.environ["AURA_ACCESS_TOKEN"]=""
rows={}
def utc(): return datetime.now(timezone.utc).isoformat()
def create(t,d):
    id=str(uuid4()); rows[id]={"request_id":id,"title":t,"description":d,"status":"processing","created_at":utc()}
    return copy.deepcopy(rows[id])
def get(id): return copy.deepcopy(rows.get(id))
def update(id,values,expected_status=None):
    if expected_status is not None and rows[id]["status"]!=expected_status: raise RuntimeError("stale")
    rows[id].update(values); return get(id)
def save(id,r):
    return update(id,{"analysis_result":r,"status":"awaiting_review","category":"Network"},"processing")
def feedback(id,value): return update(id,{"feedback":value})
def resolve(id,value):
    if rows[id]["status"] not in ("awaiting_review","clarification_required","in_progress"): raise ValueError("Not ready")
    return update(id,{"status":"resolved","actual_resolution":value,"resolved_at":utc()})
def all_tickets(limit=100): return [copy.deepcopy(r) for r in list(rows.values())[:limit]]
def classify(*a): return {"classification_status":"success","category":"Network","priority":"Medium"}
def retrieve(*a): return [{"source_ticket_id":str(n),"rank":n,"similarity":.8} for n in range(1,6)]
def analyze(*a):
    return {"classification":classify(),"retrieval":{"historical_matches":retrieve(),"retrieved_count":5},
    "resolution":{"resolution_mode":"tentative","resolution_status":"success","citations":[]},
    "review":{"analyst_approval_required":True,"mandatory_human_review":True},"errors":[]}
def module(name,**kw):
    m=types.ModuleType(name);m.__dict__.update(kw);return m
with patch.dict(sys.modules,{"classifier":module("classifier",classify_ticket=classify),
"retrieval":module("retrieval",retrieve_similar_tickets=retrieve),"rag_engine":module("rag_engine",analyze_ticket=analyze),
"database":module("database",create_ticket=create,get_ticket=get,update_ticket=update,save_analysis=save,save_feedback=feedback,resolve_ticket=resolve,get_all_tickets=all_tickets,mark_failed=lambda i:update(i,{"status":"failed"},"processing"),utc_now=utc)}):
    import main

class Workflow(unittest.TestCase):
    def setUp(self):
        rows.clear()
        self.c=TestClient(main.app,base_url="http://localhost",client=("127.0.0.1",12345))
        self.valid={"title":"VPN disconnects","description":"A fictional office user cannot connect after password reset."}
    def test_health_and_ready(self):
        self.assertEqual(self.c.get("/health").status_code,200)
        self.assertEqual(self.c.get("/ready").status_code,200)
    def test_invalid_input(self):
        self.assertEqual(self.c.post("/api/analyze",json={"title":"a","description":"bad"}).status_code,422)
        self.assertFalse(rows)
    def test_classification_retrieval(self):
        self.assertEqual(self.c.post("/api/classify",json=self.valid).json()["classification"]["category"],"Network")
        self.assertEqual(self.c.post("/api/retrieve",json=self.valid).json()["retrieved_count"],5)
    def test_ticket_lifecycle(self):
        r=self.c.post("/api/analyze",json=self.valid)
        self.assertEqual(r.status_code,200,r.text)
        id=r.json()["request_id"]; self.assertTrue(r.json()["database_saved"])
        self.assertEqual(self.c.get("/api/tickets").json()["total_returned"],1)
        r=self.c.post("/api/analyze",json={**self.valid,"request_id":id,"description":"More information: it occurs after network reconnect."})
        self.assertEqual(r.json()["request_id"],id)
        self.assertEqual(len(rows),1)
        self.assertEqual(self.c.post(f"/api/tickets/{id}/feedback",json={"feedback":"Helpful"}).status_code,200)
        self.assertEqual(self.c.get(f"/api/tickets/{id}").json()["feedback"],"Helpful")
        r=self.c.post(f"/api/tickets/{id}/resolve",json={"actual_resolution":"Analyst verified VPN access was restored."})
        self.assertEqual(r.json()["status"],"resolved")
        self.assertEqual(self.c.post("/api/analyze",json={**self.valid,"request_id":id}).status_code,409)
        self.assertEqual(self.c.post(f"/api/tickets/{id}/resolve",json={"actual_resolution":"Analyst verified VPN access restored again."}).status_code,409)
    def test_invalid_feedback(self):
        r=self.c.post("/api/analyze",json=self.valid); id=r.json()["request_id"]
        self.assertEqual(self.c.post(f"/api/tickets/{id}/feedback",json={"feedback":"unknown"}).status_code,422)
    def test_failure_preserves_intake(self):
        with patch.object(main,"analyze_ticket",side_effect=RuntimeError("synthetic failure")):
            r=self.c.post("/api/analyze",json=self.valid)
        self.assertEqual(r.status_code,503)
        self.assertEqual(rows[r.json()["detail"]["request_id"]]["status"],"failed")
    def test_unknown_ticket(self):
        self.assertEqual(self.c.get(f"/api/tickets/{uuid4()}").status_code,404)
    def test_remote_blocked(self):
        remote=TestClient(main.app,base_url="http://localhost",client=("203.0.113.5",1234))
        self.assertEqual(remote.get("/api/tickets").status_code,403)
    def test_token_auth(self):
        with patch.object(main,"ACCESS_TOKEN","a"*32):
            self.assertEqual(self.c.get("/api/tickets").status_code,401)
            self.assertEqual(self.c.get("/api/tickets",headers={"Authorization":"Bearer "+"a"*32}).status_code,200)
            self.assertEqual(self.c.get("/api/tickets",headers={"Authorization":"Bearer bad"}).status_code,401)
    def test_host_block(self):
        self.assertEqual(self.c.get("/api/tickets",headers={"host":"evil.example"}).status_code,400)
    def test_api_no_store(self):
        self.assertEqual(self.c.get("/api/tickets").headers.get("cache-control"),"no-store")

if __name__=="__main__": unittest.main()
