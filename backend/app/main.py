from uuid import uuid4
from fastapi import FastAPI, Depends, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from .demo_data import USERS, CUSTOMERS
from .security import issue_token, current_principal
from .rag import answer

app = FastAPI(title="Customer Support Knowledge Assistant API", version="0.1.0",
              description="Synthetic-data demo API. In-memory storage; not production persistence.")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"],
                   allow_credentials=False, allow_methods=["GET","POST"], allow_headers=["Authorization","Content-Type","Idempotency-Key"])
tickets: dict[str, dict] = {}
idempotency: dict[str, str] = {}

class LoginRequest(BaseModel):
    email: str
    password: str

class ChatRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)

class TicketRequest(BaseModel):
    subject: str = Field(min_length=4, max_length=160)
    description: str = Field(min_length=8, max_length=3000)

@app.get("/health")
def health():
    return {"status":"ok","mode":"synthetic-demo","persistence":"in-memory"}

@app.post("/auth/demo-login")
def demo_login(payload: LoginRequest):
    user = USERS.get(payload.email.lower())
    if not user or user["password"] != payload.password:
        raise HTTPException(status_code=401, detail="Invalid demo credentials")
    claims = {k:v for k,v in user.items() if k != "password"}
    return {"access_token":issue_token(claims),"token_type":"bearer",
            "profile":{"email":payload.email.lower(),"role":user["role"],"tenant_id":user["tenant_id"]}}

@app.post("/chat")
def chat(payload: ChatRequest, principal: dict = Depends(current_principal)):
    result = answer(payload.question, principal["tenant_id"])
    return {"conversation_id":"demo-" + principal["sub"], **result}

@app.get("/customers/{customer_id}")
def customer_context(customer_id: str, principal: dict = Depends(current_principal)):
    customer = CUSTOMERS.get(customer_id)
    if not customer or customer["tenant_id"] != principal["tenant_id"]:
        raise HTTPException(status_code=404, detail="Customer not found")
    if principal["role"] == "customer" and principal.get("customer_id") != customer_id:
        raise HTTPException(status_code=403, detail="Customer access denied")
    return {"customer_id":customer_id, **customer}

@app.post("/tickets", status_code=201)
def create_ticket(payload: TicketRequest, principal: dict = Depends(current_principal),
                  idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
    if principal["role"] not in {"support_agent","tenant_admin"}:
        raise HTTPException(status_code=403, detail="Only support staff can create escalation tickets")
    if not idempotency_key or len(idempotency_key) < 12:
        raise HTTPException(status_code=400, detail="A valid Idempotency-Key header is required")
    scoped_key = principal["tenant_id"] + ":" + idempotency_key
    if scoped_key in idempotency:
        return {"ticket":tickets[idempotency[scoped_key]],"duplicate":True}
    ticket_id = "TCK-" + uuid4().hex[:8].upper()
    ticket = {"id":ticket_id,"tenant_id":principal["tenant_id"],"subject":payload.subject,
              "description":payload.description,"status":"open"}
    tickets[ticket_id] = ticket
    idempotency[scoped_key] = ticket_id
    return {"ticket":ticket,"duplicate":False}
