# Bot de resposta automática Shopee (PRATIK) — v2

Responde a mensagem automática **fora** do horário de atendimento humano.
Horários, feriados e texto ficam em `config.json` (padrão: humano seg–sex 13h30–15h30).

## Instalar (Windows)
```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
```

## Usar
1. `python bot.py --login` — loga na Central do Vendedor, volta ao terminal e aperta ENTER (uma vez).
2. `python bot.py --dry-run --once` — mostra quem seria respondido, sem enviar. **Rode antes de tudo.**
3. `python bot.py` — roda de verdade, a cada 20 minutos (`loop_interval_seconds`), no máximo 3 respostas por ciclo e 1 a 3 minutos entre elas.

## Regras
- Fora da janela humana, em fins de semana e em feriados: responde.
- Dentro da janela humana: fica em espera.
- Cada comprador recebe no máximo 1 resposta a cada 12h (`cooldown_hours`).
- A mensagem diz quando a equipe volta ("hoje/amanhã/segunda-feira às 13h30").
- Para mudar horário: edite `human_start`, `human_end`, `human_days` (0=segunda) e `holidays`.
  Acrescente os feriados municipais de São Carlos, que não estão na lista.

## Status: em teste
A Shopee já mostrou verificação humana ("teste") e a página `/verify/traffic/error` com este bot, até em dry-run. O bot **para** quando detecta isso (código de saída 2) e nunca tenta resolver nem driblar a verificação: resolva você mesmo no navegador. Não trate como pronto para rodar sem acompanhar. Alternativa estável: API oficial da Shopee Open Platform.

## Limites
- Não está incluso nada para esconder que é automação (como o bot antigo fazia). Isso não é
  necessário e aumenta o risco, não diminui.
- Se a Shopee mudar a tela, os seletores `data-cy` no topo de `bot.py` precisam de ajuste.
- `profile/` guarda sua sessão: não compartilhe nem suba no GitHub (já está no `.gitignore`).
- Testes do horário: `python -m unittest`.

## Rodar sempre que o PC estiver ligado
1. Faça os passos "Instalar" e "Usar" 1 e 2 uma vez, na mão.
2. Dê dois cliques em `instalar_tarefa.bat`: o bot passa a abrir sozinho quando você entra no Windows (e reinicia se cair).
3. No PC dedicado: Configurações de energia > nunca suspender; entrar no Windows automaticamente; BIOS em "voltar ao ligar após queda de energia".
4. A resposta automática nativa da Shopee fica DESLIGADA (não conta para a taxa de resposta). O bot digita a mensagem no chat, como uma pessoa, e isso conta. Com o PC desligado ninguém responde: os chats esperam até o PC ligar ou o horário humano.
5. Olhe `bot.log` de vez em quando. Se a Shopee pedir login de novo, rode `python bot.py --login`.
