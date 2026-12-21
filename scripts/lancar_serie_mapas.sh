#!/bin/bash
# Lança os mapas do domínio S1 safra a safra (uma safra na fila por vez, para não lotar o projeto
# compartilhado). Para cada safra: envia os blocos que faltam (08_mapa_piloto.py pula os prontos),
# espera não haver tarefas ativas da safra e reenvia uma vez os blocos que falharam.
# Uso: bash scripts/lancar_serie_mapas.sh "2021:s2r 2025:s2r 2019:s2 2016:ls ..."  (ls = Landsat, 30 m)
cd "$(dirname "$0")/.." || exit 1
P="--project mapbiomas-brazil"
NBLOCOS=265
for item in $1; do
  ano=${item%%:*}; v=${item##*:}
  flag=""; [ "$v" = s2r ] && flag="--radar"; [ "$v" = ls ] && flag="--sensor landsat"
  # consultas ao GEE repetidas até responderem: com a rede fora, "nenhuma tarefa ativa" ou "0 blocos" falsos
  # levariam a reenviar a safra inteira
  ativas() {
    local l
    until l=$(earthengine $P task list 2>/dev/null) && [ -n "$l" ]; do sleep 300; done
    echo "$l" | grep "trigo_mapa_${v}_${ano}_" | grep -qE "READY|RUNNING"
  }
  prontos() {
    local l raiz
    until l=$(earthengine $P ls "projects/fcoliveira/assets/TRIGO/mapa_$ano" 2>/dev/null); do
      # a pasta da safra pode ainda não existir: só conta 0 se a raiz responder e não tiver a pasta
      if raiz=$(earthengine $P ls "projects/fcoliveira/assets/TRIGO" 2>/dev/null) && [ -n "$raiz" ]; then
        echo "$raiz" | grep -q "mapa_$ano$" || { echo 0; return; }
      fi
      sleep 300
    done
    echo "$l" | grep -c "p_trigo_${v}_${ano}_"
  }
  for tentativa in 1 2; do
    # na retomada (PC religado), a safra pode já estar na fila: espera antes de enviar, para não duplicar
    if ativas; then
      echo "$(date '+%m-%d %H:%M') $ano $v: tarefas já na fila; aguardando"
      while ativas; do sleep 600; done
    fi
    n=$(prontos)
    [ "$n" -ge $NBLOCOS ] && break
    echo "$(date '+%m-%d %H:%M') $ano $v: $n blocos prontos; enviando (tentativa $tentativa)"
    python 05_classificacao/08_mapa_piloto.py --ano "$ano" --dominio $flag 2>&1 | grep -c "tarefa" | sed 's/^/  tarefas enviadas: /'
    while ativas; do sleep 600; done
  done
  n=$(prontos)
  echo "$(date '+%m-%d %H:%M') $ano $v: concluída com $n de $NBLOCOS blocos"
done
