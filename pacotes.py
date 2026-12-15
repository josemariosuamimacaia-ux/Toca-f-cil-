"""Pacotes do CotaFácil: preços e limites. Os limites vêm daqui e mudam sozinhos com o pacote pago."""
from datetime import timedelta

TESTE_DIAS = 14
MAX_POR_VERIFICAR = 1  # pagamentos liberados e ainda por confirmar que um cliente pode ter ao mesmo tempo
APAGAR_APOS_DIAS = 90  # contas que nunca pagaram e expiraram há mais de 90 dias são apagadas

# 0 = sem limite
PLANOS = {
    "solo": dict(nome="Solo", preco=1500, sim=30, stock=20, hist=1, csv=False, para="Vendedores independentes, sem empresa fixa"),
    "minimo": dict(nome="Mínimo", preco=3500, sim=150, stock=100, hist=3, csv=False, para="Pequenos comércios e revendedores"),
    "max": dict(nome="Max", preco=7000, sim=600, stock=500, hist=12, csv=True, para="Importadores e lojas em crescimento"),
    "pro": dict(nome="Pro", preco=15000, sim=0, stock=0, hist=0, csv=True, para="Grandes importadores, sem limites"),
}

def valor(k, meses):
    p = PLANOS[k]["preco"] * meses
    return int(round(p * 0.9 / 50)) * 50 if meses >= 3 else p  # 3 meses = 10% de desconto

def info(plano, plano_ate, trial_end, agora):
    """Situação do utilizador. Quem não tem pacote está em teste (limites do Mínimo)."""
    key = plano if plano in PLANOS else None
    cfg = PLANOS[key or "minimo"]
    ate = plano_ate or trial_end
    return dict(key=key, cfg=cfg, nome=cfg["nome"] if key else "Teste grátis", ate=ate, ativo=ate > agora,
                dias=max(0, (ate - agora).days), vencido_dias=max(0, (agora - ate).days))

def motivo_sim(i, usadas):
    """None se pode guardar mais uma simulação; senão a mensagem para o utilizador."""
    if not i["ativo"]:
        return "O teu plano expirou, por isso este resultado não foi guardado. Escolhe um pacote em Pagamentos para voltar a guardar."
    n = i["cfg"]["sim"]
    if n and usadas >= n:
        return f"Chegaste ao limite de {n} simulações guardadas por mês do pacote {i['nome']}. Este resultado não foi guardado. Muda de pacote para guardar mais."
    return None

def motivo_stock(i, total):
    if not i["ativo"]:
        return "O teu plano expirou. Escolhe um pacote em Pagamentos para adicionar produtos ao stock."
    n = i["cfg"]["stock"]
    if n and total >= n:
        return f"O pacote {i['nome']} permite {n} produtos em stock. Muda de pacote para registar mais."
    return None

def corte_historico(i, agora):
    h = i["cfg"]["hist"]
    return agora - timedelta(days=30 * h) if h else None

def estender(ate_atual, meses, agora):
    base = max(agora, ate_atual) if ate_atual else agora
    return base + timedelta(days=30 * meses)

def deve_apagar(ate, agora, pagou, e_dono=False):
    return (not pagou) and (not e_dono) and ate < agora - timedelta(days=APAGAR_APOS_DIAS)
