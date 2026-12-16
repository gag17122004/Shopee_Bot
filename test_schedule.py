import json
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from schedule_logic import build_message, next_human_start, should_auto_reply

CFG = json.loads((Path(__file__).parent / "config.json").read_text(encoding="utf-8"))
TZ = ZoneInfo("America/Sao_Paulo")


def dt(s):
    return datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=TZ)


class Horario(unittest.TestCase):
    # 2026-12-14 é segunda-feira
    def test_humano_dentro_da_janela(self):
        self.assertFalse(should_auto_reply(dt("2026-12-14 13:30"), CFG))
        self.assertFalse(should_auto_reply(dt("2026-12-14 15:29"), CFG))

    def test_auto_fora_da_janela(self):
        self.assertTrue(should_auto_reply(dt("2026-12-14 13:29"), CFG))
        self.assertTrue(should_auto_reply(dt("2026-12-14 15:30"), CFG))
        self.assertTrue(should_auto_reply(dt("2026-12-14 03:00"), CFG))
        self.assertTrue(should_auto_reply(dt("2026-12-14 23:59"), CFG))

    def test_fim_de_semana_sempre_auto(self):
        self.assertTrue(should_auto_reply(dt("2026-12-19 14:00"), CFG))  # sábado
        self.assertTrue(should_auto_reply(dt("2026-12-20 14:00"), CFG))  # domingo

    def test_feriado_sempre_auto(self):
        self.assertTrue(should_auto_reply(dt("2026-12-25 14:00"), CFG))  # sexta, Natal

    def test_proximo_atendimento(self):
        self.assertEqual(next_human_start(dt("2026-12-14 16:00"), CFG), dt("2026-12-15 13:30"))
        self.assertEqual(next_human_start(dt("2026-12-14 08:00"), CFG), dt("2026-12-14 13:30"))
        self.assertEqual(next_human_start(dt("2026-12-18 16:00"), CFG), dt("2026-12-21 13:30"))  # sex -> seg
        self.assertEqual(next_human_start(dt("2026-12-24 16:00"), CFG), dt("2026-12-28 13:30"))  # pula Natal

    def test_texto(self):
        self.assertIn("amanhã às 13h30", build_message(dt("2026-12-14 16:00"), CFG))
        self.assertIn("hoje às 13h30", build_message(dt("2026-12-14 08:00"), CFG))
        self.assertIn("segunda-feira (21/12) às 13h30", build_message(dt("2026-12-19 10:00"), CFG))
        self.assertIn("das 13h30 às 15h30", build_message(dt("2026-12-14 16:00"), CFG))


if __name__ == "__main__":
    unittest.main()
