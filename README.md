# CotaFácil

Aplicação web Flask para comerciantes e revendedores em Angola.

## Funcionalidades atualmente implementadas
- Registo e autenticação com palavras-passe armazenadas com hash.
- Proteção CSRF nos formulários.
- Sessões com cookies HTTP-only, SameSite e Secure configurável.
- PostgreSQL para produção; SQLite apenas para desenvolvimento/testes locais.
- Diagnóstico de aplicação e ligação à base de dados em `/saude`.
- Calculadora de custos, custo unitário, receita, lucro estimado e margem.
- Histórico privado de simulações.
- Registo básico de stock e valor investido.
- Páginas informativas de expansão, parceiros e pagamentos.
- `robots.txt`, `sitemap.xml` e endpoint de verificação Google.

## Configuração do Render
Segue `GUIA_RENDER.md`. Para produção, as variáveis essenciais são `SECRET_KEY` e `DATABASE_URL`. `COOKIE_SECURE=1` e `PYTHON_VERSION=3.12.6` são recomendadas. `PORT` e `RENDER` são fornecidas pelo Render. Não é necessária chave de IA no código atual.

## Executar localmente
1. Instala Python 3.11 ou superior.
2. Instala dependências: `pip install -r requirements.txt`.
3. Executa `python app.py`.
4. Abre `http://127.0.0.1:5000`.

Se `DATABASE_URL` não estiver definida localmente, é usado SQLite local. No Render, PostgreSQL e uma `SECRET_KEY` persistente são obrigatórios.

## Testes
Depois de instalar as dependências, executa:

```bash
python -m unittest discover -s tests -v
```

Os testes verificam páginas públicas e privadas, registo, login, logout, CSRF, calculadora, histórico e operações básicas de stock.

## Limitações importantes antes de aceitar dados de clientes
- `db.create_all()` cria tabelas ausentes, mas não substitui migrações para alterar tabelas existentes.
- Não há recuperação de palavra-passe, verificação de email nem limitação de tentativas de login.
- A cobrança, confirmação de pagamentos, suspensão e reativação de contas ainda não estão automatizadas.
- O mapa é ilustrativo; não é um mapa operacional de clientes ou fornecedores.
- A área de parceiros é informativa e ainda não apresenta parceiros verificados.
- Faz backup e testa a recuperação da base de dados antes de guardar dados comerciais importantes.
