#!/bin/bash
# Retoma o processamento da série depois de religar o PC. Pode rodar quantas vezes quiser: só inicia o que
# não estiver rodando. As tarefas do GEE seguem sozinhas com o PC desligado; aqui voltam os laços locais:
#   série Sentinel  ordem em dados/intermediarios/classificacao/lancar_serie.anos        (log lancar_serie.log)
#   série Landsat   ordem em dados/intermediarios/classificacao/lancar_serie_landsat.anos (log lancar_serie_landsat.log)
#   pos_safra       área municipal, limiares, teste D, amostra 2019, teste B, app          (log pos_safra.log)
# Os lançadores pulam as safras completas e esperam as que já estão na fila (não duplicam tarefas).
# Uso: retomar        (atalho no shell)   ou   bash scripts/retomar.sh [--status]
cd "$(dirname "$0")/.." || exit 1
C=dados/intermediarios/classificacao

# processamento movido para a VM trigo-vigia (projeto GCP trigo-mask): no Mac, só mostra o estado de lá,
# para nunca haver dois orquestradores mandando tarefas. Para voltar ao Mac: apagar scripts/.na_nuvem
if [ -f scripts/.na_nuvem ]; then
  G=/usr/local/share/google-cloud-sdk/bin/gcloud
  echo "Processamento na nuvem (VM trigo-vigia). Estado de lá:"
  $G compute ssh trigo-vigia --project trigo-mask --zone us-central1-a --quiet \
    --command "PATH=\$HOME/venv/bin:\$PATH bash ~/trigo_mask/scripts/retomar.sh --status" 2>&1 | grep -v "^Using private"
  exit 0
fi

rodando() { pgrep -f "$1" >/dev/null; }

iniciar() {  # nome, padrão do processo, comando
  if rodando "$2"; then
    echo "  já rodando: $1"
  else
    nohup bash -c "$3" >/dev/null 2>&1 &
    echo "  iniciado:   $1"
  fi
}

if [ "$1" != "--status" ]; then
  echo "Retomando ($(date '+%d/%m %H:%M')):"
  iniciar "série Sentinel" "lancar_serie_mapas.sh .*:s2" \
    "bash scripts/lancar_serie_mapas.sh \"\$(cat $C/lancar_serie.anos)\" >> $C/lancar_serie.log 2>&1"
  # pausa do Landsat (prioridade às safras Sentinel do artigo): existe $C/landsat.pausado -> não religa
  if [ -f "$C/landsat.pausado" ]; then
    echo "  pausado:    série Landsat (apagar $C/landsat.pausado para retomar)"
  else
    iniciar "série Landsat" "lancar_serie_mapas.sh .*:ls" \
      "bash scripts/lancar_serie_mapas.sh \"\$(cat $C/lancar_serie_landsat.anos)\" >> $C/lancar_serie_landsat.log 2>&1"
  fi
  iniciar "pos_safra" "scripts/pos_safra.py" "python scripts/pos_safra.py >> $C/pos_safra.log 2>&1"
  # vigia: bloco em RUNNING há mais de 24 h está travado (mediana 0,3 h, máx. normal ~14 h; houve um de 87 h
  # em 2018). Cancela; o lançador reenvia os blocos que faltam na tentativa seguinte.
  python - <<'EOF' >> $C/lancar_serie.log 2>&1
import ee, time
ee.Initialize(project="mapbiomas-brazil")
agora = time.time() * 1000
for t in ee.data.getTaskList():
    if t["state"] == "RUNNING" and t["description"].startswith("trigo_"):
        h = (agora - t.get("start_timestamp_ms", agora)) / 3.6e6
        if h > 24:
            ee.data.cancelTask(t["id"])
            print(time.strftime("%m-%d %H:%M"), f"vigia: {t['description']} travado há {h:.0f} h; cancelado (será reenviado)")
EOF
  # impede o Mac de dormir enquanto o pos_safra roda (a tela pode apagar)
  pid=$(pgrep -f "scripts/pos_safra.py" | head -1)
  if command -v caffeinate >/dev/null && [ -n "$pid" ] && ! pgrep -f "caffeinate -i -w $pid" >/dev/null; then
    nohup caffeinate -i -w "$pid" >/dev/null 2>&1 &
  fi
fi

echo; echo "Últimas linhas dos logs:"
for f in lancar_serie lancar_serie_landsat pos_safra; do
  echo "— $f:"; tail -2 "$C/$f.log" 2>/dev/null | sed 's/^/    /'
done
echo; echo "Fila do GEE (tarefas trigo_ ativas):"
python - <<'EOF'
import ee
from collections import Counter
ee.Initialize(project="mapbiomas-brazil")
c = Counter(("_".join(t["description"].split("_")[:4]), t["state"]) for t in ee.data.getTaskList()
            if t["state"] in ("READY", "RUNNING") and t["description"].startswith("trigo_"))
for (k, s), n in sorted(c.items()):
    print(f"    {k:32s} {s:8s} {n}")
print("    (nenhuma)" if not c else "")
EOF
