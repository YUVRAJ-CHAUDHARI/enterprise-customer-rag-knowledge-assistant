import {useEffect, useRef, useState, type FormEvent} from "react";
import {oidcManager} from "./oidc";
import {Activity, AlertCircle, BookOpen, Bot, Check, ChevronRight, CircleHelp, FileText, Headphones, LayoutDashboard, LifeBuoy, LockKeyhole, LogOut, MessageSquare, Plus, RefreshCw, Send, ShieldCheck, Sparkles, Ticket, Trash2, Upload, UserRound, Users, X} from "lucide-react";

const API = import.meta.env.VITE_API_URL || "http://localhost:8000";
type Page = "overview" | "conversations" | "knowledge" | "customers" | "escalations" | "approvals" | "audit";
type Profile = {email:string;role:string;tenant_id:string};
type Citation = {document_id:string;title:string;version?:number;section?:string;score?:number;page_number?:number;chunk_id?:string};
type Message = {role:"user"|"assistant";text:string;citations?:Citation[];abstained?:boolean;reason?:string;workflow?:string;evaluation?:{all_claims_supported?:boolean;claim_coverage?:number}};
type Document = {id?:string;document_id?:string;filename?:string;title?:string;version?:number;version_number?:number;chunk_count?:number;status?:string;created_at?:string};
type Ticket = {id:string;subject:string;description?:string;status:string};
type Approval = {id:string;tool_name:string;status:string;requested_by_sub:string;expires_at?:string;input_redacted?:Record<string,unknown>;decision?:string};
type AuditEvent = {id?:string;action:string;tool_name?:string;outcome:string;created_at?:string;metadata_redacted?:Record<string,unknown>};

async function callApi(path:string, token:string, options:RequestInit = {}) {
  const headers = new Headers(options.headers || {});
  if (token) headers.set("Authorization", "Bearer " + token);
  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) headers.set("Content-Type","application/json");
  const response = await fetch(API + path, {...options,headers});
  const type = response.headers.get("content-type") || "";
  const body = type.includes("application/json") ? await response.json() : await response.text();
  if (!response.ok) {
    const message = typeof body === "object" && body ? (body.detail || "Request failed") : "Request failed (" + response.status + ")";
    throw new Error(String(message));
  }
  return body;
}
const pageLabels:Record<Page,string> = {overview:"Overview",conversations:"Conversations",knowledge:"Knowledge base",customers:"Customers",escalations:"Escalations",approvals:"Agent approvals",audit:"Audit & access"};

function sumMetric(text:string, name:string):number {
  return text.split(/\r?\n/).reduce((total,line)=>{
    if(!line.startsWith(name+"{")&&!line.startsWith(name+" "))return total;
    const match=line.match(/\s(-?\d+(?:\.\d+)?(?:e[+-]?\d+)?)$/i);
    return total+(match?Number(match[1]):0);
  },0);
}


export default function App(){
  const [token,setToken]=useState("");
  const [oidcSession,setOidcSession]=useState(false);
  const oidcBootstrapPromise=useRef<Promise<void>|null>(null);
  const [profile,setProfile]=useState<Profile|null>(null);
  const [email,setEmail]=useState("agent@northstar.demo");
  const [password,setPassword]=useState("northstar-demo");
  const [page,setPage]=useState<Page>("overview");
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const [documents,setDocuments]=useState<Document[]>([]);
  const [approvals,setApprovals]=useState<Approval[]>([]);
  const [tickets,setTickets]=useState<Ticket[]>([]);
  const [audit,setAudit]=useState<AuditEvent[]>([]);
  const [messages,setMessages]=useState<Message[]>([{role:"assistant",text:"Welcome. Ask a product or troubleshooting question and I will show the evidence and workflow outcome returned by the API."}]);
  const [question,setQuestion]=useState("");
  const [file,setFile]=useState<File|null>(null);
  const [customerId,setCustomerId]=useState("customer-maya");
  const [customer,setCustomer]=useState<Record<string,unknown>|null>(null);
  const [ticketSubject,setTicketSubject]=useState("SSO access issue");
  const [ticketDescription,setTicketDescription]=useState("Customer cannot complete single sign-on.");
  const [metricsText,setMetricsText]=useState("");

  async function loadWorkspace(access:string, role:string){
    const tasks:[string,(value:any)=>void][]=[
      ["/knowledge/documents",d=>setDocuments(d.documents||[])],
      ["/agent/approvals",d=>setApprovals(d.approvals||[])],
      ["/tickets",d=>setTickets(d.tickets||[])]
    ];
    await Promise.all(tasks.map(async ([path,setter])=>{
      try{setter(await callApi(path,access));}catch{/* role-restricted panels stay empty */}
    }));
    if(role==="tenant_admin"){
      try{const rows=await callApi("/agent/audit",access);setAudit(rows.events||[]);}catch{/* show no audit data on failure */}
      try{setMetricsText(await callApi("/ops/metrics",access));}catch{/* metrics are optional until first scrape */}
    }
  }

  useEffect(()=>{
    if(!oidcManager)return;
    // React StrictMode replays effects during development. Share one bootstrap
    // promise instead of cancelling the first run and suppressing the replay.
    if(!oidcBootstrapPromise.current){
      oidcBootstrapPromise.current=(async()=>{
        try{
          const isCallback=window.location.pathname==="/auth/callback";
          const user=isCallback?await oidcManager.signinCallback():await oidcManager.getUser();
          if(isCallback)window.history.replaceState({},document.title,"/");
          if(!user||user.expired)return;
          const me=await callApi("/auth/me",user.access_token);
          setToken(user.access_token);setProfile(me);setOidcSession(true);setPage("overview");
          await loadWorkspace(user.access_token,me.role);
        }catch(err){setError(err instanceof Error?err.message:"Single sign-on failed.");}
      })();
    }
  },[]);

  async function login(event:FormEvent){
    event.preventDefault();setBusy(true);setError("");setNotice("");
    try{
      if(oidcManager){await oidcManager.signinRedirect();return;}
      const response=await fetch(API+"/auth/demo-login",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({email,password})});
      const data=await response.json();if(!response.ok)throw new Error(data.detail||"Sign-in failed");
      setToken(data.access_token);setProfile(data.profile);setPage("overview");
      await loadWorkspace(data.access_token,data.profile.role);
      setNotice("Signed in to the synthetic demo workspace.");
    }catch(err){setError(err instanceof Error?err.message:"Sign-in failed");}
    finally{setBusy(false);}
  }

  function logout(){const shouldEndOidc=oidcSession;setOidcSession(false);setToken("");setProfile(null);setCustomer(null);setCustomerId("customer-maya");setDocuments([]);setApprovals([]);setTickets([]);setAudit([]);setMetricsText("");setMessages([{role:"assistant",text:"Welcome. Ask a product or troubleshooting question and I will show the evidence and workflow outcome returned by the API."}]);setQuestion("");setFile(null);setPage("overview");setNotice("");setError("");if(shouldEndOidc&&oidcManager){void oidcManager.signoutRedirect();}}
  async function refresh(){
    if(!token||!profile)return;setBusy(true);setError("");
    try{await loadWorkspace(token,profile.role);setNotice("Workspace data refreshed.");}
    catch(err){setError(err instanceof Error?err.message:"Refresh failed");}
    finally{setBusy(false);}
  }
  async function ask(text=question){
    if(!text.trim()||!token)return;
    setMessages(old=>[...old,{role:"user",text}]);setQuestion("");setBusy(true);setError("");setNotice("");
    try{
      const result=await callApi("/chat",token,{method:"POST",body:JSON.stringify({question:text})});
      setMessages(old=>[...old,{role:"assistant",text:result.answer||"The assistant returned no answer.",citations:result.citations||[],abstained:!!result.abstained,reason:result.reason,workflow:result.workflow,evaluation:result.evaluation}]);
    }catch(err){setError(err instanceof Error?err.message:"The question could not be processed.");}
    finally{setBusy(false);}
  }
  async function uploadDocument(event:FormEvent){
    event.preventDefault();if(!file)return;setBusy(true);setError("");setNotice("");
    try{await callApi("/knowledge/documents",token,{method:"POST",body:(()=>{const data=new FormData();data.append("file",file);return data;})()});setFile(null);await loadWorkspace(token,profile?.role||"");setNotice("Knowledge document uploaded and processed.");}
    catch(err){setError(err instanceof Error?err.message:"Upload failed.");}
    finally{setBusy(false);}
  }
  async function deleteDocument(document:Document){
    const id=document.document_id||document.id;if(!id)return;
    if(!window.confirm("Delete this document and its indexed content?"))return;
    setBusy(true);setError("");
    try{await callApi("/knowledge/documents/"+encodeURIComponent(id),token,{method:"DELETE"});await loadWorkspace(token,profile?.role||"");setNotice("Document deleted.");}
    catch(err){setError(err instanceof Error?err.message:"Delete failed.");}
    finally{setBusy(false);}
  }
  async function loadCustomer(event:FormEvent){
    event.preventDefault();setBusy(true);setError("");setCustomer(null);
    try{setCustomer(await callApi("/customers/"+encodeURIComponent(customerId),token));}
    catch(err){setError(err instanceof Error?err.message:"Customer lookup failed.");}
    finally{setBusy(false);}
  }
  async function createTicket(event:FormEvent){
    event.preventDefault();setBusy(true);setError("");setNotice("");
    const key="ui-escalation-"+(typeof crypto!=="undefined"&&"randomUUID"in crypto?crypto.randomUUID():String(Date.now()));
    try{
      const result=await callApi("/tickets",token,{method:"POST",headers:{"Idempotency-Key":key},body:JSON.stringify({customer_id:customerId,subject:ticketSubject,description:ticketDescription})});
      await loadWorkspace(token,profile?.role||"");setNotice("Escalation submitted for tenant-admin approval: "+result.approval.id);
    }catch(err){setError(err instanceof Error?err.message:"Escalation failed.");}
    finally{setBusy(false);}
  }
  async function decide(id:string,decision:"approve"|"reject"){
    setBusy(true);setError("");setNotice("");
    try{await callApi("/agent/approvals/"+encodeURIComponent(id)+"/decision",token,{method:"POST",body:JSON.stringify({decision})});await loadWorkspace(token,profile?.role||"");setNotice("Approval marked "+decision+"d.");}
    catch(err){setError(err instanceof Error?err.message:"Approval action failed.");}
    finally{setBusy(false);}
  }

  if(!token)return <main className="login-v2"><form className="login-card-v2" onSubmit={login}>
    <div className="brand-mark-v2"><Sparkles size={21}/></div><p className="eyebrow-v2">NORTHSTAR CLOUD · SUPPORT</p><h1>Welcome back</h1><p className="muted-v2">Sign in to the synthetic enterprise support workspace.</p>
    {oidcManager?<p className="muted-v2">Authenticate with the configured OpenID Connect identity provider.</p>:<>
      <label>Email address<input autoComplete="username" type="email" value={email} onChange={e=>setEmail(e.target.value)} required/></label>
      <label>Password<input autoComplete="current-password" type="password" value={password} onChange={e=>setPassword(e.target.value)} required/></label>
    </>}
    {error&&<p className="error-v2" role="alert">{error}</p>}<button className="primary-v2" disabled={busy}>{busy?"Signing in…":oidcManager?"Continue with single sign-on":"Open support workspace"}</button>
    {!oidcManager&&<><p className="hint-v2">Demo agent: agent@northstar.demo / northstar-demo</p><p className="hint-v2">Tenant admin: admin@northstar.demo / northstar-admin</p></>}
  </form></main>;

  const pending=approvals.filter(item=>item.status==="pending").length;
  const openTickets=tickets.filter(item=>item.status==="open").length;
  const httpRequests=sumMetric(metricsText,"app_http_requests_total");
  const httpCount=sumMetric(metricsText,"app_http_request_duration_seconds_count");
  const httpDuration=sumMetric(metricsText,"app_http_request_duration_seconds_sum");
  const averageLatencyMs=httpCount?httpDuration/httpCount*1000:0;
  const llmCalls=sumMetric(metricsText,"app_llm_requests_total");
  const totalTokens=sumMetric(metricsText,"app_llm_tokens_total");
  const estimatedCost=sumMetric(metricsText,"app_llm_estimated_cost_usd_total");

  const nav=(key:Page,icon:React.ReactNode)=><button className={"nav-item-v2 "+(page===key?"active":"")} aria-label={pageLabels[key]} onClick={()=>setPage(key)} aria-current={page===key?"page":undefined}>{icon}<span>{pageLabels[key]}</span><ChevronRight size={14}/></button>;

  return <div className="shell-v2">
    <aside className="rail-v2">
      <div className="brand-v2"><div className="brand-mark-v2"><Sparkles size={18}/></div><span>northstar<small>SUPPORT PLATFORM</small></span></div>
      <div className="tenant-v2"><div className="tenant-avatar-v2">N</div><div><b>Northstar Cloud</b><small>Tenant workspace</small></div></div>
      <p className="nav-heading-v2">WORKSPACE</p>
      <nav aria-label="Workspace navigation">{nav("overview",<LayoutDashboard/>)}{nav("conversations",<MessageSquare/>)}{nav("knowledge",<BookOpen/>)}{nav("customers",<Users/>)}{nav("escalations",<Ticket/>)}{nav("approvals",<ShieldCheck/>)}</nav>
      <p className="nav-heading-v2">GOVERNANCE</p><nav aria-label="Governance navigation">{profile?.role==="tenant_admin"&&nav("audit",<Activity/>)}</nav>
      <div className="profile-v2"><div className="profile-avatar-v2"><UserRound size={16}/></div><div><b>{profile?.email}</b><small>{profile?.role} · authenticated</small></div><button aria-label="Sign out" title="Sign out" onClick={logout}><LogOut size={16}/></button></div>
    </aside>
    <main className="workspace-main-v2">
      <header className="topbar-v2"><div><p className="eyebrow-v2">NORTHSTAR / {pageLabels[page].toUpperCase()}</p><h1>{pageLabels[page]}</h1><p className="muted-v2">Tenant-scoped support operations with evidence and controlled actions.</p></div><div className="top-actions-v2"><span className="role-pill-v2"><LockKeyhole size={13}/>{profile?.role}</span><button className="secondary-v2" onClick={refresh} disabled={busy}><RefreshCw size={14}/> Refresh</button></div></header>
      {error&&<div className="alert-v2" role="alert"><AlertCircle size={16}/>{error}<button onClick={()=>setError("")} aria-label="Dismiss error"><X size={14}/></button></div>}
      {notice&&<div className="notice-v2" role="status"><Check size={15}/>{notice}<button onClick={()=>setNotice("")} aria-label="Dismiss notice"><X size={14}/></button></div>}

      {page==="overview"&&<section>
        <div className="metric-grid-v2">
          <div className="metric-card-v2"><span>KNOWLEDGE DOCUMENTS</span><b>{documents.length}</b><small>Available to this tenant</small></div>
          <div className="metric-card-v2"><span>PENDING APPROVALS</span><b>{pending}</b><small>Human review queue</small></div>
          <div className="metric-card-v2"><span>OPEN ESCALATIONS</span><b>{openTickets}</b><small>Demo ticket queue</small></div>
          <div className="metric-card-v2"><span>SESSION MESSAGES</span><b>{messages.length}</b><small>Current browser session only</small></div>
        </div>
        <div className="overview-grid-v2">
          <div className="surface-v2"><div className="surface-heading-v2"><div><h2>Knowledge assistant</h2><p>Ask a question to see workflow status, evidence and citations.</p></div><Bot/></div>
            <form className="ask-form-v2" onSubmit={e=>{e.preventDefault();setPage("conversations");ask();}}><input value={question} onChange={e=>setQuestion(e.target.value)} placeholder="Ask a product or troubleshooting question…" aria-label="Ask the knowledge assistant"/><button disabled={busy||!question.trim()}><Send size={16}/> Ask</button></form>
            <div className="quick-prompts-v2"><button onClick={()=>{setPage("conversations");ask("How do I enable SSO for my workspace?");}}>How do I enable SSO?</button><button onClick={()=>{setPage("conversations");ask("Users receive an invalid SAML response. What should I check?");}}>Troubleshoot SAML</button><button onClick={()=>{setPage("conversations");ask("Will biometric login launch next quarter?");}}>Test abstention</button></div>
          </div>
          <div className="surface-v2"><div className="surface-heading-v2"><div><h2>System governance</h2><p>Controls enforced by the API.</p></div><ShieldCheck/></div>
            <ul className="governance-list-v2"><li><Check/>Tenant-scoped authentication and retrieval</li><li><Check/>Citation provenance validation</li><li><Check/>Abstention when evidence is insufficient</li><li><Check/>Human approval for write tools</li><li><Check/>Redacted operational telemetry</li></ul>
          </div>
        </div>
        <div className="surface-v2"><div className="surface-heading-v2"><div><h2>Recent assistant activity</h2><p>Latest interactions in this browser session.</p></div><button className="text-action-v2" onClick={()=>setPage("conversations")}>Open conversations <ChevronRight size={14}/></button></div>
          {messages.slice(-3).reverse().map((m,i)=><div className="activity-row-v2" key={i}><span className={"activity-dot-v2 "+(m.abstained?"warning":"")}></span><div><b>{m.role==="user"?"Question":"Assistant response"}</b><p>{m.text}</p></div><small>{m.abstained?"Abstained":m.citations?.length?"Cited":"Session"}</small></div>)}
        </div>
      </section>}

      {page==="conversations"&&<section className="surface-v2">
        <div className="surface-heading-v2"><div><h2>Support conversation</h2><p>Answers show source provenance and workflow decisions. No numeric confidence score is fabricated.</p></div><Bot/></div>
        <div className="conversation-v2" aria-live="polite">{messages.map((m,i)=><article className={"message-v2 "+m.role} key={i}><div className="message-avatar-v2">{m.role==="assistant"?<Bot size={16}/>:<UserRound size={16}/>}</div><div className="message-content-v2"><div className="message-meta-v2"><b>{m.role==="assistant"?"Knowledge assistant":"You"}</b>{m.workflow&&<span>{m.workflow}</span>}</div><p>{m.text}</p>
          {m.abstained&&<div className="abstention-v2"><AlertCircle size={14}/><span>Abstained · {m.reason||"insufficient evidence"}. Escalate for human review if needed.</span></div>}
          {!m.abstained&&m.evaluation?.all_claims_supported&&<div className="grounded-v2"><ShieldCheck size={14}/>Claim-support check passed</div>}
          {m.citations&&m.citations.length>0&&<div className="citation-list-v2"><b><BookOpen size={13}/> SOURCE EVIDENCE</b>{m.citations.map((c,j)=><div className="citation-v2" key={c.chunk_id||c.document_id+j}><FileText size={15}/><div><b>{c.title} {c.version?"· v"+c.version:""}</b><small>{c.section||"Source section"}{c.page_number?" · page "+c.page_number:""}</small></div><span>{typeof c.score==="number"?"score "+c.score.toFixed(3):"cited"}</span></div>)}</div>}
        </div></article>)}</div>
        <form className="ask-form-v2" onSubmit={e=>{e.preventDefault();ask();}}><input value={question} onChange={e=>setQuestion(e.target.value)} placeholder="Ask a follow-up question…" aria-label="Follow-up question"/><button disabled={busy||!question.trim()}><Send size={16}/> Send</button></form>
      </section>}

      {page==="knowledge"&&<section className="surface-v2"><div className="surface-heading-v2"><div><h2>Knowledge management</h2><p>Upload, inspect and remove tenant-scoped PDF/DOCX sources.</p></div><BookOpen/></div>
        <form className="upload-form-v2" onSubmit={uploadDocument}><label>Choose a PDF or DOCX<input type="file" accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" onChange={e=>setFile(e.target.files?.[0]||null)}/></label><button disabled={busy||!file}><Upload size={15}/> Upload document</button></form>
        <div className="table-wrap-v2"><table><thead><tr><th>Document</th><th>Version</th><th>Chunks</th><th>Status</th><th>Action</th></tr></thead><tbody>{documents.map((doc,i)=><tr key={doc.document_id||doc.id||i}><td><b>{doc.filename||doc.title||"Knowledge document"}</b><small>{doc.document_id||doc.id||"ID unavailable"}</small></td><td>{doc.version_number||doc.version||"—"}</td><td>{doc.chunk_count??"—"}</td><td><span className="status-pill-v2">{doc.status||"indexed"}</span></td><td><button className="danger-icon-v2" onClick={()=>deleteDocument(doc)} aria-label={"Delete "+(doc.filename||doc.title||"document")}><Trash2 size={15}/></button></td></tr>)}</tbody></table>{documents.length===0&&<p className="empty-v2">No documents are available in this tenant yet.</p>}</div>
      </section>}

      {page==="customers"&&<section className="surface-v2"><div className="surface-heading-v2"><div><h2>Authorized customer context</h2><p>Customer details are resolved by the API using the current identity and tenant permissions.</p></div><Users/></div>
        <form className="ask-form-v2" onSubmit={loadCustomer}><input value={customerId} onChange={e=>setCustomerId(e.target.value)} aria-label="Customer reference" placeholder="Customer reference"/><button disabled={busy||!customerId.trim()}>Load customer</button></form>
        {customer?<div className="customer-card-v2"><div className="customer-avatar-v2"><UserRound/></div><div><h3>{String(customer.name||"Authorized customer")}</h3><p>Customer reference: {String(customer.customer_id||customerId)}</p><dl>{Object.entries(customer).filter(([key])=>!["tenant_id"].includes(key)).map(([key,value])=><div key={key}><dt>{key.replace(/_/g," ")}</dt><dd>{String(value??"—")}</dd></div>)}</dl></div></div>:<p className="empty-v2">Load a customer record to inspect only the fields returned by the authorized API.</p>}
      </section>}

      {page==="escalations"&&<section className="surface-v2"><div className="surface-heading-v2"><div><h2>Human escalation queue</h2><p>Submits an escalation for tenant-admin approval. A ticket is created only after approval.</p></div><LifeBuoy/></div>
        <form className="ticket-form-v2" onSubmit={createTicket}><label>Subject<input value={ticketSubject} onChange={e=>setTicketSubject(e.target.value)} minLength={4} maxLength={160} required/></label><label>Description<textarea value={ticketDescription} onChange={e=>setTicketDescription(e.target.value)} minLength={8} maxLength={3000} rows={3} required/></label><button disabled={busy}><Plus size={15}/> Create escalation</button></form>
        <div className="table-wrap-v2"><table><thead><tr><th>Ticket</th><th>Subject</th><th>Status</th></tr></thead><tbody>{tickets.map(ticket=><tr key={ticket.id}><td><b>{ticket.id}</b></td><td>{ticket.subject}</td><td><span className="status-pill-v2">{ticket.status}</span></td></tr>)}</tbody></table>{tickets.length===0&&<p className="empty-v2">No escalation tickets are available in this tenant.</p>}</div>
      </section>}

      {page==="approvals"&&<section className="surface-v2"><div className="surface-heading-v2"><div><h2>Agent action approvals</h2><p>Review pending agent write actions. Approval requires a tenant administrator distinct from the requester.</p></div><ShieldCheck/></div>
        <div className="table-wrap-v2"><table><thead><tr><th>Tool</th><th>Requester</th><th>Status</th><th>Expires</th><th>Decision</th></tr></thead><tbody>{approvals.map(item=><tr key={item.id}><td><b>{item.tool_name}</b><small>{item.id}</small></td><td>{item.requested_by_sub}</td><td><span className="status-pill-v2">{item.status}</span></td><td>{item.expires_at?new Date(item.expires_at).toLocaleString():"—"}</td><td>{item.status==="pending"&&profile?.role==="tenant_admin"?<div className="decision-actions-v2"><button onClick={()=>decide(item.id,"approve")} disabled={busy} aria-label="Approve action"><Check size={14}/></button><button onClick={()=>decide(item.id,"reject")} disabled={busy} aria-label="Reject action"><X size={14}/></button></div>: "—"}</td></tr>)}</tbody></table>{approvals.length===0&&<p className="empty-v2">No approval requests found.</p>}</div>
        {profile?.role!=="tenant_admin"&&<p className="hint-v2">Sign in as a tenant administrator to approve or reject pending actions. Self-approval is prohibited by the API.</p>}
      </section>}

      {page==="audit"&&<section className="surface-v2"><div className="surface-heading-v2"><div><h2>Governance and operational evidence</h2><p>Tenant-admin audit events and process-local metrics.</p></div><Activity/></div>
        <div className="metric-grid-v2">
          <div className="metric-card-v2"><span>HTTP REQUESTS</span><b>{httpRequests.toLocaleString()}</b><small>Since API process start</small></div>
          <div className="metric-card-v2"><span>AVERAGE API LATENCY</span><b>{averageLatencyMs.toFixed(1)} ms</b><small>Process-local aggregate</small></div>
          <div className="metric-card-v2"><span>LLM TOKENS</span><b>{totalTokens.toLocaleString()}</b><small>{llmCalls.toLocaleString()} provider calls</small></div>
          <div className="metric-card-v2"><span>ESTIMATED LLM COST</span><b>USD {estimatedCost.toFixed(4)}</b><small>Requires configured provider rates</small></div>
        </div>
        <div className="audit-grid-v2">
          <div><h3>Agent tool audit trail</h3>{audit.length===0?<p className="empty-v2">No audit events returned.</p>:audit.map((event,i)=><div className="audit-row-v2" key={event.id||i}><b>{event.action}</b><span>{event.tool_name||"—"} · {event.outcome}</span><small>{event.created_at||""}</small></div>)}</div>
          <div><h3>Prometheus metrics snapshot</h3>{metricsText?<pre className="metrics-v2">{metricsText}</pre>:<p className="empty-v2">Metrics are unavailable for this session or role.</p>}</div>
        </div>
        <p className="hint-v2">Metrics are process-local and reset on API restart. They are not a durable multi-instance monitoring backend.</p>
      </section>}
      <footer className="footer-v2"><ShieldCheck size={14}/> Synthetic portfolio demo · Tenant authorization is enforced by the API · No real customer data</footer>
    </main>
  </div>;
}
