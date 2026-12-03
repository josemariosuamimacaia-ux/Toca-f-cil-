# CotaFácil v1

MVP responsivo em Flask para comerciantes e revendedores em Angola.

## Funcionalidades
- Registo e autenticação com palavras-passe protegidas por hash e formulários com proteção CSRF.
- Cookies de sessão HTTP-only, SameSite e Secure em produção; cabeçalhos básicos de segurança.
- Endpoint e ficheiro de verificação Google preservados: `/google4a5cd989738543d6.html`.
- `robots.txt` e `sitemap.xml` públicos para descoberta pelos motores de busca.
- Calculadora de custo total, custo unitário, receita e lucro estimado.
- Histórico privado de simulações.
- Registo básico de stock e valor investido.
- Mapa de presença: Angola ativo; outros países claramente identificados como expansão planeada.
- Área inicial para parceiros comerciais.
- Página de formas de pagamento com Unitel Money e transferência BAI (dados bancários ainda por inserir).
- Período inicial de 30 dias e estrutura visual para futura cobrança pós-paga.

## Executar localmente
1. Instalar Python 3.11 ou superior.
2. Criar ambiente virtual: `python -m venv .venv`
3. Ativar o ambiente virtual.
4. Instalar: `pip install -r requirements.txt`
5. Definir uma chave secreta forte em `SECRET_KEY`.
6. Executar: `python app.py`
7. Abrir `http://127.0.0.1:5000`.

SQLite é usado localmente. Em produção, configurar `DATABASE_URL` para PostgreSQL.

## Publicar no Render
O `render.yaml` descreve um serviço web e uma base de dados. Antes de publicar, rever os planos disponíveis e os respetivos custos/limites na conta Render. Não assumir que a infraestrutura será permanentemente gratuita.

## Google Search Console
O projeto disponibiliza o ficheiro antigo em `/google4a5cd989738543d6.html`. O token foi recuperado de um projeto anterior. **Só verificará CotaFácil se esse token tiver sido emitido para a propriedade Google correspondente ao domínio usado pelo CotaFácil.** Para um domínio diferente, gerar um novo ficheiro HTML na própria propriedade do Search Console e substituir o token/ficheiro.

## Importante antes de lançar
- O período de 30 dias é registado na conta; a página de pagamentos apresenta o número Unitel Money inicial e indica BAI como opção, mas não processa nem confirma pagamentos.
- Implementar um fluxo de cobrança pós-paga, avisos, prazo de regularização, suspensão e reativação antes de cobrar clientes.
- Confirmar taxas aduaneiras e câmbio com fontes oficiais; os cálculos atuais usam valores introduzidos pelo próprio utilizador.
- A área de parceiros está em modo de apresentação: não há empresas inventadas nem patrocínios ativos.
- A expansão internacional é apenas planeada; Angola é o único mercado ativo apresentado.
- Configurar domínio e HTTPS; confirmar que o token Google corresponde ao domínio final.
- Rever segurança, backups, privacidade e termos legais antes de aceitar utilizadores reais.
- Fazer testes reais de criação de conta, login, cálculos, stock e persistência PostgreSQL no Render.
- Não anunciar cobrança automática: o sistema ainda não processa pagamentos nem suspende contas por falta de pagamento.
