# CotaFácil v1

MVP responsivo em Flask para comerciantes e revendedores em Angola.

## Funcionalidades
- Registo e autenticação com palavras-passe protegidas por hash e formulários com proteção CSRF.
- Cookies de sessão HTTP-only, SameSite e Secure em produção; cabeçalhos básicos de segurança.
- Rota `/saude` para verificar a aplicação e a ligação à base de dados.
- Endpoint e ficheiro de verificação Google preservados: `/google4a5cd989738543d6.html`.
- `robots.txt` e `sitemap.xml` públicos para descoberta pelos motores de busca.
- Calculadora de custo total, custo unitário, receita e lucro estimado.
- Histórico privado de simulações.
- Registo básico de stock e valor investido.
- Mapa de presença: Angola ativo; outros países claramente identificados como expansão planeada.
- Área inicial para parceiros comerciais.
- Página de formas de pagamento com Unitel Money e transferência BAI configurável por `BAI_PAYMENT_DETAILS` (não inventa nem expõe dados bancários ausentes).
- Período inicial de 30 dias e estrutura visual para futura cobrança pós-paga.

## Executar localmente
1. Instalar Python 3.11 ou superior.
2. Criar ambiente virtual: `python -m venv .venv`
3. Ativar o ambiente virtual.
4. Instalar: `pip install -r requirements.txt`
5. **Render (serviço já existente):** abre o serviço CotaFácil > Environment > Add Environment Variable. Cria `SECRET_KEY` com uma chave aleatória forte (não a publiques nem a partilhes), guarda e faz Manual Deploy. O `render.yaml` já contém `generateValue: true`, mas serviços criados manualmente podem precisar desta variável adicionada no painel ou de sincronização do Blueprint.
6. Executar: `python app.py`
7. Abrir `http://127.0.0.1:5000`.

SQLite é usado localmente. Em produção, configurar `DATABASE_URL` para PostgreSQL.

## Corrigir SECRET_KEY no Render

Se os logs mostrarem `Define SECRET_KEY nas variáveis de ambiente antes de iniciar em produção`, o serviço existente não recebeu a variável do Blueprint. No Render, abre o serviço **cotafacil** > **Environment** > **Add Environment Variable**; em Key escreve `SECRET_KEY` e em Value coloca uma chave aleatória forte e privada. Guarda e executa **Manual Deploy**. Não coloques a chave no GitHub nem a envies por mensagem. O `render.yaml` já define `generateValue: true` para novas criações via Blueprint; sincroniza o Blueprint se estiveres a gerir o serviço por esse método.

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


## Diagnóstico do Render (antes de publicar)
- Abre `https://TEU-SITE.onrender.com/saude`. O resultado `{"status":"ok","database":"ok"}` confirma que a aplicação e a base de dados respondem.
- Se aparecer `degraded`, verifica Render > Environment > `DATABASE_URL` e a disponibilidade da base PostgreSQL.
- Se aparecer aviso de SQLite temporário, o serviço está apenas em modo de diagnóstico: os dados podem desaparecer num reinício/deploy. Não aceites registos reais até ligares PostgreSQL.
- Configura `SECRET_KEY` como variável privada e persistente em Render > Environment. A chave temporária serve apenas para impedir que a aplicação encerre durante diagnóstico; sessões podem terminar após reinício.
- O campo BAI usa `BAI_PAYMENT_DETAILS`. Só preencher com dados bancários confirmados pelo titular da conta.
- O ficheiro Google antigo foi incluído, mas só verifica a propriedade Search Console para a qual o Google emitiu esse token. Se o domínio CotaFácil for outra propriedade, gera um token novo no Search Console.
- A cobrança pós-paga, confirmação automática de transferências e suspensão/reativação ainda não estão implementadas.
