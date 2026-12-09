from __future__ import annotations

import json
import os

from app.knowledge.reranking import CrossEncoderReranker


def main() -> int:
    model_name = os.getenv("RERANKER_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")
    reranker = CrossEncoderReranker(model_name)
    hits = [
        {
            "document_id": "billing-guide",
            "content": "Update payment methods, download invoices and review billing history.",
        },
        {
            "document_id": "sso-guide",
            "content": "Configure SAML single sign-on in Workspace Settings Security SSO. "
                       "Set the identity provider issuer, ACS URL and signing certificate.",
        },
        {
            "document_id": "export-guide",
            "content": "Create CSV or XLSX exports from Reports Export and review export history.",
        },
    ]
    ranked = reranker.rerank("How do I configure SSO for my workspace?", hits, limit=3)
    result = {
        "benchmark": "cross_encoder_reranker_smoke_v1",
        "model": model_name,
        "top_document": ranked[0]["document_id"] if ranked else None,
        "ranked": [
            {"document_id": row["document_id"], "rerank_score": row["rerank_score"]}
            for row in ranked
        ],
    }
    print(json.dumps(result, indent=2))
    if result["top_document"] != "sso-guide":
        raise SystemExit("Configured cross-encoder failed to rank the relevant SSO document first")
    print("Cross-encoder reranker smoke: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
