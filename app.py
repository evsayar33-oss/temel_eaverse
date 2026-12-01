from __future__ import annotations
import pandas as pd
import streamlit as st
from config import HORIZONS
from storage import load_latest

st.set_page_config(page_title="Temel Eaverse",layout="wide")
st.title("Temel Eaverse")
st.markdown("[Durum merkezi: testler ve veri kapsamı](https://github.com/evsayar33-oss/temel_eaverse/blob/main/STATUS.md) · [Çalışma hataları](https://github.com/evsayar33-oss/temel_eaverse/actions)")
st.caption("Sermaye akışı · makro · likidite · kurumsal pozisyon · teknik zamanlama")
payload=load_latest()
cells=payload.get("cells",[])
meta=payload.get("metadata",{})
research=payload.get("fusion_research",{})
if not cells:
    st.warning("Henüz gözlem yok.")
    st.stop()
if not research:
    st.info("Eski araştırma arşivi görüntüleniyor. Birleşik V1 gözlemi henüz çalışmadı.")
st.caption("Araştırma/Paper gözlemidir. Canlı işlem izni veya kanıtlanmış kazanç değildir.")
c1,c2,c3,c4=st.columns(4)
c1.metric("Varlık × vade",len(cells))
c2.metric("Kayıtlı hipotez",research.get("registered_methods",0))
c3.metric("İleri karar",research.get("decision_count",0))
c4.metric("Ölçülmüş sonuç",research.get("outcome_count",0))
st.caption(f"Son gözlem: {meta.get('observed_at','—')} UTC")
labels={key:item["label"] for key,item in HORIZONS.items()}

def family(cell):
    f=(cell.get("evidence") or {}).get("fusion") or {}
    return f.get("families",{})

def direction(v):
    return {1:"Pozitif",-1:"Negatif",0:"Nötr",None:"Veri yok"}.get(v,"Veri yok")

def overview(c):
    f=family(c);coverage=(c.get("evidence") or {}).get("fusion_coverage") or {}
    return {"Varlık":c["asset"],"Vade":labels.get(c["horizon"],c["horizon"]),
            "Akış (mn USD)":c.get("flow_usd_m"),"Akış vadesi":"1 gün bağlamı" if c["horizon"]=="4S" else labels.get(c["horizon"]),
            "Sermaye":direction(f.get("flow")),"İstatistik":direction(f.get("statistics")),
            "Likidite":direction(f.get("liquidity")),"Makro":direction(f.get("macro")),
            "Pozisyon":direction(f.get("position")),"Rotasyon":direction(f.get("rotation")),
            "Teknik":direction(f.get("technical")),"Yerel piyasa":direction(f.get("native")),
            "Rejim":direction(f.get("regime")),"Hesaplandı":coverage.get("evaluated"),"Eksik":coverage.get("missing")}
st.subheader("Tüm varlıklar ve tüm vadeler")
df=pd.DataFrame([overview(c) for c in cells])
h=st.selectbox("Vade",["Tümü",*labels.values()])
st.dataframe(df if h=="Tümü" else df[df["Vade"]==h],hide_index=True,use_container_width=True)
st.subheader("İleri test ve yöntem karşılaştırması")
st.caption("Aynı varlık, vade, karar zamanı ve referans fiyatlarla karşılaştırılır. Bekle/azaltma nakit (SGOV) anlamına gelir; açığa satış yok.")
tracks=research.get("tracks",[])
if tracks:
    summary=[{"Varlık/vade":r["track"],"Durum":r["status"],"Karar":r["scheduled"],"Sonuç":r["priced"],
              "Kilitli hipotez":r.get("candidate") or "Henüz yok","Holdout":r.get("holdout_windows",0)} for r in tracks]
    st.dataframe(pd.DataFrame(summary),hide_index=True,use_container_width=True)
    choice=st.selectbox("İleri test ayrıntısı", [r["track"] for r in tracks])
    r=next(r for r in tracks if r["track"]==choice)
    if r.get("controls"):
        st.dataframe(pd.DataFrame([{"Karşılaştırma":k,"Eş örnek":v["n"],"Kapsam":v["coverage"],
          "Maliyet sonrası ek getiri":v["mean_delta"],"Güven aralığı":v["ci95"]} for k,v in r["controls"].items()]),hide_index=True)
    st.json({k:v for k,v in r.items() if k not in ("controls","shadow_methods","training_lock")})
    shadow=r.get("shadow_methods",{})
    if shadow:
        st.dataframe(pd.DataFrame([{"Yöntem":k,"Örnek":v[0],"Net fark (20bp)":v[1]} for k,v in shadow["results"].items()]),hide_index=True)
else:
    st.info("İlk gerçek vade sonuçları bekleniyor. Veri eksikliği sıfır getiri sayılmaz.")
st.subheader("Eksik veri ve bağımsız ileri test")
st.caption("Her yöntem için ayrı vade penceresi; veri geldiğinde yeniden değerlendirme. Onay veya terfi değildir.")
st.markdown("[Ayrıntılı kontrol raporu](https://github.com/evsayar33-oss/temel_eaverse/blob/main/COVERAGE.md)")
from pathlib import Path
import json
from fusion_coverage import method_details, summary as coverage_summary
coverage_path=Path("state/coverage_forward/report.json")
if coverage_path.exists():
    state=json.loads(coverage_path.read_text())
    st.dataframe(pd.DataFrame(coverage_summary(state)),hide_index=True)
    cov_choice=st.selectbox("Eksik veri / ileri test varlık-vade",list(state["tracks"]))
    cov_filter=st.selectbox("Yöntem filtresi",["Tümü","Şu an veri eksik","Henüz fiyatlı sonucu yok","İleri fiyat bekliyor","Fiyatla ölçülmüş"])
    details=method_details(state,cov_choice)
    if cov_filter=="Şu an veri eksik":details=[d for d in details if not d["available_now"]]
    elif cov_filter=="Henüz fiyatlı sonucu yok":details=[d for d in details if not d["priced_windows"]]
    elif cov_filter=="İleri fiyat bekliyor":details=[d for d in details if d["pending"]]
    elif cov_filter=="Fiyatla ölçülmüş":details=[d for d in details if d["priced_windows"]]
    st.dataframe(pd.DataFrame([{"Yöntem":d["method"],"Mevcut veri":"Var" if d["available_now"] else "Eksik",
        "Eksik faktör":", ".join(d["missing_factors"]),"İleri pencere":"Bekliyor" if d["pending"] else "—",
        "Fiyatlı":d["priced_windows"],"Fiyatlanamadı":d["unpriceable_windows"],
        **{f"Net fark {c}bp":v for c,v in d["mean_excess_by_cost_bps"].items()}} for d in details]),hide_index=True)
else:
    st.info("Ayrı ileri araştırmanın ilk gerçek gözlemi bekleniyor.")
with st.expander("Geçmiş arşiv araştırması (yalnız keşif)"):
    from pathlib import Path
    import json
    rpath=Path("state/fusion_replay.json")
    if rpath.exists():
        r=json.loads(rpath.read_text())
        st.caption(r["note"])
        tracks=r.get("tracks",[])
        if tracks:
            chosen=st.selectbox("Arşiv varlık/vade",[x["track"] for x in tracks])
            item=next(x for x in tracks if x["track"]==chosen)
            st.json({k:v for k,v in item.items() if k!="results"})
            st.dataframe(pd.DataFrame(item["results"],columns=r["format"]),hide_index=True)
    else:st.info("İlk sınırlı arşiv taraması henüz tamamlanmadı.")
with st.expander("Kaynak tarihi ve kanıt"):
    st.json({"source_manifest":meta.get("source_manifest"),"unavailable":meta.get("source_unavailable"),
             "data_quality":(payload.get("controls") or {}).get("data_quality"),
             "corroboration":(payload.get("controls") or {}).get("corroboration"),
             "context":payload.get("source_context")})
    asset=st.selectbox("Varlık",sorted({c["asset"] for c in cells}))
    horizon=st.selectbox("Ayrıntı vadesi",list(labels),format_func=labels.get)
    st.json(next(c["evidence"] for c in cells if c["asset"]==asset and c["horizon"]==horizon))

