# CotaFácil - publicar (todos os ficheiros soltos na raiz do GitHub, sem pastas)

Ficheiros: app.py, pacotes.py, requirements.txt, Procfile, render.yaml, style.css e todos os .html.

## Variáveis no Render (Environment)
- DATABASE_URL: ligação do armazenamento externo (Neon: neon.tech > projeto > connection string postgresql://...). Para mudar de armazenamento, muda só esta variável.
- SECRET_KEY e COOKIE_SECURE=1 (o Blueprint cria sozinho).
- DONO_EMAIL: o email da tua conta no CotaFácil (dá acesso a /dono para confirmar pagamentos).
- UNITEL_MONEY_NUMBER (já tem um valor por defeito), BAI_PAYMENT_DETAILS (opcional), WHATSAPP (opcional, ex. 244900000000).

Start Command: gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 120 ; Root Directory vazio.
Abre /saude: deve mostrar database ok.

## Pacotes (limites automáticos, definidos em pacotes.py)
Solo 1 500 Kz/mês: 30 simulações guardadas/mês, 20 produtos em stock, histórico 1 mês
Mínimo 3 500 Kz: 150 simulações, 100 produtos, 3 meses
Max 7 000 Kz: 600 simulações, 500 produtos, 12 meses, exportar CSV
Pro 15 000 Kz: sem limites, exportar CSV
Teste grátis 14 dias (limites do Mínimo). 3 meses = 10% de desconto.
A calculadora é sempre grátis; o pacote serve para guardar. Quem toca em "Já paguei" fica liberado na hora; em /dono confirmas ou bloqueias.
Contas que nunca pagaram e expiraram há mais de 90 dias são apagadas sozinhas (1 vez por dia).
