import os

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .demo_data import CUSTOMERS, USERS
from .knowledge.pipeline import knowledge_pipeline
from .knowledge.async_upload import queue_upload
from .rag import answer
from .orchestration import run_rag_workflow
from .security import current_principal, demo_auth_enabled, issue_token
from .agent_tools import ApprovalDecision, ToolRequest, tool_service
from .telemetry import configure_tracing, log_request, metrics, traced_span

configure_tracing()

app = FastAPI(title="Customer Support Knowledge Assistant API", version="0.3.0",
              description="Synthetic-data demo API with optional PostgreSQL/pgvector knowledge persistence.")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"],
                   allow_credentials=False, allow_methods=["GET", "POST", "DELETE"],
                   allow_headers=["Authorization", "Content-Type", "Idempotency-Key"])
MAX_UPLOAD_BYTES = 10 * 1024 * 1024

@app.middleware("http")
async def observe_http_requests(request, call_next):
    import re
    import time
    from uuid import uuid4

    supplied = request.headers.get("X-Request-ID", "")
    request_id = supplied if re.fullmatch(r"[A-Za-z0-9._-]{1,64}", supplied) else str(uuid4())
    started = time.perf_counter()
    status_code = 500
    try:
        with traced_span("http.server", {"http.request.method": request.method, "app.request_id": request_id}) as span:
            response = await call_next(request)
            status_code = response.status_code
            response.headers["X-Request-ID"] = request_id
            route_obj = request.scope.get("route")
            route = getattr(route_obj, "path", "/unmatched")
            if span is not None:
                span.set_attribute("http.route", route if isinstance(route, str) else "/unmatched")
                span.set_attribute("http.response.status_code", status_code)
            return response
    finally:
        duration = time.perf_counter() - started
        route_obj = request.scope.get("route")
        route = getattr(route_obj, "path", "/unmatched")
        if not isinstance(route, str) or len(route) > 120:
            route = "/unmatched"
        metrics.observe_http(request.method, route, status_code, duration)
        log_request(request_id, request.method, route, status_code, duration)


class LoginRequest(BaseModel):
    email: str
    password: str


class ChatRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    limit: int = Field(default=5, ge=1, le=20)


class TicketRequest(BaseModel):
    customer_id: str = Field(min_length=3, max_length=160)
    subject: str = Field(min_length=4, max_length=160)
    description: str = Field(min_length=8, max_length=3000)


@app.get("/health")
def health():
    from .database import engine
    return {"status": "ok", "mode": "synthetic-demo",
            "knowledge_storage": "postgresql" if knowledge_pipeline.store is not None else "in-memory-demo",
            "database_configured": engine is not None}


@app.get("/auth/me")
def authenticated_profile(principal: dict = Depends(current_principal)):
    """Return server-resolved identity and membership details for the browser client."""
    return {"sub": principal["sub"], "email": principal.get("email", principal["sub"]),
            "role": principal["role"], "tenant_id": principal["tenant_id"]}


@app.post("/auth/demo-login")
def demo_login(payload: LoginRequest):
    if not demo_auth_enabled():
        raise HTTPException(status_code=404, detail="Demo login is disabled outside local development/test mode or when OIDC is configured")
    user = USERS.get(payload.email.lower())
    if not user or user["password"] != payload.password:
        raise HTTPException(status_code=401, detail="Invalid demo credentials")
    claims = {k: v for k, v in user.items() if k != "password"}
    claims["email"] = payload.email.lower()
    return {"access_token": issue_token(claims), "token_type": "bearer",
            "profile": {"email": payload.email.lower(), "role": user["role"],
                        "tenant_id": user["tenant_id"]}}


@app.post("/knowledge/documents", status_code=201)
async def upload_knowledge_document(file: UploadFile = File(...),
                                    principal: dict = Depends(current_principal)):
    if principal.get("role") not in {"tenant_admin", "support_agent"}:
        raise HTTPException(status_code=403, detail="Only support staff can upload knowledge documents")
    filename = file.filename or ""
    if not filename.lower().endswith((".pdf", ".docx")):
        raise HTTPException(status_code=415, detail="Only PDF and DOCX files are supported")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Maximum upload size is 10 MB")
    try:
        if os.getenv("S3_BUCKET"):
            return queue_upload(principal["tenant_id"], filename, content)
        return knowledge_pipeline.ingest(principal["tenant_id"], filename, content)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/knowledge/documents/async", status_code=202)
async def queue_knowledge_document(file: UploadFile = File(...),
                                  principal: dict = Depends(current_principal)):
    if principal.get("role") not in {"tenant_admin", "support_agent"}:
        raise HTTPException(status_code=403, detail="Only support staff can upload knowledge documents")
    if not os.getenv("S3_BUCKET"):
        raise HTTPException(status_code=503, detail="Private object storage is not configured")
    filename = file.filename or ""
    if not filename.lower().endswith((".pdf", ".docx")):
        raise HTTPException(status_code=415, detail="Only PDF and DOCX files are supported")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Maximum upload size is 10 MB")
    try:
        return queue_upload(principal["tenant_id"], filename, content)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Upload could not be queued") from exc


@app.get("/knowledge/documents")
def list_knowledge_documents(principal: dict = Depends(current_principal)):
    role = principal.get("role", "customer")
    if role not in {"tenant_admin", "support_agent"}:
        raise HTTPException(status_code=403, detail="Document library access is restricted to support staff")
    return {"documents": knowledge_pipeline.list_documents(principal["tenant_id"], role),
            "storage": "postgresql" if knowledge_pipeline.store is not None else "in-memory-demo"}


@app.delete("/knowledge/documents/{document_id}")
def delete_knowledge_document(document_id: str, principal: dict = Depends(current_principal)):
    if principal.get("role") not in {"tenant_admin", "support_agent"}:
        raise HTTPException(status_code=403, detail="Only support staff can delete knowledge documents")
    try:
        deleted = knowledge_pipeline.delete_document(principal["tenant_id"], document_id)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Document deletion failed") from exc
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"document_id": document_id, "status": "deleted"}


@app.post("/knowledge/search")
def search_knowledge(payload: KnowledgeSearchRequest,
                     principal: dict = Depends(current_principal)):
    role = principal.get("role", "customer")
    if role not in {"tenant_admin", "support_agent"}:
        raise HTTPException(status_code=403, detail="Knowledge search is restricted to support staff")
    try:
        hits = knowledge_pipeline.search(principal["tenant_id"], payload.query,
                                         payload.limit, role_code=role)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"query": payload.query, "results": hits,
            "retrieval_mode": "hybrid" if hits and all(hit.get("dense_rank") for hit in hits)
            else "sparse-fallback",
            "storage": "postgresql" if knowledge_pipeline.store is not None else "in-memory-demo"}


@app.post("/chat")
def chat(payload: ChatRequest, principal: dict = Depends(current_principal)):
    try:
        result = run_rag_workflow(
            payload.question,
            principal["tenant_id"],
            role_code=principal["role"],
        )
    except Exception as exc:
        raise HTTPException(status_code=503, detail="RAG workflow could not complete") from exc
    return {"conversation_id": "demo-" + principal["sub"], **result}


@app.get("/customers/{customer_id}")
def customer_context(customer_id: str, principal: dict = Depends(current_principal)):
    if principal["role"] == "customer":
        allowed = principal.get("customer_ids")
        if allowed is None:
            allowed = [principal.get("customer_id")]
        if customer_id not in allowed:
            raise HTTPException(status_code=403, detail="Customer access denied")

    if principal.get("identity_provider"):
        from sqlalchemy import text
        from sqlalchemy.exc import SQLAlchemyError
        from .database import engine, tenant_transaction

        if engine is None:
            raise HTTPException(status_code=503, detail="Customer database is unavailable")
        try:
            with tenant_transaction(principal["tenant_id"], engine) as connection:
                customer = connection.execute(
                    text("""SELECT external_ref, full_name FROM customers
                             WHERE tenant_id=:tenant_id AND external_ref=:customer_id
                               AND status='active'"""),
                    {"tenant_id": principal["tenant_id"], "customer_id": customer_id},
                ).mappings().first()
        except SQLAlchemyError as exc:
            raise HTTPException(status_code=503, detail="Customer lookup failed") from exc
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found")
        return {"customer_id": customer["external_ref"], "name": customer["full_name"]}

    customer = CUSTOMERS.get(customer_id)
    if not customer or customer["tenant_id"] != principal["tenant_id"]:
        raise HTTPException(status_code=404, detail="Customer not found")
    return {"customer_id": customer_id, **customer}


@app.post("/tickets", status_code=202)
def create_ticket(payload: TicketRequest, principal: dict = Depends(current_principal),
                  idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
    """Compatibility endpoint; all ticket writes enter the governed approval workflow."""
    from fastapi.responses import JSONResponse

    if not idempotency_key or len(idempotency_key) < 12:
        raise HTTPException(status_code=400, detail="A valid Idempotency-Key header is required")
    request = ToolRequest(
        tool_name="ticket.create",
        arguments=payload.model_dump(),
        idempotency_key=idempotency_key,
    )
    try:
        result = tool_service.execute(principal, request)
        return JSONResponse(status_code=202, content=result)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Ticket request could not be submitted") from exc


@app.get("/tickets")
def list_tickets(principal: dict = Depends(current_principal)):
    if principal.get("role") not in {"support_agent", "tenant_admin"}:
        raise HTTPException(status_code=403, detail="Ticket queue is restricted to support staff")
    try:
        return {"tickets": tool_service.ticketing.list(principal)}
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Ticket queue is temporarily unavailable") from exc

@app.get("/agent/tools")
def list_agent_tools(principal: dict = Depends(current_principal)):
    return {"tools": tool_service.catalog(principal)}


@app.post("/agent/tools/execute")
def execute_agent_tool(payload: ToolRequest, principal: dict = Depends(current_principal),
                       idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
    from fastapi.responses import JSONResponse
    if idempotency_key:
        payload = payload.model_copy(update={"idempotency_key": idempotency_key})
    try:
        result = tool_service.execute(principal, payload)
        return JSONResponse(status_code=202 if result.get("status") == "pending" else 200,
                            content=result)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Agent tool is temporarily unavailable") from exc


@app.get("/agent/approvals")
def list_agent_approvals(principal: dict = Depends(current_principal)):
    if principal.get("role") not in {"tenant_admin", "support_agent"}:
        raise HTTPException(status_code=403, detail="Approval queue is restricted to support staff")
    return {"approvals": tool_service.repository.list(principal["tenant_id"])}


@app.post("/agent/approvals/{approval_id}/decision")
def decide_agent_approval(approval_id: str, payload: ApprovalDecision,
                          principal: dict = Depends(current_principal)):
    try:
        return tool_service.decide(principal, approval_id, payload.decision)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/agent/audit")
def list_agent_tool_audit(principal: dict = Depends(current_principal)):
    if principal.get("role") != "tenant_admin":
        raise HTTPException(status_code=403, detail="Tool audit is restricted to tenant administrators")
    return {"events": tool_service.repository.audit_list(principal["tenant_id"])}

@app.get("/metrics")
def internal_prometheus_metrics():
    """Internal-only scrape endpoint; reverse proxy must not expose it publicly."""
    from fastapi.responses import PlainTextResponse
    return PlainTextResponse(metrics.render_prometheus(), media_type="text/plain; version=0.0.4")


@app.get("/ops/metrics")
def operational_metrics(principal: dict = Depends(current_principal)):
    from fastapi.responses import PlainTextResponse
    if principal.get("role") != "tenant_admin":
        raise HTTPException(status_code=403, detail="Operational metrics are restricted to tenant administrators")
    return PlainTextResponse(metrics.render_prometheus(), media_type="text/plain; version=0.0.4")
