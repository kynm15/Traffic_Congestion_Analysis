import contextvars

session_id_ctx = contextvars.ContextVar("session_id", default=None)
