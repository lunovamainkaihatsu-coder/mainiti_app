"""Day343 — 人生の価値創造工房"""
import os
from datetime import date
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
from storage import (SCHEMA,REFS,Store,record,encode,opts,dependent_count,evaluation,task_summary,csv_zip,IDEA_STATES)

st.set_page_config(page_title="人生の価値創造工房",page_icon="💡",layout="wide")
st.markdown("""<style>
.block-container{max-width:1160px;padding-top:2rem}
[data-testid="stMetric"]{background:rgba(49,120,145,.10);padding:16px;border-radius:14px}
</style>""",unsafe_allow_html=True)
db=Store(os.environ.get("VALUE_STUDIO_DATA",str(Path(__file__).parent/"data"/"studio.json")))
try: data=db.load()
except Exception as e:
    st.error(f"データを読み込めません。元のファイルを保全してください: {e}");st.stop()
today=date.today()
TITLES={"resources":"💎 自分の資源","needs":"🔍 ニーズ発見","ideas":"💡 アイデア工房","targets":"👥 ターゲット設計","values":"🎁 価値設計","tests":"🧪 アイデア検証","tasks":"🚀 事業化ロードマップ"}
LABELS={"description":"内容","usage":"活用できそうな場面","audience":"想定する利用者","problem":"困りごと","evidence":"観察・根拠・出典","existing":"既存の解決方法","concept":"アイデアの概要","basis":"評価の理由・未確認の仮説","scene":"利用シーン","channel":"届ける方法","benefit":"利用者への価値","difference":"既存サービスとの差別化","delivery":"提供方法","pricing":"料金・収益モデルの仮説","hypothesis":"検証する仮説","method":"検証方法","criteria":"確認したい基準","result":"検証結果・気づき","next_step":"改善・次の一歩","action":"具体的な行動"}
SCORES={"demand":"需要の仮説","feasibility":"実現性の仮説","uniqueness":"独自性の仮説"}
st.title("💡 人生の価値創造工房")
st.caption("VALUE STUDIO / DAY 343")
st.write("自分の資源と、誰かの困りごとをつないでみる。")
if st.session_state.get("flash"): st.success(st.session_state.pop("flash"))
def save(msg="保存しました"):
    try: db.save(data)
    except Exception as e: st.error(f"保存できませんでした: {e}");st.stop()
    st.session_state["flash"]=msg;st.rerun()
def title_for(table,uid):
    return next((r["title"] for r in data[table] if r["id"]==uid),"未設定")
def ref_select(table,label,key,selected=None,optional=False):
    ids=[r["id"] for r in data[table]]
    if optional: ids=["",*ids]
    if not ids: return None
    return st.selectbox(label,ids,index=ids.index(selected) if selected in ids else 0,format_func=lambda i:title_for(table,i)+" ("+i[:6]+")" if i else "未設定",key=key)
def editor(table,row=None):
    refs=REFS.get(table,{})
    if table!="ideas" and any(not data[parent] for parent in refs.values()):
        st.info("先にアイデア工房でアイデアを登録してください。");return
    r=row or {};key=table+"_"+(r["id"] if row else "new")
    with st.form(key):
        v={"title":st.text_input("タイトル（必須）",r.get("title",""),max_chars=200).strip(),
           "date":st.date_input("記録日",date.fromisoformat(r.get("date",today.isoformat())),min_value=date(1900,1,1),max_value=date(2200,12,31)).isoformat()}
        for field in SCHEMA[table]:
            if field in v: continue
            if field in refs:
                parent=refs[field]
                v[field]=ref_select(parent,"関連する"+{"resources":"資源","needs":"ニーズ","ideas":"アイデア"}[parent],key+field,r.get(field),table=="ideas")
            elif opts(table,field):
                choices=opts(table,field)
                v[field]=st.selectbox("種類" if field=="kind" else "状態",choices,index=choices.index(r.get(field,choices[0])),key=key+field)
            elif field in SCORES:
                v[field]=st.select_slider(SCORES[field],list(range(6)),value=r.get(field,0),format_func=lambda n:"未評価" if n==0 else str(n),key=key+field)
            elif field=="deadline":
                use=st.checkbox("予定日を設定する",bool(r.get(field)))
                deadline=st.date_input("予定日",date.fromisoformat(r.get(field) or today.isoformat()),min_value=date(1900,1,1),max_value=date(2200,12,31))
                v[field]=deadline.isoformat() if use else ""
            else: v[field]=st.text_area(LABELS[field],r.get(field,""),max_chars=10000,key=key+field)
        submitted=st.form_submit_button("保存",type="primary")
    if submitted:
        if not v["title"]: st.warning("タイトルを入力してください。");return
        if row: row.update(v)
        else: data[table].append(record(**v))
        save()
def show(table,r):
    with st.container(border=True):
        st.subheader(r["title"])
        st.caption(" ・ ".join(str(r[k]) for k in ("date","kind","state") if r.get(k)))
        for field,parent in REFS.get(table,{}).items():
            if r[field]: st.caption(TITLES[parent]+"："+title_for(parent,r[field]))
        if table=="ideas":
            st.caption(" / ".join(SCORES[k]+"："+(str(r[k]) if r[k] else "未評価") for k in SCORES))
        if r.get("deadline"): st.caption("予定日："+r["deadline"])
        for k,label in LABELS.items():
            if r.get(k): st.markdown("**"+label+"**");st.text(r[k])
def section(table):
    st.header(TITLES[table])
    mode=st.radio("操作",["一覧","新規登録","編集・削除"],horizontal=True,key=table+"_mode")
    if mode=="新規登録": editor(table);return
    if mode=="編集・削除":
        rows={r["id"]:r for r in data[table]}
        if not rows: st.info("まだ記録がありません。");return
        uid=st.selectbox("記録を選択",list(rows),format_func=lambda i:rows[i]["title"]+" ("+i[:6]+")",key=table+"_edit")
        editor(table,rows[uid])
        children=dependent_count(data,table,uid)
        if children: st.caption(f"関連記録が{children}件あります。先に関連を解除または編集・削除してください。")
        if st.checkbox("削除を確認",key="confirm_"+uid) and st.button("削除",disabled=bool(children),key="delete_"+uid):
            data[table]=[r for r in data[table] if r["id"]!=uid];save("削除しました")
        return
    q=st.text_input("検索",key=table+"_q").strip().casefold()
    rows=list(data[table])
    if "idea_id" in SCHEMA[table]:
        selected=ref_select("ideas","関連アイデアで絞り込む",table+"_filter",optional=True)
        if selected: rows=[r for r in rows if r["idea_id"]==selected]
    rows=[r for r in rows if not q or q in " ".join(str(v) for k,v in r.items() if k!="id").casefold()]
    if not rows: st.info("該当する記録はありません。")
    if table=="tasks":
        rows=sorted(rows,key=lambda r:(r["deadline"] or "9999-12-31",r["date"]))
    else: rows=sorted(rows,key=lambda r:r["date"],reverse=True)
    for r in rows: show(table,r)
pages=["🏠 価値創造工房",*[TITLES[k] for k in ("resources","needs","ideas","targets","values","tests")],"📊 可能性分析",TITLES["tasks"],"⚙️ データ管理"]
page=st.sidebar.radio("メニュー",pages)
st.sidebar.caption("仮説を小さく試し、学んだことを記録する。")
if page==pages[0]:
    cols=st.columns(4)
    for c,t,label in zip(cols,("resources","needs","ideas","tests"),("資源","ニーズ","アイデア","検証記録")): c.metric(label,len(data[t]))
    st.subheader("アイデアの進行状況")
    if not data["ideas"]: st.info("アイデア工房から企画を登録できます。")
    for r in data["ideas"]:
        done,total=task_summary(data,r["id"])
        with st.container(border=True):
            st.subheader(r["title"]);st.caption(r["state"])
            st.caption(f"ロードマップ：完了 {done}/{total} 件")
            if total: st.progress(done/total)
elif page in TITLES.values(): section(next(k for k,v in TITLES.items() if v==page))
elif page==pages[7]:
    st.header("📊 可能性分析")
    st.caption("需要・実現性・独自性は本人の仮説（1〜5）で、成功や収益の予測ではありません。未評価は平均に含めません。")
    rows=data["ideas"]
    if not rows: st.info("アイデアを登録してください。")
    else:
        summary=[{"アイデア":r["title"],"需要":r["demand"] or None,"実現性":r["feasibility"] or None,"独自性":r["uniqueness"] or None,"参考平均":evaluation(r),"根拠":r["basis"]} for r in rows]
        frame=pd.DataFrame(summary)
        st.dataframe(frame,hide_index=True,use_container_width=True)
        plot=frame.melt(id_vars="アイデア",value_vars=["需要","実現性","独自性"],var_name="指標",value_name="評価").dropna(subset=["評価"])
        if not plot.empty: st.plotly_chart(px.bar(plot,x="アイデア",y="評価",color="指標",barmode="group",range_y=[0,5]),use_container_width=True)
        states=pd.DataFrame([{"状態":s,"件数":sum(r["state"]==s for r in rows)} for s in IDEA_STATES])
        st.plotly_chart(px.bar(states,x="状態",y="件数"),use_container_width=True)
else:
    st.header("⚙️ データ管理")
    st.caption("個人用のローカル保存。外部API・クラウド同期はありません。")
    st.download_button("JSONバックアップ",encode(data),"ValueStudio.json","application/json")
    st.download_button("CSV一括ZIP",csv_zip(data),"ValueStudio_CSV.zip","application/zip")
    st.warning("復元すると現在の記録が置き換わります。先にバックアップしてください。")
    upload=st.file_uploader("復元するJSON（20MB以下）",type=["json"])
    consent=st.checkbox("現在の記録を置き換えることに同意する")
    if st.button("復元",disabled=not(upload and consent),type="primary"):
        try: db.restore(upload.getvalue())
        except Exception as e: st.error(f"復元できませんでした: {e}")
        else: st.session_state["flash"]="復元しました";st.rerun()
