# Bolso Feliz — rodando na nuvem (GitHub Actions)

Este repositório mantém o Bolso Feliz funcionando sem depender do seu computador.
A cada 5 minutos o GitHub liga uma máquina, verifica se chegou a hora de publicar,
publica no grupo e desliga. O histórico fica salvo no próprio repositório.

## Como funciona

1. O GitHub acorda o robô a cada 5 minutos (`cron` no arquivo `.github/workflows/bolso.yml`).
2. Ele lê o `settings.json` (horários, filtros, palavras de busca).
3. Se algum horário do dia está vencendo, busca produto na Shopee, escreve a mensagem com a IA e envia pelo WhatsApp.
4. O histórico (`data/bolsofeliz.db`) é salvo de volta no repositório.

## Configuração única (segredos)

Em **Settings → Secrets and variables → Actions**, crie estes segredos:

| Nome | Valor |
| --- | --- |
| `SHOPEE_APP_ID` | ID do app de afiliado da Shopee |
| `SHOPEE_APP_SECRET` | segredo do app da Shopee |
| `UAZAPI_INSTANCE_TOKEN` | token da instância na UAZAPI |
| `WHATSAPP_GROUP_ID` | ID do grupo de destino |
| `GROQ_API_KEY` | opcional: chave grátis da Groq (console.groq.com/keys) |

Sem os quatro primeiros o robô acorda, mas não envia nada.
Sem a chave da Groq ele publica do mesmo jeito, só que com frases prontas no lugar da IA.

## Mudar horários ou filtros

Edite o `settings.json` direto no GitHub (lápis → commit). Vale no ciclo seguinte, sem reiniciar nada.

- `janela_inicio` / `janela_fim`: horário de funcionamento.
- `mensagens_por_hora`: quantas mensagens por hora.
- `tolerancia_minutos`: até quantos minutos depois do horário ainda vale publicar.
- `palavras_de_busca`: nichos pesquisados.

## Pausar

- Temporário: troque `"modo": "automatico"` por `"modo": "teste"` no `settings.json`.
- De vez: em **Actions → Bolso Feliz → ⋯ → Disable workflow**.

## Ver o que aconteceu

**Actions → Bolso Feliz →** escolha uma execução → **Rodar um ciclo** (mostra a mensagem montada)
ou **Salvar histórico**.

## Rodar na mão

**Actions → Bolso Feliz → Run workflow**.
