# CotaFácil — atualização do Web Service existente no Render

Este guia é para atualizar o serviço Flask que já existe. **Não cries Static Site, outro Web Service ou outra base de dados.**

## 1. Estrutura que o Render precisa de encontrar

A raiz do repositório (ou o Root Directory configurado no Render) deve conter diretamente:

- `app.py`
- `requirements.txt`
- `render.yaml`
- a pasta `templates/`
- a pasta `static/`

A pasta `templates/` tem de ficar ao mesmo nível de `app.py`. Se o ZIP for extraído dentro de uma pasta adicional e o Render executar a partir do nível errado, o Flask pode apresentar `TemplateNotFound: landing.html`.

## 2. Variáveis de ambiente

### Obrigatórias no serviço de produção

| Key | Value | Onde obter |
|---|---|---|
| `SECRET_KEY` | Chave aleatória privada e permanente | Gera localmente com `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Cola o resultado no Render. Não partilhes a chave. Se já existe e é estável, mantém-na. |
| `DATABASE_URL` | URL de ligação PostgreSQL | No PostgreSQL já existente no Render, copia a Internal Database URL se Web Service e DB estiverem na mesma região/ambiente. Não inventes nem uses a URL de outro projeto. |

### Recomendadas

| Key | Value | Observação |
|---|---|---|
| `COOKIE_SECURE` | `1` | Ativa cookies seguros em HTTPS. |
| `PYTHON_VERSION` | `3.12.6` | Mantém a versão alinhada com o ficheiro `render.yaml`; confirma a versão nos logs de build. |

### Opcionais — não impedem o arranque

| Key | Value | Efeito |
|---|---|---|
| `UNITEL_MONEY_NUMBER` | Número autorizado para receber pagamentos | Apenas é apresentado na página Pagamentos. Só preencher depois de confirmar o titular e a autorização. |
| `BAI_PAYMENT_DETAILS` | Dados bancários autorizados | Apenas são apresentados na página Pagamentos. Pode ficar vazio. |

### Não criar manualmente

- `PORT`: o Render fornece automaticamente.
- `RENDER`: o Render fornece automaticamente.
- Chave OpenAI, Gemini ou outra chave de IA: o código atual não integra IA e não precisa delas.

Não dupliques variáveis que já existem. Não apagues uma `SECRET_KEY` já usada em produção: alterá-la pode terminar sessões existentes.

## 3. Como interpretar os erros anteriores

- `TemplateNotFound: landing.html`: verifica a raiz do repositório e se `templates/landing.html` está no mesmo nível de `app.py`.
- `Exited with status 1`: abre os primeiros erros do log de runtime; confirma dependências, `app:app`, `SECRET_KEY` e `DATABASE_URL`.
- `502 Bad Gateway`: normalmente o Gunicorn não conseguiu manter a aplicação a responder. O 502 é o sintoma; o primeiro traceback no log é que identifica a causa.
- `Port scan timeout`: pode ocorrer quando a aplicação não abre a porta esperada ou demora a arrancar. O comando de arranque usa a variável `PORT` fornecida pelo Render.
- `/saude` com `database: unavailable`: a aplicação está a responder, mas não consegue consultar o PostgreSQL. Confirma a `DATABASE_URL`, estado da base de dados e conectividade.

O endpoint `/saude` foi indicado como health check no `render.yaml`; só considera saudável a aplicação quando consegue consultar a base de dados.

## 4. Atualizar o serviço existente

1. Confirma o repositório, branch e Root Directory ligados ao Web Service atual.
2. Confirma que o conteúdo do projeto está na raiz esperada: `app.py`, `templates/`, `static/` e `requirements.txt`.
3. Em Environment, verifica as variáveis acima. Reutiliza o PostgreSQL existente.
4. Faz deploy do repositório ligado ao serviço atual.
5. Depois do deploy, abre `/saude`. Esperado: `{"status":"ok","database":"ok"}`.
6. Testa criar conta, sair, entrar, calcular, consultar histórico, adicionar/remover stock, abrir mapa, parceiros e pagamentos.
7. Reinicia o serviço e confirma que os registos continuam guardados.

**Não sincronizes o `render.yaml` como um Blueprint novo sem confirmar cuidadosamente os recursos propostos.** O YAML descreve um serviço e uma base de dados com nomes próprios; uma sincronização inadequada pode propor criar recursos adicionais em vez de atualizar o serviço existente.

## 5. Limites funcionais que devem ser conhecidos antes de publicar

- A página de pagamentos apenas apresenta instruções; não recebe comprovativos nem confirma transferências automaticamente.
- O período de 30 dias é informativo. A cobrança, suspensão e reativação de contas ainda não estão automatizadas.
- O mapa é ilustrativo e não mostra clientes, fornecedores ou localização real.
- A área de parceiros é informativa e ainda não apresenta parceiros verificados.
- `db.create_all()` cria tabelas ausentes, mas não substitui migrações para alterações futuras do esquema. Faz backup antes de alterações de modelos.
- Os testes automáticos de fumo estão em `tests/test_smoke.py`; executam com `python -m unittest discover -s tests -v` depois de instalar `requirements.txt`.
- A compilação local não prova que o Render/PostgreSQL estejam operacionais. É necessário verificar o deploy e testar o serviço publicado.
