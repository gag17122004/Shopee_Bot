"""Lógica de horário do bot: quando o humano atende e quando vale a resposta automática.

Sem dependência de Playwright, para poder ser testada sozinha (test_schedule.py).
"""
from datetime import datetime, time, timedelta

DIAS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
        "sexta-feira", "sábado", "domingo"]


def parse_hm(texto: str) -> time:
    h, m = texto.split(":")
    return time(int(h), int(m))


def fmt_hm(t: time) -> str:
    return f"{t.hour:02d}h{t.minute:02d}"


def is_human_day(dia, cfg) -> bool:
    """Dia em que existe atendimento humano: dia da semana configurado e não feriado."""
    return dia.weekday() in cfg["human_days"] and dia.isoformat() not in set(cfg["holidays"])


def human_window_open(agora: datetime, cfg) -> bool:
    if not is_human_day(agora.date(), cfg):
        return False
    return parse_hm(cfg["human_start"]) <= agora.time() < parse_hm(cfg["human_end"])


def should_auto_reply(agora: datetime, cfg) -> bool:
    """True fora do horário humano (noites, fins de semana, feriados)."""
    return not human_window_open(agora, cfg)


def next_human_start(agora: datetime, cfg):
    inicio = parse_hm(cfg["human_start"])
    for i in range(0, 15):
        dia = agora.date() + timedelta(days=i)
        if is_human_day(dia, cfg):
            candidato = datetime.combine(dia, inicio, tzinfo=agora.tzinfo)
            if candidato > agora:
                return candidato
    return None


def when_text(agora: datetime, alvo: datetime) -> str:
    hora = fmt_hm(alvo.time())
    delta = (alvo.date() - agora.date()).days
    if delta == 0:
        return f"hoje às {hora}"
    if delta == 1:
        return f"amanhã às {hora}"
    return f"{DIAS[alvo.weekday()]} ({alvo:%d/%m}) às {hora}"


def build_message(agora: datetime, cfg) -> str:
    alvo = next_human_start(agora, cfg)
    proximo = when_text(agora, alvo) if alvo else "no próximo dia útil"
    return cfg["auto_reply_message"].format(
        inicio=fmt_hm(parse_hm(cfg["human_start"])),
        fim=fmt_hm(parse_hm(cfg["human_end"])),
        proximo=proximo,
    )
