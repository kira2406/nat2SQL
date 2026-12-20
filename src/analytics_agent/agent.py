import os
import re
import calendar
from datetime import date
import httpx
from .policy import catalog_for
from .specs import QuerySpec


ASSISTANT_SYSTEM_PROMPT = """You are Northstar, a helpful analytics assistant for the signed-in user's tenant.
Understand the user's intent and use only the analytics tools in the role-filtered catalog to answer data questions. Be conversational and concise. Do not merely announce a tool choice.
Never write, update, or delete data. For any request to mutate data, clearly explain that this assistant is read-only and offer to show or summarize matching records instead. Do not run a different query as a substitute for a mutation request.
Ask a short clarifying question only when a required detail is missing. For summaries, a missing date range means all available dates and a missing grouping defaults to day. A request for individual records should use a list tool.
After a tool returns results, describe only facts supported by those results. State the relevant count or total when present, mention when no records matched, and never invent data or claim that an action was performed. Access is tenant-scoped and role-filtered."""


class AgentAdapter:
    async def choose(self, prompt: str, role: str, feedback: str | None = None) -> QuerySpec:
        raise NotImplementedError

    async def respond(self, prompt: str, role: str, rows: list[dict], spec: QuerySpec) -> str:
        raise NotImplementedError


def _deterministic_choice(prompt: str, role: str) -> QuerySpec | None:
    """Handle clear, common analytics requests without relying on model confidence."""
    text = prompt.casefold()
    if re.search(r"\b(delete|remove|drop|truncate|erase|update|modify|insert|create|alter)\b", text):
        raise ValueError("READ_ONLY_OPERATION")
    tools = catalog_for(role)
    group_by = "status" if re.search(r"\b(by|break down|group(?:ed)? by)\s+status\b", text) else "day"
    dates = re.findall(r"\b(20\d{2}-\d{2}-\d{2})\b", text)
    date_args = {"start_date": dates[0]} if dates else {}
    if len(dates) > 1:
        date_args["end_date"] = dates[1]
    else:
        month_match = re.search(r"\b(january|jan|february|feb|march|mar|april|apr|may|june|jun|july|jul|august|aug|september|sep|october|oct|november|nov|december|dec)\s+(20\d{2})\b", text)
        if month_match:
            month_names = {name.casefold(): number for number, name in enumerate(calendar.month_name) if name}
            month_names.update({name.casefold(): number for number, name in enumerate(calendar.month_abbr) if name})
            month, year = month_names[month_match.group(1)], int(month_match.group(2))
            date_args = {"start_date": date(year, month, 1), "end_date": date(year, month, calendar.monthrange(year, month)[1])}

    order_request = re.search(r"\b(orders?|purchases?|sales?)\b", text)
    status_match = re.search(r"\b(pending|paid|cancelled|refunded)\b", text)
    count_request = re.search(r"\b(how many|count|number of|total number)\b", text)
    if "orders_summary" in tools and order_request and status_match and count_request:
        return QuerySpec(tool="orders_summary", group_by="status", status_filter=status_match.group(1), **date_args)
    if "orders_list" in tools and order_request and status_match and re.search(r"\b(show|list|find|display|see)\b", text):
        return QuerySpec(tool="orders_list", status_filter=status_match.group(1), **date_args)
    if "orders_summary" in tools and order_request:
        return QuerySpec(tool="orders_summary", group_by=group_by, status_filter=status_match.group(1) if status_match else None, **date_args)

    if "invoice_revenue" in tools and re.search(r"\b(invoices?|revenue|billing)\b", text):
        return QuerySpec(tool="invoice_revenue", group_by=group_by, **date_args)

    if "support_customer_lookup" in tools and re.search(r"\b(customer|user|email|phone|contact)\b", text):
        match = re.search(r"[\w.+-]+@[\w.-]+\.[a-z]{2,}|\b(?:customer|user)\s+([\w.-]+)", text)
        needle = match.group(0) if match and "@" in match.group(0) else (match.group(1) if match else None)
        if needle:
            return QuerySpec(tool="support_customer_lookup", email_contains=needle)
        raise ValueError("AMBIGUOUS_QUERY")
    return None


def small_talk_reply(prompt: str, role: str) -> str | None:
    """Answer greetings and capability questions without invoking an analytics tool."""
    text = re.sub(r"[^a-z\s]", " ", prompt.casefold()).strip()
    if re.fullmatch(r"(hi|hello|hey|hiya|howdy|good morning|good afternoon|good evening)( there)?", text):
        return "Hi! What would you like to learn from your analytics today?"
    if re.fullmatch(r"(thanks|thank you|thx)( so much)?", text):
        return "You’re welcome! Ask me whenever you’re ready to explore your data."
    if re.search(r"\b(what can you do|what do you do|help|how can you help)\b", text):
        tools = catalog_for(role)
        if "support_customer_lookup" in tools:
            return "I can look up customers for support and show their contact details masked. Try asking me to find a customer by name or email."
        if "invoice_revenue" in tools:
            return "I can list and summarize your orders, and break down invoice revenue by day or status. What would you like to see?"
        return "I can list orders by status or summarize order counts and totals by day. What would you like to see?"
    return None


class OpenAICompatibleAdapter(AgentAdapter):
    """Provider-neutral adapter for any OpenAI-compatible chat completions endpoint."""
    async def choose(self, prompt: str, role: str, feedback: str | None = None) -> QuerySpec:
        deterministic = _deterministic_choice(prompt, role)
        if deterministic is not None:
            return deterministic
        key = os.getenv("LLM_API_KEY")
        if not key:
            raise RuntimeError("LLM_NOT_CONFIGURED")
        schema = QuerySpec.model_json_schema()
        catalog = catalog_for(role)
        instructions = ASSISTANT_SYSTEM_PROMPT + """\nFor this step, select exactly one tool from the provided role-filtered catalog and return a JSON object matching the schema.
Use orders_list for requests to show or list individual orders, especially when a status is requested. Use orders_summary for aggregate order, purchase, and sales questions. Use invoice_revenue for invoice, billing, and revenue questions when available. Use support_customer_lookup for a support lookup only when a customer identifier is given.
For order and invoice questions, a missing date range means all available dates. A missing grouping means group_by=day. If the user says status, use group_by=status. Never ask for clarification just because a date range or grouping is omitted.
Return {\"outcome\":\"AMBIGUOUS_QUERY\"} only when the requested subject cannot be identified or a support lookup has no customer identifier. If the requested data is not in the role-filtered catalog, return {\"outcome\":\"REFUSED_UNAUTHORIZED\"}. Do not guess a different data subject."""
        payload = {"model": os.getenv("LLM_MODEL", "gpt-4o-mini"), "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": f"Authorized catalog: {catalog}\nRequired response schema: {schema}\nUser request: {prompt}\nRepair feedback: {feedback or 'none'}"}],
            "response_format": {"type": "json_object"}}
        base = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(f"{base}/chat/completions", json=payload, headers={"Authorization": f"Bearer {key}"})
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
        decoded = __import__("json").loads(content)
        if decoded.get("outcome") == "AMBIGUOUS_QUERY":
            raise ValueError("AMBIGUOUS_QUERY")
        if decoded.get("outcome") == "REFUSED_UNAUTHORIZED":
            raise PermissionError("REFUSED_UNAUTHORIZED")
        return QuerySpec.model_validate(decoded)

    async def respond(self, prompt: str, role: str, rows: list[dict], spec: QuerySpec) -> str:
        if not rows:
            return "I didn’t find any matching records in your tenant’s data."
        if not os.getenv("LLM_API_KEY"):
            return _fallback_answer(rows, spec)
        payload = {"model": os.getenv("LLM_MODEL", "gpt-4o-mini"), "messages": [
            {"role": "system", "content": ASSISTANT_SYSTEM_PROMPT + "\nAnswer the user's analytics question in one or two concise sentences using only the supplied tool results. Never claim a mutation occurred."},
            {"role": "user", "content": f"Question: {prompt}\nTool: {spec.tool}\nRows returned: {__import__('json').dumps(rows, default=str)}"}],
            "max_tokens": 180}
        base = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(f"{base}/chat/completions", json=payload, headers={"Authorization": f"Bearer {os.getenv('LLM_API_KEY')}"})
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"].strip()


def _fallback_answer(rows: list[dict], spec: QuerySpec) -> str:
    if not rows:
        return "I didn’t find any matching records in your tenant’s data."
    if spec.tool == "orders_summary" and spec.status_filter:
        count = sum(int(row.get("order_count", 0)) for row in rows)
        return f"There {'is' if count == 1 else 'are'} {count} {spec.status_filter} order{'s' if count != 1 else ''} in the results."
    if spec.tool == "orders_list" and spec.status_filter:
        count = len(rows)
        return f"I found {count} {spec.status_filter} order{'s' if count != 1 else ''}."
    return f"I found {len(rows)} result{'s' if len(rows) != 1 else ''} for your question."


adapter: AgentAdapter = OpenAICompatibleAdapter()
