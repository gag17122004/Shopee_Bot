"""Resposta automática fora do horário humano no chat da Shopee (PRATIK).

Uso:
  python bot.py --login      # uma vez: abre o navegador, você loga e aperta ENTER
  python bot.py --dry-run    # mostra quem seria respondido, sem enviar nada
  python bot.py              # roda de verdade, em loop

Horários, feriados e texto ficam em config.json.
"""
import argparse
import asyncio
import json
import random
import re
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from playwright.async_api import TimeoutError as PWTimeout
from playwright.async_api import async_playwright

from schedule_logic import build_message, should_auto_reply

BASE = Path(__file__).parent
CFG = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
PROFILE_DIR = BASE / "profile"          # sessão do navegador (NÃO compartilhar)
STATE_FILE = BASE / "state.json"        # quem já recebeu resposta e quando
LOG_FILE = BASE / "bot.log"
TZ = ZoneInfo(CFG["timezone"])

CELL = '[data-cy="webchat-conversation-cell-root"]'
NAME = '[data-cy="webchat-conversation-cell-name"]'
INPUT = '[data-cy="webchat-conversation-detail-input"] textarea'
MESSAGES = '[data-cy="webchat-conversation-detail-message-container"]'
NOME_OK = re.compile(r"^[\w.\-]+$")


def log(msg: str):
    linha = f"[{datetime.now(TZ):%Y-%m-%d %H:%M:%S}] {msg}"
    print(linha, flush=True)
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(linha + "\n")


def carregar_estado() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {}


def salvar_estado(estado: dict):
    STATE_FILE.write_text(json.dumps(estado, indent=2), encoding="utf-8")


def em_cooldown(estado: dict, comprador: str, agora: datetime) -> bool:
    ultimo = estado.get(comprador)
    if not ultimo:
        return False
    return agora - datetime.fromisoformat(ultimo) < timedelta(hours=CFG["cooldown_hours"])


async def expandir_grupo(page, titulo: str):
    """Abre o grupo da lista (Consulta sem pedido / Todos os compradores) se estiver fechado."""
    alvo = page.get_by_text(titulo, exact=False).first
    if not await alvo.count():
        return
    antes = await page.locator(CELL).count()
    await alvo.click()
    await page.wait_for_timeout(1500)
    if await page.locator(CELL).count() < antes:   # fechou em vez de abrir
        await alvo.click()
        await page.wait_for_timeout(1500)


# Lê a lista: uma conversa tem "não lidas" quando há um número sozinho no fim da linha.
JS_NAO_LIDAS = """
() => [...document.querySelectorAll('[data-cy="webchat-conversation-cell-root"]')].map(c => {
  const nome = c.querySelector('[data-cy="webchat-conversation-cell-name"]');
  const num = [...c.querySelectorAll('*')].find(e => e.children.length === 0 && /^\\d{1,3}$/.test(e.textContent.trim()));
  return {nome: nome ? (nome.getAttribute('title') || nome.innerText).trim() : '', naoLidas: num ? parseInt(num.textContent.trim()) : 0};
}).filter(x => x.naoLidas > 0 && x.nome)
"""


import re as _re
DESAFIO = _re.compile(r"captcha|verifica[cç][aã]o de seguran|verifica[cç][aã]o humana|prove que|n[aã]o sou (um )?rob|deslize|arraste o|slide to|verify you|anti-?bot", _re.I)


async def desafio_na_tela(page) -> bool:
    """True se a Shopee mostrou um teste de verificação. O bot NUNCA tenta resolver: ele para."""
    try:
        if any(k in page.url.lower() for k in ("verify", "captcha", "security")):
            return True
        texto = await page.evaluate("() => document.body ? document.body.innerText.slice(0, 4000) : ''")
        return bool(DESAFIO.search(texto))
    except Exception:
        return False


async def ciclo(page, estado: dict, dry_run: bool) -> int:
    agora = datetime.now(TZ)
    await page.goto(CFG["chat_url"], wait_until="domcontentloaded", timeout=45000)
    if "login" in page.url or "authenticate" in page.url:
        log("ERRO: sessão expirada. Rode 'python bot.py --login' de novo.")
        raise SystemExit(1)
    try:
        await page.wait_for_selector("text=Todos os Chats", timeout=30000)
    except PWTimeout:
        log("AVISO: tela de chat não carregou.")
        return 0
    await page.get_by_text("Todos os Chats", exact=True).first.click()
    await page.wait_for_timeout(2000)
    # Espera a lista carregar. Só mexe nos grupos se a lista estiver vazia (evita fechar um grupo aberto).
    try:
        await page.wait_for_selector(CELL, timeout=20000)
    except PWTimeout:
        pass
    await page.wait_for_timeout(3000)
    if await page.locator(CELL).count() == 0:
        for grupo in ("Consulta sem pedido", "Todos os compradores"):
            await expandir_grupo(page, grupo)
    log(f"{await page.locator(CELL).count()} conversa(s) na lista.")

    if await desafio_na_tela(page):
        log("PARADO: a Shopee pediu verificação de segurança. Resolva você mesmo no navegador e só depois rode o bot de novo.")
        raise SystemExit(2)
    pendentes = await page.evaluate(JS_NAO_LIDAS)
    log(f"{len(pendentes)} conversa(s) com mensagem não lida.")
    enviadas = 0
    mensagem = build_message(agora, CFG)

    for item in pendentes:
        nome = item["nome"]
        if enviadas >= CFG["max_replies_per_cycle"]:
            log("Limite por ciclo atingido; o resto fica para o próximo.")
            break
        if not NOME_OK.match(nome):
            log(f"Pulei '{nome}': nome fora do padrão.")
            continue
        if em_cooldown(estado, nome, agora):
            log(f"Pulei {nome}: já recebeu resposta nas últimas {CFG['cooldown_hours']}h.")
            continue
        if dry_run:
            log(f"[DRY-RUN] responderia {nome} ({item['naoLidas']} não lida(s)).")
            continue

        celula = page.locator(CELL).filter(has=page.locator(f'{NAME}[title="{nome}"]')).first
        await celula.click()
        try:
            caixa = page.locator(INPUT).first
            await caixa.wait_for(timeout=10000)
        except PWTimeout:
            log(f"ERRO: caixa de mensagem não apareceu para {nome}.")
            continue
        await page.wait_for_timeout(random.uniform(1500, 3000))
        await caixa.fill(mensagem)
        await caixa.press("Enter")
        await page.wait_for_timeout(2500)
        if await desafio_na_tela(page):
            log("PARADO: a Shopee pediu verificação de segurança depois de um envio. Bot encerrado.")
            raise SystemExit(2)
        texto = await page.locator(MESSAGES).first.inner_text()
        if mensagem[:40] in texto:
            estado[nome] = datetime.now(TZ).isoformat()
            salvar_estado(estado)
            enviadas += 1
            log(f"ENVIADA para {nome}.")
        else:
            log(f"AVISO: não consegui confirmar o envio para {nome}.")
        await page.wait_for_timeout(random.uniform(*CFG["pause_between_replies_seconds"]) * 1000)
    return enviadas


async def principal(args):
    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(
            str(PROFILE_DIR),
            headless=False if args.login else CFG["headless"],
            locale="pt-BR",
            timezone_id=CFG["timezone"],
            viewport={"width": 1366, "height": 800},
        )
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()

        if args.login:
            await page.goto("https://seller.shopee.com.br/account/login")
            input("Faça login na Central do Vendedor e depois aperte ENTER aqui... ")
            await ctx.close()
            log("Sessão salva em ./profile")
            return

        estado = carregar_estado()
        log(f"Bot iniciado{' (DRY-RUN)' if args.dry_run else ''}. "
            f"Humano: {CFG['human_start']}-{CFG['human_end']}, dias {CFG['human_days']}.")
        while True:
            agora = datetime.now(TZ)
            if should_auto_reply(agora, CFG):
                try:
                    n = await ciclo(page, estado, args.dry_run)
                    log(f"Ciclo concluído: {n} resposta(s).")
                except SystemExit:
                    raise
                except Exception as e:  # um erro não derruba o bot
                    log(f"ERRO no ciclo: {e}")
            else:
                log("Horário de atendimento humano: bot em espera.")
            if args.once:
                break
            await asyncio.sleep(CFG["loop_interval_seconds"])
        await ctx.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--login", action="store_true", help="salvar a sessão (uma vez)")
    ap.add_argument("--dry-run", action="store_true", help="não envia nada, só mostra")
    ap.add_argument("--once", action="store_true", help="roda um ciclo e sai")
    asyncio.run(principal(ap.parse_args()))
