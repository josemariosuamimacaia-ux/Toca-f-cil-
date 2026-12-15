# CotaFácil - publicar (todos os ficheiros soltos na raiz do GitHub, sem pastas)

Ficheiros: app.py, pacotes.py, requirements.txt, Procfile, render.yaml, style.css e todos os .html. Substitui os que já existem.

## Variáveis no Render (Environment)
- DATABASE_URL: ligação do armazenamento externo (Neon: neon.tech > projeto > connection string postgresql://...). Para mudar de armazenamento, muda só esta variável.
- SECRET_KEY e COOKIE_SECURE=1 (o Blueprint cria sozinho).
- DONO_EMAIL: o email da tua conta no CotaFácil (dá acesso a /dono). Cria PRIMEIRO a tua conta com esse email.
- UNITEL_MONEY_NUMBER (já tem um valor por defeito), BAI_PAYMENT_DETAILS (opcional), WHATSAPP (opcional, ex. 244900000000).

Start Command: gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 120 ; Root Directory vazio.
Abre /saude: deve mostrar database ok. Abre /ping: deve mostrar "ok".

## Google (para o site ser encontrado)
- O robots.txt, o sitemap e o /ping já não dependem da base de dados, por isso respondem sempre.
- O Render grátis adormece depois de 15 min sem visitas; se o Google testar nesse momento pode mostrar "bloqueado pelo robots.txt".
  Solução grátis: uptimerobot.com > Add monitor > HTTP(s) > https://TEU-SITE.onrender.com/ping > 5 minutos.
  Usa /ping (não gasta as horas grátis do Neon).
- Depois de publicar, no Search Console usa "Testar URL publicado" e "Pedir indexação". Se o erro antigo continuar, espera até 24 horas (o Google guarda o robots.txt).

## Pacotes (limites automáticos, definidos em pacotes.py)
Solo 1 500 Kz/mês: 30 simulações guardadas/mês, 20 produtos em stock, histórico 1 mês
Mínimo 3 500 Kz: 150 simulações, 100 produtos, 3 meses
Max 7 000 Kz: 600 simulações, 500 produtos, 12 meses, exportar CSV
Pro 15 000 Kz: sem limites, exportar CSV
Teste grátis 14 dias (limites do Mínimo). 3 meses = 10% de desconto.
A calculadora é sempre grátis; o pacote serve para guardar. Quem toca em "Já paguei" fica liberado na hora; em /dono confirmas ou bloqueias.
Cada cliente só pode ter 1 pagamento liberado e ainda por confirmar (MAX_POR_VERIFICAR em pacotes.py); o seguinte fica a aguardar a tua confirmação.
Contas que nunca pagaram e expiraram há mais de 90 dias são apagadas sozinhas (1 vez por dia).

## Novidades desta versão
- Design novo (livro de contas, talão de simulação, etiquetas de preço).
- Histórico: botão Remover simulação. Stock: ajustar a quantidade quando vendes.
- Página Conta: mudar palavra-passe. Cliente esqueceu a palavra-passe: em /dono geras uma temporária e envias-lha.
- Páginas de Privacidade e Termos (o Google e os clientes esperam encontrá-las).
- Sessão mantém-se 30 dias no telemóvel; limite de tentativas no login; ligação à base de dados com tempo limite (evita o 502 quando ela não responde).
- Sitemap e robots.txt com https correto (antes podiam sair com http).
