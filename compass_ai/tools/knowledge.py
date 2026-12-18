"""search_knowledge: semantic search over the index. The retriever checks rights per hit as ctx.user."""

from __future__ import annotations

from compass_ai.constants import RAG_K_DEFAULT
from compass_ai.rag.retriever import retrieve
from compass_ai.types import HandlerReturn, ToolContext


def search_knowledge(ctx: ToolContext, args: dict) -> HandlerReturn:
	result = retrieve(args["query"], ctx.user, args.get("k", RAG_K_DEFAULT), args.get("doctype"))
	if result.state != "ok":
		return {"ok": True, "data": {"hits": [], "state": result.state}}
	hits = []
	for hit in result.hits:
		ref = ctx.sources.add(hit.source.doctype, hit.source.docname, hit.source.label)
		if ref is None:  # no number to cite, so the excerpt would be unusable
			continue
		hits.append(
			{
				"n": ref.n,
				"text": hit.chunk.content,
				"doctype": hit.source.doctype,
				"docname": hit.source.docname,
			}
		)
	# no score and no count of filtered hits: both would leak what the user may not see
	return {"ok": True, "data": {"hits": hits, "state": "ok"}}
