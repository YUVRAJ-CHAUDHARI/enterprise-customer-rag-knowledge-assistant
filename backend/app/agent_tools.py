"""Bounded agent tools with tenant authorization and human approval for writes."""
from __future__ import annotations
import json, os, re, threading, uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Literal
from urllib.parse import quote
import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

SUPPORT={"support_agent","tenant_admin"}
class Strict(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
class ToolRequest(Strict):
    tool_name:str=Field(min_length=3,max_length=80)
    arguments:dict[str,Any]
    idempotency_key:str|None=Field(default=None,min_length=12,max_length=160)
class CustomerLookup(Strict):
    customer_id:str=Field(min_length=3,max_length=160,pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")
class TicketCreate(Strict):
    customer_id:str=Field(min_length=3,max_length=160,pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")
    subject:str=Field(min_length=4,max_length=160)
    description:str=Field(min_length=8,max_length=3000)
    priority:Literal["low","normal","high","urgent"]="normal"
class ApprovalDecision(Strict):
    decision:Literal["approve","reject"]

def redact(s:str)->str:
    s=re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}","[redacted-email]",s)
    return re.sub(r"(?<!\w)(?:\+?\d[\d .()-]{7,}\d)(?!\w)","[redacted-phone]",s)
def safe_row(row):
    d=dict(row)
    for k in ("id","tenant_id","approval_id"):
        if d.get(k) is not None:d[k]=str(d[k])
    for k in ("input_redacted","output_redacted","metadata_redacted"):
        if isinstance(d.get(k),str):d[k]=json.loads(d[k])
    for k,v in list(d.items()):
        if isinstance(v,datetime):d[k]=v.isoformat()
    return d

class CustomerAdapter:
    def lookup(self,p,cid):
        base=os.getenv("CUSTOMER_API_BASE_URL","").rstrip("/")
        if base:
            token=os.getenv("CUSTOMER_API_TOKEN","")
            if not token:raise RuntimeError("Customer API credential is missing")
            url=f"{base}/v1/customers/{quote(cid,safe='')}"
            headers={"Authorization":f"Bearer {token}","X-Tenant-ID":p["tenant_id"]}
            for attempt in range(2):
                try:
                    r=httpx.get(url,headers=headers,timeout=httpx.Timeout(3,connect=1))
                    if r.status_code==404:return None
                    r.raise_for_status()
                    d=r.json()
                    if not isinstance(d,dict):raise RuntimeError("Invalid customer API response")
                    return {"customer_id":str(d.get("customer_id") or cid),
                            "name":d.get("name") if isinstance(d.get("name"),str) else None,
                            "plan":d.get("plan") if isinstance(d.get("plan"),str) else None,
                            "billing_period_end":d.get("billing_period_end")
                            if isinstance(d.get("billing_period_end"),str) else None}
                except (httpx.TimeoutException,httpx.ConnectError) as exc:
                    if attempt:raise RuntimeError("Customer API temporarily unavailable") from exc
                except httpx.HTTPStatusError as exc:
                    status=exc.response.status_code
                    if attempt or (status!=429 and status<500):
                        raise RuntimeError("Customer API request failed") from exc
                except ValueError as exc:
                    raise RuntimeError("Customer API returned invalid JSON") from exc
            raise RuntimeError("Customer API temporarily unavailable")
        from .database import engine,tenant_transaction
        if engine is not None:
            from sqlalchemy import text
            with tenant_transaction(p["tenant_id"],engine) as c:
                row=c.execute(text("SELECT external_ref,full_name FROM customers WHERE tenant_id=:t AND external_ref=:c AND status='active'"),
                    {"t":p["tenant_id"],"c":cid}).mappings().first()
            return {"customer_id":row["external_ref"],"name":row["full_name"],"plan":None,"billing_period_end":None} if row else None
        if os.getenv("APP_ENV","development").lower()=="production":raise RuntimeError("Customer API or PostgreSQL required")
        from .demo_data import CUSTOMERS
        row=CUSTOMERS.get(cid)
        if not row or row["tenant_id"]!=p["tenant_id"]:return None
        return {"customer_id":cid,"name":row.get("name"),"plan":row.get("plan"),"billing_period_end":row.get("billing_period_end")}

class TicketingAdapter:
    def __init__(self):self.rows={};self.lock=threading.RLock()
    def create(self,p,payload,key):
        base=os.getenv("TICKETING_API_BASE_URL","").rstrip("/")
        if base:
            token=os.getenv("TICKETING_API_TOKEN","")
            if not token:raise RuntimeError("Ticketing API credential is missing")
            try:
                r=httpx.post(f"{base}/v1/tickets",
                    headers={"Authorization":f"Bearer {token}","X-Tenant-ID":p["tenant_id"],
                             "Idempotency-Key":f'{p["tenant_id"]}:{key}'},
                    json=payload,timeout=httpx.Timeout(5,connect=2))
                r.raise_for_status();d=r.json()
            except (httpx.HTTPError,ValueError) as e:
                raise RuntimeError("Ticket outcome uncertain; reconcile using idempotency key") from e
            if not isinstance(d,dict) or not d.get("id"):raise RuntimeError("Invalid ticketing response")
            return {"id":str(d["id"]),"status":str(d.get("status") or "open"),"subject":str(d.get("subject") or payload["subject"])}
        from .database import engine,tenant_transaction
        if engine is not None:
            from sqlalchemy import text
            with tenant_transaction(p["tenant_id"],engine) as c:
                customer=c.execute(text("SELECT id FROM customers WHERE tenant_id=:t AND external_ref=:c AND status='active'"),
                    {"t":p["tenant_id"],"c":payload["customer_id"]}).mappings().first()
                if not customer:raise LookupError("Customer is not active in this tenant")
                row=c.execute(text("""INSERT INTO support_tickets
                  (tenant_id,customer_id,subject,description,priority,status,idempotency_key,created_by_membership_id)
                  VALUES (:t,:c,:s,:d,:p,'open',:k,:m)
                  ON CONFLICT (tenant_id,idempotency_key) DO NOTHING RETURNING id,subject,status"""),
                  {"t":p["tenant_id"],"c":customer["id"],"s":payload["subject"],"d":payload["description"],
                   "p":payload["priority"],"k":key,"m":p.get("membership_id")}).mappings().first()
                if row is None:
                    row=c.execute(text("SELECT id,subject,status FROM support_tickets WHERE tenant_id=:t AND idempotency_key=:k"),
                        {"t":p["tenant_id"],"k":key}).mappings().one()
            return {"id":str(row["id"]),"subject":row["subject"],"status":row["status"]}
        if os.getenv("APP_ENV","development").lower()=="production":raise RuntimeError("Ticketing API or PostgreSQL required")
        scope=(p["tenant_id"],key)
        with self.lock:
            if scope not in self.rows:
                self.rows[scope]={"id":"TCK-"+uuid.uuid4().hex[:8].upper(),
                                  "tenant_id":p["tenant_id"],"subject":payload["subject"],
                                  "description":payload["description"],"status":"open"}
            return {k:v for k,v in self.rows[scope].items() if k!="tenant_id"}

    def list(self,p):
        """Return only tickets belonging to the authenticated tenant."""
        base=os.getenv("TICKETING_API_BASE_URL","").rstrip("/")
        if base:
            token=os.getenv("TICKETING_API_TOKEN","")
            if not token:raise RuntimeError("Ticketing API credential is missing")
            try:
                response=httpx.get(f"{base}/v1/tickets",
                    headers={"Authorization":f"Bearer {token}","X-Tenant-ID":p["tenant_id"]},
                    params={"limit":100},timeout=httpx.Timeout(5,connect=2))
                response.raise_for_status()
                data=response.json()
            except (httpx.HTTPError,ValueError) as exc:
                raise RuntimeError("Ticket queue could not be loaded from the configured provider") from exc
            rows=data.get("tickets") if isinstance(data,dict) else data
            if not isinstance(rows,list):
                raise RuntimeError("Invalid ticketing list response")
            return [{
                "id":str(row["id"]),
                "subject":str(row.get("subject") or ""),
                "description":str(row.get("description") or ""),
                "status":str(row.get("status") or "open"),
                "priority":str(row.get("priority") or "normal"),
            } for row in rows if isinstance(row,dict) and row.get("id")]
        from .database import engine,tenant_transaction
        if engine is not None:
            from sqlalchemy import text
            with tenant_transaction(p["tenant_id"],engine) as c:
                rows=c.execute(text("""SELECT id,subject,description,status,priority,created_at
                  FROM support_tickets WHERE tenant_id=:t ORDER BY created_at DESC LIMIT 100"""),
                  {"t":p["tenant_id"]}).mappings().all()
            return [safe_row(row) for row in rows]
        if os.getenv("APP_ENV","development").lower()=="production":
            raise RuntimeError("PostgreSQL or ticketing provider is required")
        with self.lock:
            return [{k:v for k,v in row.items() if k!="tenant_id"}
                    for row in self.rows.values() if row.get("tenant_id")==p["tenant_id"]]

class ApprovalRepository:
    def __init__(self):self.rows={};self.keys={};self.events=[];self.lock=threading.RLock()
    @staticmethod
    def engine():
        from .database import engine
        return engine
    def create(self,t,actor,tool,key,data):
        e=self.engine()
        if e is not None:
            from .database import tenant_transaction
            from sqlalchemy import text
            with tenant_transaction(t,e) as c:
                row=c.execute(text("""INSERT INTO agent_tool_approvals
                  (tenant_id,requested_by_sub,tool_name,input_redacted,idempotency_key,status,expires_at)
                  VALUES (:t,:a,:tool,CAST(:data AS jsonb),:k,'pending',now()+interval '15 minutes')
                  ON CONFLICT (tenant_id,tool_name,idempotency_key) DO NOTHING RETURNING *"""),
                  {"t":t,"a":actor,"tool":tool,"data":json.dumps(data),"k":key}).mappings().first()
                dup=row is None
                if row is None:row=c.execute(text("SELECT * FROM agent_tool_approvals WHERE tenant_id=:t AND tool_name=:tool AND idempotency_key=:k"),
                    {"t":t,"tool":tool,"k":key}).mappings().one()
            return safe_row(row),dup
        scope=(t,tool,key)
        with self.lock:
            if scope in self.keys:return dict(self.rows[self.keys[scope]]),True
            now=datetime.now(timezone.utc);r={"id":str(uuid.uuid4()),"tenant_id":t,"requested_by_sub":actor,
              "approved_by_sub":None,"tool_name":tool,"input_redacted":data,"output_redacted":None,
              "idempotency_key":key,"status":"pending","decision":None,"error_code":None,
              "expires_at":(now+timedelta(minutes=15)).isoformat(),"created_at":now.isoformat()}
            self.rows[r["id"]]=r;self.keys[scope]=r["id"];return dict(r),False
    def get(self,t,i):
        e=self.engine()
        if e is not None:
            from .database import tenant_transaction
            from sqlalchemy import text
            with tenant_transaction(t,e) as c:r=c.execute(text("SELECT * FROM agent_tool_approvals WHERE tenant_id=:t AND id=:i"),{"t":t,"i":i}).mappings().first()
            return safe_row(r) if r else None
        r=self.rows.get(i);return dict(r) if r and r["tenant_id"]==t else None
    def list(self,t):
        e=self.engine()
        if e is not None:
            from .database import tenant_transaction
            from sqlalchemy import text
            with tenant_transaction(t,e) as c:rows=c.execute(text("SELECT * FROM agent_tool_approvals WHERE tenant_id=:t ORDER BY created_at DESC LIMIT 100"),{"t":t}).mappings().all()
            return [safe_row(r) for r in rows]
        return [dict(r) for r in self.rows.values() if r["tenant_id"]==t]
    def decide(self,t,i,actor,decision):
        e=self.engine();status="executing" if decision=="approve" else "rejected"
        if e is not None:
            from .database import tenant_transaction
            from sqlalchemy import text
            with tenant_transaction(t,e) as c:r=c.execute(text("""UPDATE agent_tool_approvals SET status=:s,decision=:d,approved_by_sub=:a,decided_at=now()
              WHERE tenant_id=:t AND id=:i AND status='pending' AND expires_at>now() AND requested_by_sub<>:a RETURNING *"""),
              {"s":status,"d":decision,"a":actor,"t":t,"i":i}).mappings().first()
            return safe_row(r) if r else None
        with self.lock:
            r=self.rows.get(i)
            if not r or r["tenant_id"]!=t or r["status"]!="pending":return None
            if r["requested_by_sub"]==actor:raise PermissionError("Requester cannot approve own action")
            if datetime.fromisoformat(r["expires_at"])<=datetime.now(timezone.utc):r["status"]="expired";return None
            r.update(status=status,decision=decision,approved_by_sub=actor,decided_at=datetime.now(timezone.utc).isoformat());return dict(r)
    def finish(self,t,i,status,output=None,error=None):
        e=self.engine()
        if e is not None:
            from .database import tenant_transaction
            from sqlalchemy import text
            with tenant_transaction(t,e) as c:r=c.execute(text("""UPDATE agent_tool_approvals SET status=:s,output_redacted=CAST(:o AS jsonb),error_code=:e,executed_at=now()
              WHERE tenant_id=:t AND id=:i AND status='executing' RETURNING *"""),
              {"s":status,"o":json.dumps(output) if output is not None else None,"e":error,"t":t,"i":i}).mappings().first()
            return safe_row(r) if r else None
        with self.lock:
            r=self.rows.get(i)
            if not r or r["tenant_id"]!=t or r["status"]!="executing":return None
            r.update(status=status,output_redacted=output,error_code=error,executed_at=datetime.now(timezone.utc).isoformat());return dict(r)
    def audit(self,t,actor,action,tool,outcome,approval=None,metadata=None):
        e=self.engine();data=metadata or {}
        if e is not None:
            from .database import tenant_transaction
            from sqlalchemy import text
            with tenant_transaction(t,e) as c:c.execute(text("""INSERT INTO agent_tool_audit_events
              (tenant_id,actor_sub,action,tool_name,approval_id,outcome,metadata_redacted)
              VALUES (:t,:a,:x,:tool,:i,:o,CAST(:m AS jsonb))"""),
              {"t":t,"a":actor,"x":action,"tool":tool,"i":approval,"o":outcome,"m":json.dumps(data)})
        else:
            with self.lock:self.events.append({"tenant_id":t,"actor_sub":actor,"action":action,"tool_name":tool,
              "approval_id":approval,"outcome":outcome,"metadata_redacted":data,"created_at":datetime.now(timezone.utc).isoformat()})
    def audit_list(self,t):
        e=self.engine()
        if e is not None:
            from .database import tenant_transaction
            from sqlalchemy import text
            with tenant_transaction(t,e) as c:rows=c.execute(text("""SELECT id,actor_sub,action,tool_name,approval_id,outcome,metadata_redacted,created_at
              FROM agent_tool_audit_events WHERE tenant_id=:t ORDER BY created_at DESC LIMIT 100"""),{"t":t}).mappings().all()
            return [safe_row(r) for r in rows]
        return [dict(r) for r in self.events if r["tenant_id"]==t]

class AgentToolService:
    def __init__(self):self.repository=ApprovalRepository();self.customer=CustomerAdapter();self.ticketing=TicketingAdapter()
    def catalog(self,p):
        role=p.get("role");items=[]
        if role in SUPPORT|{"customer"}:items.append({"name":"customer.lookup","operation":"read","approval_required":False,"timeout_seconds":3})
        if role in SUPPORT:items.append({"name":"ticket.create","operation":"write","approval_required":True,"approval_ttl_minutes":15,"timeout_seconds":5})
        return items
    def execute(self,p,req):
        t,a,role=p["tenant_id"],str(p["sub"]),p["role"]
        if req.tool_name=="customer.lookup":
            if role not in SUPPORT|{"customer"}:raise PermissionError("Tool not permitted")
            try:args=CustomerLookup.model_validate(req.arguments)
            except ValidationError as e:raise ValueError("Tool arguments failed schema validation") from e
            if role=="customer" and args.customer_id not in (p.get("customer_ids") or ([p.get("customer_id")] if p.get("customer_id") else [])):
                self.repository.audit(t,a,"tool.denied",req.tool_name,"denied",metadata={"reason":"customer_link_missing"})
                raise PermissionError("Customer access denied")
            result=self.customer.lookup(p,args.customer_id)
            if result is None:raise LookupError("Customer not found")
            self.repository.audit(t,a,"tool.executed",req.tool_name,"success",metadata={"customer_id":args.customer_id})
            return {"status":"succeeded","tool_name":req.tool_name,"result":result}
        if req.tool_name=="ticket.create":
            if role not in SUPPORT:raise PermissionError("Tool not permitted")
            try:args=TicketCreate.model_validate(req.arguments)
            except ValidationError as e:raise ValueError("Tool arguments failed schema validation") from e
            if not req.idempotency_key:raise ValueError("Idempotency key required for write tool")
            if self.customer.lookup(p,args.customer_id) is None:raise LookupError("Customer not found")
            data=args.model_dump();data["subject"]=redact(args.subject);data["description"]=redact(args.description)
            approval,duplicate=self.repository.create(t,a,req.tool_name,req.idempotency_key,data)
            self.repository.audit(t,a,"tool.approval_requested",req.tool_name,"requested",approval["id"],
                                  {"idempotency_key":req.idempotency_key,"duplicate":duplicate})
            return {"status":approval["status"],"approval":approval,"duplicate":duplicate}
        raise LookupError("Tool is not in the registered allow-list")
    def decide(self,p,i,decision):
        t,a,role=p["tenant_id"],str(p["sub"]),p["role"]
        if role!="tenant_admin":raise PermissionError("Only tenant administrator can approve tool writes")
        old=self.repository.get(t,i)
        if not old:raise LookupError("Approval request not found")
        if old["requested_by_sub"]==a:raise PermissionError("Requester cannot approve own action")
        row=self.repository.decide(t,i,a,decision)
        if not row:raise RuntimeError("Approval is no longer pending or has expired")
        self.repository.audit(t,a,"tool.approval_decided",row["tool_name"],"success",i,{"decision":decision})
        if decision=="reject":return {"status":"rejected","approval_id":i}
        try:ticket=self.ticketing.create(p,row["input_redacted"],row["idempotency_key"])
        except Exception as e:
            self.repository.finish(t,i,"failed",error=type(e).__name__)
            self.repository.audit(t,a,"tool.execution_failed",row["tool_name"],"failure",i,{"error_code":type(e).__name__})
            raise RuntimeError("Approved action failed; reconcile downstream state before retrying") from e
        finished=self.repository.finish(t,i,"succeeded",output=ticket)
        self.repository.audit(t,a,"tool.executed",row["tool_name"],"success",i,{"ticket_id":ticket["id"]})
        return {"status":"succeeded","approval_id":i,"ticket":ticket,"approval":finished}
tool_service=AgentToolService()
