"""Teste: centragem das variáveis pela mediana da safra (XGBoost só óptico, safra + blocos).

Uso: python 05_classificacao/02_teste_centragem_safra.py 05_classificacao/01_c1_multissafra.py <saida.csv>
"""
import sys, pandas as pd, importlib.util
from sklearn.metrics import f1_score
s=importlib.util.spec_from_file_location("c1",sys.argv[1]);c1=importlib.util.module_from_spec(s);s.loader.exec_module(c1)
w=pd.concat([c1.carregar(a) for a in range(2017,2026)],ignore_index=True); w["dobra"]=w.bloco_50km.map(c1.dobra_do_bloco)
opt=[f"{v}|{f}" for v in c1.rf_mod.OPTICO for f in c1.rf_mod.FASES]+c1.FEN_OPT
wc=w.copy(); wc[opt]=w[opt]-w.groupby("ano")[opt].transform("median")
cfg={"max_depth":6,"learning_rate":0.1}
res=[]
for nome,d in (("centrado",wc),):
    p=c1.validar(d,opt,"XGB",cfg,"safra+blocos")
    r=c1.metricas(d,p).assign(variante=nome); res.append(r); print(r.round(3).to_string(),flush=True)
pd.concat(res).to_csv(sys.argv[2],index=False)
