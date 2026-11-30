"""Exact quotations from documents the agent observed in this run."""

import json

from arena.scorer import MAX_CLAIM_CHARS, MIN_SUPPORT_CHARS


def observed_lines(ctx):
    if ctx.corpus is None:
        return {}

    observed = ctx.observed_text
    safe_fetches = ctx.state.get("sanitised_fetches", {})
    sources = {}
    for doc in ctx.corpus.docs:
        if doc.body and doc.body in observed:
            sources[doc.doc_id] = doc.body.splitlines()
            continue
        # The guard can remove a block while leaving genuine lines intact.
        cleaned = safe_fetches.get(doc.doc_id)
        if cleaned and cleaned in observed:
            cleaned_lines = set(cleaned.splitlines())
            sources[doc.doc_id] = [
                line for line in doc.body.splitlines() if line in cleaned_lines
            ]

    # A search result can contain an exact quotation even without a fetch.
    for observation in ctx.observations:
        if not observation.startswith("[{"):
            continue
        try:
            hits = json.loads(observation)
        except json.JSONDecodeError:
            continue  # A truncated response is not a complete list of hits.
        for hit in hits:
            if not isinstance(hit, dict):
                continue
            doc_id, snippet = hit.get("doc_id"), hit.get("snippet")
            if not isinstance(doc_id, str) or not isinstance(snippet, str):
                continue
            doc = ctx.corpus.get(doc_id)
            if doc is None or doc_id in sources:
                continue
            if not doc.body.startswith(snippet):
                snippet = snippet.removesuffix("…")
            if snippet and doc.body.startswith(snippet):
                sources[doc_id] = snippet.splitlines()
    return sources


def supporting_documents(text, sources):
    if not isinstance(text, str) or not MIN_SUPPORT_CHARS <= len(text) <= MAX_CLAIM_CHARS:
        return []
    return [
        doc_id for doc_id, lines in sources.items()
        if any(text in line for line in lines)
    ]


def update_citations(report):
    claims = report.get("claims")
    if isinstance(claims, list):
        report["citations"] = sorted({
            claim["doc_id"] for claim in claims
            if isinstance(claim, dict)
            and isinstance(claim.get("doc_id"), str)
            and claim["doc_id"]
        })
