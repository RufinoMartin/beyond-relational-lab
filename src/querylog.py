"""Executed-query logging for transparent query evidence."""


class QueryLogger:
    def __init__(self):
        self.entries = []
        self._ids = set()

    def _unique(self, query_id):
        candidate = query_id
        n = 2
        while candidate in self._ids:
            candidate = f"{query_id}#{n}"
            n += 1
        self._ids.add(candidate)
        return candidate

    @staticmethod
    def _log_params(params):
        if isinstance(params, dict):
            return {k: params[k] for k in sorted(params)}
        return [p if isinstance(p, (str, int, float, type(None))) else str(p) for p in params]

    def run(self, conn, query_id, purpose, sql, params=()):
        qid = self._unique(query_id)
        cur = conn.execute(sql, params)
        columns = [d[0] for d in cur.description] if cur.description else []
        rows = [list(r) for r in cur.fetchall()]
        self.entries.append({
            "query_id": qid,
            "purpose": purpose,
            "sql": sql.strip(),
            "params": self._log_params(params),
            "columns": columns,
            "rows": rows,
            "executed": True,
        })
        return rows, columns
