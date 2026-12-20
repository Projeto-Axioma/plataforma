import os

# O padrão de APP_ENV na API é production (docs/seguranca/auditoria.md, INF-01). Os testes
# rodam em development, e `app.db.session` lê a configuração já na importação, antes de
# qualquer fixture. Este pacote é importado antes de `conftest.py`. Os testes que precisam
# do padrão real removem a variável com `monkeypatch.delenv("APP_ENV")`.
os.environ.setdefault("APP_ENV", "development")
