"""Day345 — 人生の経営研究室"""
import os
from datetime import date
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
from storage import *

st.set_page_config(page_title="人生の経営研究室",page_icon="🏢",layout="wide")
st.markdown("""<style>
.block-container{max-width:1180px;padding-top:2rem}
[data-testid="stMetric"]{background:rgba(65,100,155,.10);padding:16px;border-radius:14px}
</style>""",unsafe_allow_html=True)
db=Store(os.environ.get("BUSINESS_LAB_DATA",str(Path(__file__).parent/"data"/"lab.json")))
try: data=db.load()
except Exception as e:
    st.error(f"データを読み込めません。元ファイルを保全してください: {e}");st.stop()
today=date.today()
PAGES={"knowledge":"📚 経営知識データベース","philosophy":"💎 経営哲学","competitors":"🔍 競合分析","strategies":"🎯 経営戦略","models":"💼 ビジネスモデル","kpis":"📊 KPI管理","practice":"🧪 経営実践ノート"}
st.title("🏢 人生の経営研究室")
st.caption("BUSINESS LAB / DAY 345")
st.write("経営の知識を蓄積し、仮説と実践をつなげる。")
if st.session_state.get("flash"): st.success(st.session_state.pop("flash"))

def save(msg="保存しました"):
    try: db.save(data)
    except Exception as e: st.error(f"保存できませんでした: {e}");st.stop()
    st.session_state["flash"]=msg;st.rerun()
def title_for(table,i): return next((r["title"] for r in data[table] if r["id"]==i),"未設定")
def select_ref(table,label,key,current=None,optional=False):
    ids=[r["id"] for r in data[table]]
    if optional: ids=["",*ids]
    if not ids: return None
    return st.selectbox(label,ids,index=ids.index(current) if current in ids else 0,format_func=lambda i:title_for(table,i)+" ("+i[:6]+")" if i else "未設定",key=key)
def editor(table,row=None):
    r=row or {};key=table+"_"+(r["id"] if row else "new")
    with st.form(key):
        v={"title":st.text_input("タイトル（必須）",r.get("title",""),max_chars=200).strip(),
           "date":st.date_input("記録日",date.fromisoformat(r.get("date",today.isoformat())),min_value=date(1900,1,1),max_value=date(2200,12,31)).isoformat()}
        for k in SCHEMA[table]:
            if k in v: continue
            if k in REFS.get(table,{}):
                parent=REFS[table][k];v[k]=select_ref(parent,"関連"+TITLES[parent],key+k,r.get(k),True)
            elif k in OPTIONS:
                options=OPTIONS[k]
                v[k]=st.selectbox({"area":"分野","horizon":"期間","state":"状態","direction":"目標条件"}[k],options,index=options.index(r.get(k,options[0])),key=key+k)
            elif k=="target": v[k]=st.number_input("目標値",min_value=-1e15,max_value=1e15,value=float(r.get(k,0)),step=1.0,format="%.6f")
            elif k=="deadline":
                use=st.checkbox("目標日を設定する（任意）",bool(r.get(k)))
                day=st.date_input("目標日",date.fromisoformat(r.get(k) or today.isoformat()),min_value=date(1900,1,1),max_value=date(2200,12,31))
                v[k]=day.isoformat() if use else ""
            elif k=="unit": v[k]=st.text_input("単位（必須）",r.get(k,""),max_chars=100).strip()
            else: v[k]=st.text_area(LABELS[k],r.get(k,""),max_chars=10000,key=key+k)
        submit=st.form_submit_button("保存",type="primary")
    if submit:
        if not v["title"] or (table=="kpis" and not v["unit"]):
            st.warning("必須項目を入力してください。");return
        if row: row.update(v)
        else: data[table].append(record(**v))
        save()
def show(table,r):
    with st.container(border=True):
        st.subheader(r["title"])
        st.caption(" ・ ".join(str(r[k]) for k in ("date","area","horizon","state") if r.get(k)))
        for k,p in REFS.get(table,{}).items():
            if r[k]: st.caption("関連"+TITLES[p]+"："+title_for(p,r[k]))
        if table=="kpis":
            h=history(data,r["id"]);last=h[-1] if h else None
            st.caption(f'目標：{r["target"]:g} {r["unit"]} {r["direction"]}'+(" / "+r["deadline"] if r["deadline"] else ""))
            st.caption("最新実績："+(f'{last["actual"]:g} {r["unit"]}（{last["date"]}）' if last else "未計測"))
            st.write(kpi_status(r,last["actual"] if last else None))
        for k,label in LABELS.items():
            if r.get(k): st.markdown("**"+label+"**");st.text(r[k])
def section(table,header=True):
    if header: st.header(PAGES[table])
    mode=st.radio("操作",["一覧","新規登録","編集・削除"],horizontal=True,key=table+"_mode")
    if mode=="新規登録": editor(table);return
    if mode=="編集・削除":
        rows={r["id"]:r for r in data[table]}
        if not rows: st.info("まだ記録がありません。");return
        uid=select_ref(table,"編集する記録",table+"_edit")
        editor(table,rows[uid])
        children=dependents(data,table,uid)
        if children: st.caption(f"関連記録が{children}件あります。先に関連を解除または削除してください。")
        if st.checkbox("削除を確認",key="confirm_"+uid) and st.button("削除",disabled=bool(children),key="delete_"+uid):
            data[table]=[r for r in data[table] if r["id"]!=uid];save("削除しました")
        return
    q=st.text_input("検索",key=table+"_q").strip().casefold()
    rows=[r for r in data[table] if not q or q in " ".join(str(v) for k,v in r.items() if k!="id").casefold()]
    if not rows: st.info("該当する記録はありません。")
    for r in sorted(rows,key=lambda r:r["date"],reverse=True): show(table,r)
def kpi_log():
    if not data["kpis"]: st.info("先にKPIを登録してください。");return
    uid=select_ref("kpis","対象KPI","kpi_log")
    kpi=next(r for r in data["kpis"] if r["id"]==uid)
    day=st.date_input("計測日",today,min_value=date(1900,1,1),max_value=date(2200,12,31))
    rows=history(data,uid)
    old=next((r for r in rows if r["date"]==day.isoformat()),None)
    key=uid+day.isoformat()
    with st.form("measurement_"+key):
        actual=st.number_input("実績値（"+kpi["unit"]+"）",min_value=-1e15,max_value=1e15,value=float(old["actual"] if old else 0),step=1.0,format="%.6f")
        note=st.text_area("計測メモ",old["note"] if old else "",max_chars=10000)
        submit=st.form_submit_button("実績を保存",type="primary")
    if submit: upsert_measurement(data,uid,day.isoformat(),actual,note);save()
    if old and st.checkbox("選択日の実績を削除する",key="confirm_"+key) and st.button("削除",key="delete_"+key):
        data["measurements"]=[r for r in data["measurements"] if r["id"]!=old["id"]];save("削除しました")
    if rows:
        frame=pd.DataFrame([{"日付":r["date"],"実績":r["actual"],"メモ":r["note"]} for r in rows])
        fig=px.line(frame,x="日付",y="実績",markers=True,labels={"実績":"実績（"+kpi["unit"]+"）"})
        fig.add_hline(y=kpi["target"],line_dash="dash",annotation_text="現在の目標")
        st.plotly_chart(fig,use_container_width=True)
        st.dataframe(frame,hide_index=True,use_container_width=True)
    else: st.caption("計測記録はまだありません。")
pages=["🏠 経営研究室",*PAGES.values(),"📖 経営計画書","⚙️ データ管理"]
page=st.sidebar.radio("メニュー",pages)
st.sidebar.caption("仮説と確認できた事実を区別する。")
if page==pages[0]:
    cols=st.columns(4)
    for c,t,l in zip(cols,("knowledge","strategies","models","kpis"),("経営知識","戦略","モデル","KPI")): c.metric(l,len(data[t]))
    st.subheader("進行中の戦略")
    active=[r for r in data["strategies"] if r["state"]=="進行中"]
    if not active: st.caption("進行中の戦略はありません。")
    for r in active: show("strategies",r)
    st.subheader("KPIの最新記録")
    for r in data["kpis"]: show("kpis",r)
elif page==PAGES["kpis"]:
    st.header(page)
    st.caption("目標と実績は本人入力の数値です。計測期間・単位を揃えて記録してください。")
    mode=st.radio("機能",["KPI一覧・設定","実績記録・推移"],horizontal=True,key="kpi_menu")
    if mode=="KPI一覧・設定": section("kpis",header=False)
    else: kpi_log()
elif page in PAGES.values(): section(next(k for k,v in PAGES.items() if v==page))
elif page==pages[-2]:
    st.header("📖 経営計画書")
    st.caption("記録を選んだ種類ごとに整理してMarkdownへ出力します。外部調査・自動事業評価は行いません。")
    title=st.text_input("計画書タイトル","経営計画書",max_chars=300)
    options=[k for k in SCHEMA if k!="measurements"]
    selected=st.multiselect("含める項目",options,default=["philosophy","strategies","models","kpis"],format_func=lambda k:TITLES[k])
    if selected and title.strip():
        st.write("収録件数："+str(sum(len(data[k]) for k in selected)))
        st.download_button("計画書をMarkdownで保存",plan_export(data,title.strip(),selected),"BusinessPlan.md","text/markdown")
    else: st.info("タイトル・項目を選択してください。")
else:
    st.header("⚙️ データ管理")
    st.caption("個人用のローカル保存。外部API・クラウド同期なし。")
    st.download_button("JSONバックアップ",encode(data),"BusinessLab.json","application/json")
    st.download_button("CSV一括ZIP",csv_zip(data),"BusinessLab_CSV.zip","application/zip")
    st.warning("復元すると現在の記録が置き換わります。先にバックアップしてください。")
    upload=st.file_uploader("復元するJSON（20MB以下）",type=["json"])
    confirm=st.checkbox("現在の記録を置き換えることに同意する")
    if st.button("復元",disabled=not(upload and confirm),type="primary"):
        try: db.restore(upload.getvalue())
        except Exception as e: st.error(f"復元できませんでした: {e}")
        else: st.session_state["flash"]="復元しました";st.rerun()
