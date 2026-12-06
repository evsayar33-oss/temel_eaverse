"""Small, read-only human report generated from the existing research records.

Calculable snapshot combinations, historical results and prospective windows
are different units. Never relabel one as another or turn missing into zero.
"""
from collections import Counter
from pathlib import Path
import json
from config import HORIZONS

ROOT_URL="https://github.com/evsayar33-oss/temel_eaverse"
RADAR_URL="https://github.com/evsayar33-oss/global_capital_radar"
FAMILY_NAMES={"flow":"Sermaye akışı","statistics":"İstatistik","liquidity":"Likidite",
              "macro":"Makro","position":"Pozisyon","rotation":"Rotasyon",
              "technical":"Teknik","native":"Yerel piyasa","regime":"Rejim"}
STATUS_NAMES={"FORWARD_PENDING":"İleri sonuç bekliyor",
              "TRAINING_DATA_OR_EDGE_INSUFFICIENT":"Eğitim verisi veya avantaj yetersiz",
              "HOLDOUT_NOT_VALIDATED":"İleri doğrulamayı geçmedi",
              "REVIEW_REQUIRED":"Bağımsız inceleme gerekli"}


def n(value):
    return f"{value:,}".replace(",",".") if isinstance(value,int) else "—"


def clean(value):
    return str(value if value is not None else "—").replace("|","\\|").replace("\n"," ")


def render(payload,history):
    m=payload.get("metadata") or {}
    f=payload.get("fusion_research") or {}
    cells=payload.get("cells") or []
    tracks=f.get("tracks") or []
    archives=history.get("tracks") or []
    if not f or not cells:
        return "# Capital Fusion — Durum merkezi\n\nYeni sürümün ilk gerçek gözlemi henüz yok.\n"
    cov=lambda c: (c.get("evidence") or {}).get("fusion_coverage") or {}
    fam=lambda c: ((c.get("evidence") or {}).get("fusion") or {}).get("families") or {}
    registered=sum(cov(c).get("registered",0) for c in cells)
    evaluable=sum(cov(c).get("evaluated",0) for c in cells)
    percent=f"%{100*evaluable/registered:.1f}".replace(".",",") if registered else "—"
    quality=(payload.get("controls") or {}).get("data_quality") or {}
    corroboration=(payload.get("controls") or {}).get("corroboration") or {}
    issues=[*quality.get("issues",[]),*corroboration.get("issues",[])]
    missing=m.get("source_unavailable") or {}
    lines=[
      "# Capital Fusion — Durum merkezi","",
      f"**Son kayıtlı gözlem (UTC):** {clean(m.get('observed_at'))}  ",
      f"**Sürüm:** {clean(f.get('version'))} · **Tür:** {'Çevrimdışı kontrol, canlı gözlem değil' if m.get('offline') else 'İlk görülen gerçek kaynaklarla araştırma'}",
      "","> Bu rapor her başarılı gözlemde otomatik yenilenir. Eski tarih görünüyorsa [gözlem iş akışına]("+ROOT_URL+"/actions/workflows/observe.yml) bak. Paper/LIVE işlem onayı değildir.","",
      "## 1. Özet","","**[Eksik veri ve yöntem bazlı bağımsız ileri test → COVERAGE.md](COVERAGE.md)**","",
      "| Ölçüm | Durum |","|---|---:|",
      f"| Varlık × vade hücresi | {n(len(cells))} |",
      f"| Kayıtlı sonlu araştırma yöntemi | {n(f.get('registered_methods'))} |",
      f"| Bu gözlemde hesaplanabilir yöntem-hücre eşleşmesi | {n(evaluable)} / {n(registered)} ({percent}) |",
      f"| Bu gözlemde hesaplanamayan eşleşme | {n(registered-evaluable)} |",
      f"| Geçmiş arşiv kararları | {n(history.get('decision_count'))} |",
      f"| Fiyatla eşleşen geçmiş pencere (örtüşme dahil) | {n(history.get('priced_count'))} |",
      f"| Örtüşmeyen fiyatlı geçmiş pencere | {n(sum(x.get('priced',0) for x in archives)) if history else '—'} |",
      f"| Ölçülen geçmiş yöntem-varlık-vade sonucu | {n(sum(x.get('measured_methods',0) for x in archives)) if history else '—'} |",
      f"| Kayıtlı ileri karar | {n(f.get('decision_count'))} |",
      f"| Sonuç kaydı oluşan ileri pencere (fiyatlanamayan dahil) | {n(f.get('outcome_count'))} |",
      f"| Raporlanan son araştırma kohortlarında fiyatlı ileri pencere | {n(sum(t.get('priced',0) for t in tracks))} |",
      f"| Bağımsız inceleme bekleyen aktif çalışma | {n(sum(t.get('status')=='REVIEW_REQUIRED' for t in tracks))} |",
      "", "**Hesaplanabilir eşleşme bir backtest sonucu değildir.** Hesaplanamayan eşleşmelerde bir veya daha fazla faktör yoktur, eskidir ya da varlığa/vadeye uygulanamaz. Bu bir yazılım hatası anlamına gelmez. Geçmiş arşiv keşfi de ileri test değildir. Yıllık vade dahil olmak üzere gelecek dönemler henüz sonuçlanmamış olabilir.",
      "", "## 2. Vade bazında araştırma","",
      "| Vade | Hesaplanabilir / kayıtlı eşleşme | Geçmiş fiyatlı pencere (örtüşmeyen) | Geçmiş yöntem sonucu | İleri çalışma | İleri fiyatlı pencere |",
      "|---|---:|---:|---:|---:|---:|",
    ]
    for key,spec in HORIZONS.items():
        cc=[c for c in cells if c["horizon"]==key]
        aa=[a for a in archives if a.get("track","").endswith("/"+key)]
        ff=[t for t in tracks if t.get("track","").endswith("/"+key)]
        lines.append(f"| {spec['label']} | {n(sum(cov(c).get('evaluated',0) for c in cc))} / {n(sum(cov(c).get('registered',0) for c in cc))} | {n(sum(a.get('priced',0) for a in aa)) if history else '—'} | {n(sum(a.get('measured_methods',0) for a in aa)) if history else '—'} | {n(len(ff))} | {n(sum(t.get('priced',0) for t in ff))} |")
    lines += ["","## 3. Veri eksikleri ve hatalar","",
              f"- **Kayıtlı kaynak kalite kontrolü:** {clean(quality.get('status'))}.",
              f"- **Bağımsız kaynak karşılaştırması:** {clean(corroboration.get('status'))}.",
              "- **Gerçek iş akışı hataları:** [Gözlem geçmişi]("+ROOT_URL+"/actions/workflows/observe.yml) · [Sağlık denetimi]("+ROOT_URL+"/actions/workflows/health.yml) · [CI]("+ROOT_URL+"/actions/workflows/ci.yml) · [Radar çalışmaları]("+RADAR_URL+"/actions). Kırmızı çalışma iş akışı başarısızlığıdır (kod, kaynak erişimi veya zamanlama); bu rapor yalnızca son kayıtlı durumu gösterir."]
    if "flow_horizons_available" in quality:
        lines += [f"- **Güncel birincil akış:** {n(quality.get('primary_current'))} / {n(quality.get('primary_expected'))} fon.",
                  f"- **Doğrulanmış akış vadeleri:** {n(quality.get('flow_horizons_available'))} / {n(quality.get('flow_horizons_expected'))}; alternatif gözlemler dahil, 4 saatlik akış iddiası yok."]
    if issues or missing:
        lines += ["","**Açık veri/teyit uyarıları:**"] + [f"- {clean(x)}" for x in issues]+[f"- {clean(k)}: {clean(v)}" for k,v in sorted(missing.items())]
    else:
        lines += ["","Kaynak kalite kontrolünde kayıtlı uyarı yok; bütün faktörlerin mevcut olduğu anlamına gelmez."]
    lines += ["","| Analiz ailesi | Faktör bulunan hücre | Faktör bulunmayan hücre |","|---|---:|---:|"]
    for k,label in FAMILY_NAMES.items():
        count=sum(fam(c).get(k) is not None for c in cells)
        lines.append(f"| {label} | {n(count)} | {n(len(cells)-count)} |")
    lines += ["","### Kaynak saatleri (UTC)","","| Kaynak | Alınan kaydın zamanı |","|---|---|"]
    for k,v in sorted((m.get("source_manifest") or {}).items()):
        lines.append(f"| {clean(k)} | {clean(v.get('observed_at'))} |")
    lines += ["","## 4. İleri test ve aday durumu",""]
    counts=Counter(t.get("status","UNKNOWN") for t in tracks)
    for k,count in sorted(counts.items()):
        lines.append(f"- **{STATUS_NAMES.get(k,clean(k))}:** {n(count)}")
    lines += ["","| Varlık / vade | Durum | Karar | Fiyatlı pencere | Aday | İleri holdout |","|---|---|---:|---:|---|---:|"]
    for t in sorted(tracks,key=lambda x:x.get("track","")):
        status=STATUS_NAMES.get(t.get("status"),clean(t.get("status")))
        lines.append(f"| {clean(t.get('track'))} | {status} | {n(t.get('scheduled'))} | {n(t.get('priced'))} | {clean(t.get('candidate') or '—')} | {n(t.get('holdout_windows',0))} |")
    lines += ["","## 5. Ayrıntılı sonuç dosyaları","",
              "- [Son analiz ve ileri test ayrıntıları](state/latest.json)",
              "- [Geçmiş araştırma: yöntem kimliği, örnek sayısı, maliyet sonrası SGOV farkı](state/fusion_replay.json)",
              "- [Yeni ileri testin dondurulmuş kararları](state/fusion_decisions.jsonl)",
              "- [Araştırma kuralları ve çalışma yöntemi](README.md)",
              "- [Global Capital Radar makro raporu]("+RADAR_URL+"/blob/main/LATEST.md)",
              "- [Global Capital Radar rotasyon raporu]("+RADAR_URL+"/blob/main/ROTATION.md)",
              "",
              "Yeni ileri sonuç ve kilitli test dosyaları yalnız gerçek sonuç oluştuğunda üretilir. Sonsuz olası formüllerin tamamı değil, kodda kayıtlı sonlu katalog araştırılır. SGOV nakit kontrolüdür; kendisine karşı ileri yatırım adayı sayılmaz.",""]
    if f.get("outcome_count",0):
        lines.insert(-2,"- [Gerçek ileri sonuç kayıtları](state/fusion_outcomes.jsonl)")
    if any(t.get("completed_trials",0)>0 for t in tracks):
        lines.insert(-2,"- [Tamamlanan kilitli test ve yöntem sonuçları](state/fusion_trials.jsonl)")
    return "\n".join(lines)


def write(payload,history,path=Path("STATUS.md")):
    temp=path.with_suffix(".tmp")
    temp.write_text(render(payload,history),encoding="utf-8")
    temp.replace(path)


if __name__=="__main__":
    p=json.loads(Path("state/latest.json").read_text())
    path=Path("state/fusion_replay.json")
    write(p,json.loads(path.read_text()) if path.exists() else {})

