# Videomaker v2 — Motor Único e Autocontido ("Frida & Luna")

Pipeline completo e independente dentro da pasta `videomaker_v2`, sem dependências externas em tempo de execução e sem alterar o repositório `PiresDBA/videomaker`.

## Estrutura Integrada

- `config.py` — Bíblia Visual (`VISUAL_BIBLE`), casting emocional multi-voz (`SPEAKER_VOICE_PROFILES`), limiares acústicos (`PROSODY_LIMITS`) e perfis dos avatares (`AVATAR_PROFILES`).
- `core/script_engine.py` — Roteiros de 3 atos (450–550 palavras), gancho nos primeiros 5s, diálogo dinâmico **Frida × Luna**, direção emocional por cena (`emotion_direction`) e CTA nos últimos 10s.
- `core/voice_studio.py` — Voz local **Voice Studio** como primeira opção (`Simone-feliz` / `Frida` / `Luninha`), fallback automático para **Chirp 3 HD**, normalização fonética PT-BR, **Portão Acústico de Prosódia** e **Whisper QA**. Gemini-TTS pago e Edge TTS são proibidos. Guia de emoção: [`docs_voz_studio_instruct.md`](docs_voz_studio_instruct.md).
- `core/avatar_studio.py` — Studio Dual-PiP **Frida & Luna** (`assets/avatars/frida` e `assets/avatars/luna`) com indexação de boca em 3 níveis por RMS + gerador automático do pacote Luna (`--build-avatar luna`).
- `core/media_studio.py` — Prompts travados na Bíblia Visual + sanitizador anti-vazamento + detector de colagens + gerador de **3 Thumbnails A/B (1280×720)** de alto CTR.
- `core/flow_continuity.py` — Automação direta no Google Flow via Chrome CDP (`Nano Banana 2.1` 16:9 a 0 créditos e `Veo 3.1 - Lite` x1 8s a 10 créditos) com trava de continuidade de personagens (`Frida`/`Luna`) e cenário por fase de luz.
- `core/flow_accounts.py` — Pool multi-conta (até 5 contas Google, portas `18800..18804`) com **abertura sequencial/on-demand**, failover automático, locks/watchdog e liberação segura somente dos perfis registrados pelo motor (`--flow-accounts-status`, `--setup-flow-account`).
- `core/logging_manager.py` — Logs centrais em `logs/`, eventos de conta em `flow_accounts.jsonl`, telemetria JSONL por execução e rotação incremental/idempotente: últimos 3 projetos descompactados, antigos em ZIP + cópia preservada para limpeza manual futura.
- `core/audio_fx.py` — Sonoplastia híbrida (`Earshot` + `Freesound` via `vendor/gerenciador_efeitos_sonoros.py` atenuada <= 0.35), trilha por Ato e mastering via `SoundCraft CLI` + `-14 LUFS`.
- `core/motion_shorts.py` — Gerador de Shorts 9:16 (30–40s) com barra de progresso, Hook animado, legendas Pop coloridas por personagem e suporte opcional ao `Remotion` (`--short-engine remotion`). **Regra global:** videoclipes musicais usam crop vertical do filme, sem avatares/PiP.
- `core/long_music_video.py` — Filmes musicais longos (2+ horas) com playlist de vídeos/músicas, loop completo último→primeiro, crossfade suave, sem narração, Avatar, Flow ou Veo.
- `core/natal_music_film.py` — Filme musical de Natal: faixas `01, 02...` primeiro, demais por data de criação com uma numerada repetida a cada 5, todos os vídeos em sequência (crossfade 0,5s) e depois blocos 3 vídeos + 3 imagens com Ken Burns e partículas geradas no Blender; duração = playlist, CTA a cada 5 min.
- `core/legacy_auditor.py` — Auditoria e importação em lote dos projetos legados (`--batch-scan`, `--legacy-dir`) reaproveitando imagens limpas e recriando apenas o necessário.
- `core/self_audit.py` — Auto-auditoria final obrigatória (`artifacts/final_audit_report.json`) validando roteiro, áudio, imagens, proporções e sincronia A/V (com suporte a Gemini Vision `--vision-audit`).
- `core/delivery_audit.py` — **Porta de entrega obrigatória** (Regras 9, 13 e 27–30): auditoria visual LOCAL e determinística dos frames renderizados — whitelist/blacklist por SHA, frame×cena, tema, anti-repetição (cota + vizinhança), slow-motion sem estrobo, despedida/CTA. Reprova o vídeo antes de qualquer entrega, inclusive pelo atalho `assemble_only`.
- `core/fine_audit.py` — **Auditoria fina clip-a-clip** (Regra 30): compara 2–3 frames de CADA sub-clip renderizado com o material designado (imagem do clip ou frames do vídeo da cena) e com a blacklist visual; fail-closed, gera `artifacts/fine_audit_report.json` + folha dos piores clips.
- `core/image_assignment.py` — Atribuição determinística de imagens (Regra 27): uma base por cena, cota global `MAX_SCENE_REUSE`, nunca em cenas vizinhas, casamento por tema/palavras e bloqueio da blacklist.
- `core/pacing_planner.py` — Ritmo por fala com **slow-motion de imagem parada** (Regra 28): mesma imagem base, Ken Burns suave e dissolve `SLOWMO_XFADE_SECONDS`; proibido flipbook de quadros curtos.
- `core/cta_video_overlay.py` — **CTA em vídeo** (Regra 25 revisada): `like-sem-som.mp4` no meio e `like-com-som.mp4` nos últimos 10s, chroma key `colorkey=0x00FF00:0.28:0.12`, 35% da largura no terço inferior e fade 0,2s. O áudio do CTA final é sempre silenciado (`CTA_AUDIO_MUTED=True`); o overlay `.mov` antigo está vetado.

## Google Flow sequencial e logs centrais (Regra 34)

O pipeline não inicia as cinco contas de uma vez. Ele tenta `acc_2` primeiro para imagens, abre a conta de vídeo necessária e só passa à próxima candidata após falha, ocupação ou cota esgotada. `generate_single_veo_video(..., preferred_account_id="acc_3")` permite fixar a conta preferida por cena sem desligar o failover. `FlowAccountLock` e `FlowStageWatchdog` continuam protegendo o acesso entre processos. Ao liberar uma conta, o motor confere PID dono, perfil, porta e linha de comando; Chrome preexistente ou de outro usuário/perfil não é encerrado.

As execuções ficam em `logs/projects/<slug>/` e os eventos de conta em `logs/flow_accounts.jsonl`. Execuções ativas são protegidas por marcador e nunca são arquivadas pela rotação. A cada projeto concluído inédito, `core/logging_manager.py` mantém os três últimos descompactados e cria `logs/archive/<slug>.zip` para os anteriores. A cópia descompactada também permanece em `logs/archive/unpacked/<slug>/`: a rotação não apaga nada e a exclusão futura será manual/mensal. Logs `.log` da raiz são migrados incrementalmente para `logs/legacy/` em cada execução, sem sobrescrever histórico.

A telemetria fica em `logs/telemetry/telemetry_YYYYMMDD.jsonl`, com uma cópia por execução em `logs/projects/<slug>/telemetry_<run_id>.jsonl`. Cada evento registra `run_id`, etapa, status, duração, métricas e contexto técnico seguro. Prompts, credenciais, e-mails e conteúdo de roteiro não são gravados na telemetria.

## Filmes musicais longos (2+ horas)

Use `--long-music-dir` para montar um filme musical contínuo a partir de vídeos e músicas já existentes. O modo é isolado: não gera roteiro, voz, imagem, Flow, Veo, Avatar, legenda ou Shorts.

```powershell
C:\Docling\venv\Scripts\python.exe E:\videos\videomaker_v2\pipeline_v2.py `
  --long-music-dir "E:\videos\natal\videos" `
  --long-music-tracks-dir "E:\videos\natal\musicas" `
  --long-music-output "E:\videos\natal\natal_2h30.mp4" `
  --long-music-target-hours 2.5 `
  --long-music-crossfade 1.0 `
  --long-music-resolution 1080
```

Se `--long-music-tracks-dir` for omitido, o motor procura as músicas na mesma pasta dos vídeos. Use `--long-music-tracks-dir-extra` para acrescentar outros diretórios depois do principal; a opção pode ser repetida. Sem `--long-music-output`, cria `<slug>_musical_longo.mp4` ao lado da pasta de vídeos. A duração padrão é 2,5h e o crossfade padrão é 1s. O modo não pode ser combinado com `--prompt`, `--script-file`, `--legacy-dir` ou `--batch-scan`.

O motor:

1. ordena os arquivos naturalmente (`video_2`, `video_10`) e ignora cópias duplicadas;
2. reconhece `CTA-sem-som.mp4` e `CTA-com-som.mp4` na pasta dos vídeos, sem colocá-los no loop;
3. normaliza os vídeos para 16:9 e descarta o áudio original;
4. normaliza e mixa as músicas com crossfade;
5. monta um ciclo que inclui a transição do último para o primeiro;
6. repete o ciclo até a duração-alvo;
7. aplica o CTA sem som a cada 5 minutos e o CTA final com áudio;
8. valida duração, resolução e presença de áudio;
9. remove intermediários após o sucesso.

Para renders mais leves, use `--long-music-resolution 720`. Use `--long-music-keep-work` para preservar os intermediários ou `--force` para sobrescrever a saída. Em falhas, a área de trabalho sempre é preservada para inspeção.

### Filme musical de Natal ( playlist numerada + imagens com partículas )

Use `--natal-music-dir` quando a pasta já contém `*.mp4` na raiz, fotos em `imagens*/` e músicas em `musicas/`. É um modo isolado, sem voz, Flow, Veo, Avatar ou legendas. A duração é a soma das músicas da playlist (com as repetições), não um alvo em horas.

```powershell
C:\Docling\venv\Scripts\python.exe E:\videos\videomaker_v2\pipeline_v2.py `
  --natal-music-dir "E:\natal-vintage" `
  --natal-music-output "E:\natal-vintage\natal_vintage_musical.mp4" `
  --natal-music-resolution 1080
```

O motor:

1. coloca as faixas `01, 02, 03...` no começo e as demais em ordem de data de criação do arquivo;
2. repete uma faixa numerada a cada 5 faixas normais (ciclando `01, 02, ...`);
3. normaliza as músicas a -14 LUFS e faz crossfade de **10 s** entre todas elas (curva S: a que sai desaparece aos poucos enquanto a seguinte entra);
4. exibe todos os vídeos em sequência com crossfade suave de 0,5s;
5. depois intercala blocos de 3 vídeos + 3 imagens até esgotar as fotos; cada foto ganha Ken Burns (zoom/pan, micro-rotação e respiro de luz) mais overlays RGBA contextuais — flocos ou bolinhas de neve caindo na vertical/diagonal, estrelas, fumo, folhas, corações (cenas de amor/carinho), notas musicais flutuantes (coral/banda na rua) e luzinhas natalinas (ruas e praças);
6. mantém uma marca d'água animada “Merry Christmas” discreta no canto direito durante todo o filme e, nos primeiros segundos, a saudação “Merry Christmas / A Fifties Christmas” em **Script BL** (script vintage com traço reforçado e kerning preservado), escrita letra a letra por uma ponta dourada que deixa stardust dourado em cada letra;
7. aplica o CTA sem som a cada 5 minutos e o CTA com som nos últimos segundos;
8. valida duração, resolução e presença de áudio e grava um manifesto ao lado do MP4.

Os overlays são gerados no Blender (`scripts/render_natal_particles.py`, fontes vintage `VLADIMIR.TTF`/`BASKVILL.TTF`) e cacheados em `assets/reference/natal_particles/`. Use `--natal-force-particles` para regerá-los.

Use `--natal-no-cta` para desligar o CTA, `--natal-force-particles` para regerar os overlays, `--natal-music-resolution 720` para um render mais leve e `--force` para sobrescrever a saída. O módulo também roda sozinho: `python core/natal_music_film.py --source <pasta> --output <arquivo.mp4>`.

## Auditoria de áudio — os ouvidos do aplicativo

**Earshot é os ouvidos do Videomaker v2.** Toda auditoria, validação ou julgamento de áudio (voz, SFX, mix, sincronia, loudness, cortes, ruído, naturalidade) DEVE ser feito com `bin/earshot.exe` (`measure`, `critique`, `timeline`, `sheet`, `compare`, `ab`). Não use outros aplicativos como árbitro de áudio — `ffmpeg`/`ffprobe` servem apenas para conversão e metadados brutos.

```powershell
$env:PATH = "E:\videos\videomaker_v2\bin;" + $env:PATH
earshot critique <video_ou_audio> --json
earshot measure <wav> --json
```

O resultado deve ser citado com números (LUFS, dBTP, onsets/s, sync, veredito). Ver Regra 22 do `CONTRATO_MOTOR_V2.md`.

## Porta de entrega obrigatória (visual)

Nenhum vídeo é entregue sem passar por `core/delivery_audit.py`, acionado dentro de `run_final_audit` tanto no `pipeline_v2.py` quanto no atalho `work/assemble_only.py`. Se reprovar, o MP4 é movido para `output/_rejected/`:

```powershell
python core/delivery_audit.py primeiro-dia-de-praia-v7
python core/delivery_audit.py --build-index   # regera o pool aprovado (v5 + v6)
python work/build_v7.py                        # roteiro narrado + vozes locais + pacing + imagens
```

Evidência: `artifacts/delivery_audit_report.json` + `artifacts/fine_audit_report.json` + folhas de contato em `work/delivery_audit/` e `work/fine_audit/`.

O que a porta reprova hoje (todas as regras são bloqueantes):

| Regra | Reprova quando |
| --- | --- |
| 27 | imagem fora do pool aprovado/na blacklist, mesma imagem em cenas vizinhas ou em mais de `MAX_SCENE_REUSE` cenas, tema forte divergente (concha/creme/gaivota/balde) |
| 28 | slow-motion com imagens diferentes na cena, quadro < 0,60s, dissolve < 0,35s, variações com sim < 0,90 |
| 29 | menos de 55% de cenas narradas ou > 2 cenas seguidas só de personagens |
| 30 | qualquer sub-clip cujo frame não corresponda ao material designado, ou que se pareça com material vetado |
| 25 | plano de CTA ausente, overlay do meio fora de 35–65% da duração, overlay final a mais de 10s do fim, ou voz do CTA final não silenciada |

A despedida canônica fica em `assets/reference/goodbye/despedida_subscribe.mp4` (sem áudio). O CTA usa os arquivos em `assets/reference/overlays/` (cópia local dos `.mp4` baixados; nunca versionados). Ver `core/cta_video_overlay.py` e o teste `python -m unittest tests.test_pipeline_v2 -k cta_video_overlay`.

## Cérebro do repositório (Graphify)

O grafo local é a primeira fonte de consulta sobre arquitetura e relações entre módulos. Ele fica em `graphify-out/` (ignorado pelo Git) e deve ser atualizado após cada commit de código:

```powershell
graphify update E:\videos\videomaker_v2
graphify export wiki
graphify query "como o Flow abre e libera contas?"
```

A atualização incremental reextrai somente arquivos novos ou modificados. O relatório `graphify-out/GRAPH_REPORT.md` e o índice `graphify-out/wiki/index.md` registram os nós, arestas, comunidades e alertas de integridade.

## Exemplos de Uso

```powershell
# 1) Escanear e auditar todos os vídeos existentes em E:\videos
python E:\videos\videomaker_v2\pipeline_v2.py --batch-scan E:\videos

# 2) Importar e refazer um vídeo legado no motor v2 (reaproveitando o que prestar)
python E:\videos\videomaker_v2\pipeline_v2.py --legacy-dir E:\videos\e-se-os-cachorros-pudessem-falar-por-um-dia --burn-captions

# 3) Gerar apenas o pacote de Avatar da Luna (base + 4 vídeos via Flow Veo)
python E:\videos\videomaker_v2\pipeline_v2.py --build-avatar luna --stage avatar-only

# 4) Aprender e conectar contas Google Flow passo a passo (50 creditos/dia por conta)
python E:\videos\videomaker_v2\pipeline_v2.py --learn-flow-accounts
python E:\videos\videomaker_v2\pipeline_v2.py --flow-accounts-status

# 5) Rodar todos os testes automatizados
python E:\videos\videomaker_v2\tests\test_pipeline_v2.py
```

## Ferramentas catalogadas nesta revisão (Regras 25–34)

| Ferramenta | O que faz |
| --- | --- |
| `python work/build_v7.py --stage all` | Roteiro narrado, vozes locais, pacing slow-motion e imagens curadas do pool. |
| `python work/finalize_v7.py` | Fecha o episódio: pacing → imagens → montagem com auditoria → folhas de contato. |
| `python work/resume_v7_tts.py` | Retoma TTS interrompido, refazendo só o que falta e insistindo na voz local travada. |
| `python work/reaudit_v7.py` | Reexecuta a auditoria final sem re-renderizar (após corrigir metadado). |
| `python work/assemble_only.py <slug>` | Montagem 16:9 com a mesma porta de entrega obrigatória do pipeline. |
| `python work/check_xfade_duration.py` | Prova que o dissolve não encurta a timeline (não atrasa a narração). |
| `python work/audit_fino_sheets.py <slug>` | Folhas de contato: 1 frame por cena com a fala correspondente. |
| `python work/flow_video_contact.py` | Catálogo visual de todos os vídeos já gerados no Flow. |
| `python work/gerar_shorts_praia_musical.py` | 3 Shorts 9:16 do videoclipe musical da praia (refrões), sem avatares, com manifesto e SHA256. |
| `python work/verificar_shorts_musical.py` | Prova que os Shorts musicais não usam avatar: PSNR vs crop esperado + folha de contato. |
| `python -m unittest tests.test_pipeline_v2 -k cta_video_overlay` | Teste do CTA em vídeo (chroma key, tempo e silêncio da voz). |
| `python -m unittest tests.test_pipeline_v2 -k image_assignment` | Teste anti-repetição/blacklist de imagens. |
| `python -m unittest tests.test_pipeline_v2 -k slowmo` | Teste do slow-motion sem estrobo. |
| `python -m unittest tests.test_pipeline_v2 -k narration` | Teste da narração dominante. |
| `docs_voz_studio_instruct.md` | Guia de emoção do Voice Studio: `tags` vs `freeform`, pontuação e vozes locais. |
| `python -m unittest tests.test_pipeline_v2 -k flow_video_failover_opens_accounts_sequentially` | Prova failover uma conta por vez. |
| `python -m unittest tests.test_pipeline_v2 -k flow_chrome_release_only_owned_matching_profile` | Prova que só o Chrome pertencente ao motor é liberado. |
| `python -m unittest tests.test_pipeline_v2 -k log_rotation_keeps_last_three_and_is_idempotent` | Prova os últimos 3 logs, ZIP e idempotência. |
| `python -m unittest tests.test_pipeline_v2 -k long_music` | Prova o ciclo último→primeiro e um render musical curto com áudio. |
| `python work/publish_v7.py` | Publica no YouTube PT-BR só se a auditoria aprovou (todo público). |
| `python work/upload_thumb_v7.py` | Envia a thumbnail viral do episódio já publicado. |
| `python work/relatorio_aproveitamento_v7.py` | Inventário: gerados × usados, com descrição dos descartados. |
| `python work/relatorio_continuacao_praia.py` | Continuação: só material de praia NÃO usado, com descrição. |
| `python work/preparar_selecao.py` | Separa praia / avatar / palito / outros, gera carrossel com filtros. |
| `work/abrir_carrossel.bat` | Abre o carrossel da seleção no navegador. |
| `python work/verificar_videos.py` | Valida os vídeos com ffprobe e isola os corrompidos. |
| `python work/roteiro_parte2.py` | Gera o roteiro da Parte 2 (Guga, narração, SFX cartoon). |
| `python work/preparar_projeto_parte2.py` | Prepara o projeto da Parte 2 com o material selecionado. |
| `python work/finalizar_despedida_parte2.py` | Anexa a despedida canônica e a fala final. |
| `python work/reauditar_parte2.py` | Reaudita sem remontar o vídeo. |
| `python work/montar_pool.py` | Pool ampliado de imagens (Flow + primeiro vídeo). |
| `python work/construir_parte2.py` | Constrói a Parte 2 com atribuição semântica e stop-motion. |

## Videoclipe Musical da Praia ? Publicado (2026-11-30)

- **Master 16:9:** https://youtu.be/kHlXGHZpJRQ ? *Frida e Luna na Praia ? O Som da Diversao | Videoclipe Musical* (194,7 s, ~198 MB, NVENC, marca "Frida & Luna" transparente com estrelinhas animadas no canto superior direito, CTA sem som em 1:00/2:00/3:00).
- **Shorts 9:16 (sem avatares, crop puro):**
  - https://youtube.com/shorts/BYN5AtFbKlw ? *O SOM DA DIVERSAO #Shorts*
  - https://youtube.com/shorts/Lc4IvR1HMBA ? *Danca na areia com Frida e Luna! #Shorts*
  - https://youtube.com/shorts/1-P_5amhAJ4 ? *O som da diversao: Frida e Luna na praia! #Shorts*
- **Folhas de contato (visuais):** `projects/frida-luna-praia-musical/work/audit_final/contato_master_praia_musical.jpg`, `work/audit_shorts_musical/contato_shorts_musical.jpg`.
- **Laudos:** `artifacts/youtube_publish_praia_musical.json`, `artifacts/final_audit_report.json` (com secao `shorts`), `artifacts/shorts_musical_manifest.json`.
- **Ferramentas:** `work/publicar_praia_musical.py`, `work/gerar_shorts_praia_musical.py`, `work/verificar_shorts_musical.py`, `work/gerar_contato_master_praia.py`, `work/marca_transparente_nvenc_praia.py`.
- **Regra de ouro (AGENTS.md #36):** marca "Frida & Luna" colorida com estrelinhas animadas em TODOS os videos musicais.
