# -*- coding: utf-8 -*-
import json
from pathlib import Path
proj=Path(r"E:\videos\videomaker_v2\projects\frida-luna-natal")
art=proj/"artifacts"
r=json.loads((art/"roteiro_musical.json").read_text(encoding="utf-8"))
r["duracao_musica_s"]=181.081
r["duracao_alvo_s"]=181.081
r["duracao_video_s"]=184.0
r["refrao"]["inicios_s"]=[50.0,122.0,164.0]
r["refrao"]["duracao_s"]=[27.0,27.0,12.0]
r["secoes"]=[
 {"inicio":0,"fim":8,"tipo":"intro","clipe":"sc_01","dur_bloco":8.0,"letra":"Flow gera fala em pt-BR: Papai Noel 'Olá! Bem-vindos ao Trenó do Coração!', Luna 'Vamos entregar presentes?', Frida 'Eu tô pronta!'."},
 {"inicio":8,"fim":50,"tipo":"verso_1","clipes":["sc_02","sc_03","sc_04","sc_05","sc_06","sc_07","sc_08"],"dur_por_clipe":6.0},
 {"inicio":50,"fim":77,"tipo":"refrao_1","clipes":["sc_12","sc_13","sc_14"],"dur_por_clipe":9.0},
 {"inicio":77,"fim":122,"tipo":"verso_2","clipes":["sc_09","sc_10","sc_11","sc_15","sc_16","sc_17"],"dur_por_clipe":7.5},
 {"inicio":122,"fim":149,"tipo":"refrao_2","clipes":["sc_12","sc_13","sc_14"],"dur_por_clipe":9.0},
 {"inicio":149,"fim":164,"tipo":"ponte","clipes":["sc_18","sc_19"],"dur_por_clipe":7.5},
 {"inicio":164,"fim":176,"tipo":"refrao_3","clipes":["sc_12","sc_13","sc_14"],"dur_por_clipe":4.0},
 {"inicio":176,"fim":184,"tipo":"despedida","clipe":"sc_20","dur_bloco":8.0,"letra":"Flow gera fala em pt-BR: Frida 'Tchau, tchau, pessoal!', Luna 'Feliz Natal!', Papai Noel 'Curtam e se inscrevam para mais aventuras da Frida e da Luna! Ho, ho, ho!'."}
]
r["regras"]=[
 "20 clipes únicos Veo de 8s; trio do refrão sc_12→sc_13→sc_14 aparece 3 vezes.",
 "A timeline é definida pela música real de 181,081s: refrões em 50/122/164s.",
 "Verso 1 usa trechos de 6s; verso 2 e ponte usam 7,5s; refrões 1 e 2 usam 9s (tpad de 1s); refrão final acelerado usa 4s; despedida tem 8s.",
 "Crossfade de 0,5s entre todos os blocos, sem cortes secos.",
 "Música cheia, sem ducking e sem narração. Somente sc_01 e sc_20 têm fala em português do Brasil; todos os clipes do meio são explicitamente SEM fala, sem diálogo e sem narração.",
 "Cenas sem texto escrito, sem legendas e sem marcas d'água. O CTA da despedida é falado em pt-BR no sc_20.",
 "Papai Noel é personagem secundário recorrente com retrato-âncora.",
 "Voice Studio não será usado até liberação; as falas de sc_01/sc_20 são geradas pelo próprio Flow."
]
(art/"roteiro_musical.json").write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf-8")

blocks=[]
for sec in r["secoes"]:
    clips=sec.get("clipes") or ([sec["clipe"]] if sec.get("clipe") else [])
    if sec.get("dur_por_clipe"):
        d=float(sec["dur_por_clipe"])
    else:
        d=float(sec.get("dur_bloco") or 0)
    for j,sid in enumerate(clips):
        st=float(sec["inicio"])+j*d
        blocks.append({"start":round(st,3),"scene_id":sid,"duration":round(d,3),"section":sec["tipo"]})
assert abs(blocks[-1]["start"]+blocks[-1]["duration"]-184.0)<0.01
(art/"timeline_final.json").write_text(json.dumps({"music_duration":181.081,"video_duration":184.0,"fade":0.5,"blocks":blocks},ensure_ascii=False,indent=2),encoding="utf-8")
# mantem o script_v2.json coerente com a primeira ocorrencia real de cada cena
sp=art/"script_v2.json"; sd=json.loads(sp.read_text(encoding="utf-8"))
def mmss(t):
    t=int(round(t)); return f"{t//60}:{t%60:02d}"
for sc in sd["scenes"]:
    b=next(x for x in blocks if x["scene_id"]==sc["scene_id"])
    sc["t_inicio"]=f"{mmss(b['start'])}-{mmss(b['start']+b['duration'])}"
sp.write_text(json.dumps(sd,ensure_ascii=False,indent=2),encoding="utf-8")
print("timeline:",len(blocks),"blocos | fim",blocks[-1]["start"]+blocks[-1]["duration"])
for b in blocks: print(f"{b['start']:6.1f} {b['scene_id']} {b['duration']:.1f}s {b['section']}")
