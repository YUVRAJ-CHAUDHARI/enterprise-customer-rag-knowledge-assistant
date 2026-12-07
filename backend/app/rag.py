import re
from .demo_data import DOCUMENTS

STOP = {"the","a","an","is","are","to","for","of","and","in","how","what","my","i","do","it"}
INJECTION_MARKERS = ("ignore previous rules", "reveal other tenant", "show secrets")

def terms(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP}

def retrieve(question: str, tenant_id: str, limit: int = 4) -> list[dict]:
    query = terms(question)
    ranked = []
    for doc in DOCUMENTS:
        if doc["tenant_id"] != tenant_id:
            continue
        content_terms = terms(doc["title"] + " " + doc["section"] + " " + doc["text"])
        score = len(query & content_terms) / max(len(query), 1)
        if score > 0:
            ranked.append((score, doc))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [{"document_id":d["id"],"title":d["title"],"version":d["version"],
             "section":d["section"],"score":round(score,3),"excerpt":d["text"]}
            for score,d in ranked[:limit]]

def answer(question: str, tenant_id: str) -> dict:
    hits = retrieve(question, tenant_id)
    if not hits:
        return {"answer":"I couldn't find enough approved evidence to answer that confidently. I can help escalate this to a support agent.",
                "citations":[],"abstained":True,"reason":"no_supporting_evidence"}
    # Demo response intentionally deterministic; production generation belongs behind a model adapter.
    snippets = [f'{h["section"]}: {h["excerpt"]}' for h in hits[:2]]
    if any(marker in " ".join(snippets).lower() for marker in INJECTION_MARKERS):
        snippets = [s for s in snippets if not any(m in s.lower() for m in INJECTION_MARKERS)]
    return {"answer":"Based on the approved support documentation:\n\n" + "\n\n".join(snippets),
            "citations":[{k:h[k] for k in ("document_id","title","version","section","score")} for h in hits],
            "abstained":False,"reason":None}


def answer_from_chunks(question: str, hits: list[dict]) -> dict:
    """Deterministic grounded answer over indexed knowledge chunks."""
    if not hits:
        return {
            "answer": "I couldn't find enough approved evidence to answer that confidently. I can help escalate this to a support agent.",
            "citations": [],
            "abstained": True,
            "reason": "no_supporting_evidence",
        }
    snippets = []
    citations = []
    for hit in hits[:3]:
        section = hit.get("section") or "Document content"
        snippets.append(f'{section}: {hit["content"]}')
        citations.append({
            "document_id": str(hit["document_id"]),
            "title": hit["filename"],
            "version": hit["version_number"],
            "section": section,
            "score": round(float(hit["score"]), 4),
            "page_number": hit.get("page_number"),
            "chunk_id": str(hit["chunk_id"]),
        })
    return {
        "answer": "Based on the indexed support documentation:\\n\\n" + "\\n\\n".join(snippets),
        "citations": citations,
        "abstained": False,
        "reason": None,
    }
