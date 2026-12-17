"""Day339 Life Strategy — Streamlit."""
import os
from datetime import date
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
from storage import (AREAS, SWOT, HORIZONS, STATES, PLAN_TYPES, PLAN_STATES, DECISIONS,
                     SCHEMA, REFERENCES, Store, new_record, validate, encode, csv_zip, dependent_count, summarize)

st.set_page_config(page_title="人生の作戦会議",page_icon="🧭",layout="wide")
st.markdown("""<style>
.block-container{max-width:1200px;padding-top:2rem}
[data-testid="stMetric"]{background:rgba(47,99,153,.10);padding:16px;border-radius:12px}
</style>""",unsafe_allow_html=True)
db=Store(os.environ.get("LIFE_STRATEGY_DATA",str(Path(__file__).parent/"data"/"strategy.json")))
try: data=db.load()
except Exception as exc:
    st.error(f"データの読み込みに失敗しました。元ファイルを保全してください: {exc}")
    st.stop()

today=date.today()
TITLES={"situations":"📍 現状分析","swot":"🔍 SWOT分析","goals":"🎯 目標設定","strategies":"♟️ 戦略立案","plans":"🔀 プランABC","reviews":"📊 作戦レビュー"}
LABELS={"facts":"現状・事実","issues":"課題","resources":"利用できる資源・必要なもの","next_step":"次の一歩","note":"メモ","reason":"目標の理由","criteria":"達成の目安","approach":"作戦・方針","actions":"具体的な行動","risks":"リスク・制約","benefits":"メリット","trigger":"切替条件","result":"結果・変化","learning":"気づき"}
OPTIONS={"area":AREAS,"horizon":HORIZONS,"decision":DECISIONS}
st.title("🧭 人生の作戦会議")
st.caption("LIFE STRATEGY  /  DAY 339")
st.write("目標への道を整理し、必要に応じて作戦を変えていく。")
if st.session_state.get("flash"): st.success(st.session_state.pop("flash"))

def save(msg="保存しました"):
    try: db.save(data)
    except Exception as e:
        st.error(f"保存できませんでした: {e}"); return False
    st.session_state["flash"]=msg
    st.rerun()

def title_for(table,identifier):
    return next((r["title"] for r in data[table] if r["id"]==identifier),"未設定")

def select_ref(table, label, selected=None, key=None):
    rows={r["id"]:r["title"] for r in data[table]}
    if not rows: return None
    ids=list(rows)
    return st.selectbox(label,ids,index=ids.index(selected) if selected in ids else 0,format_func=lambda i:f'{rows[i]} ({i[:6]})',key=key)

def options_for(table,field):
    if field=="kind": return SWOT if table=="swot" else PLAN_TYPES
    if field=="state": return PLAN_STATES if table=="plans" else STATES
    return OPTIONS.get(field)

def editor(table,row=None):
    ref=REFERENCES.get(table)
    if ref and not data[ref[1]]:
        st.info("先に"+TITLES[ref[1]]+"で記録を登録してください。")
        return
    current=row or {}
    key=table+"_"+(row["id"] if row else "new")
    # Forms capture all values together; record IDs keep edit widgets isolated.
    with st.form(key,clear_on_submit=False):
        values={}
        values["title"]=st.text_input("タイトル（必須）",current.get("title",""),max_chars=200)
        values["date"]=st.date_input("記録日",date.fromisoformat(current.get("date",today.isoformat())),min_value=date(1900,1,1),max_value=date(2200,12,31)).isoformat()
        if ref:
            field,parent=ref
            values[field]=select_ref(parent,"関連目標" if parent=="goals" else "関連作戦",current.get(field),key=key+"_ref")
        for field in SCHEMA[table]:
            if field in values: continue
            opts=options_for(table,field)
            if opts:
                label={"area":"分野","kind":"種類","horizon":"期間","decision":"今後の方針","state":"状態"}[field]
                default=current.get(field,opts[0])
                values[field]=st.selectbox(label,opts,index=opts.index(default),key=key+field)
            elif field=="progress":
                values[field]=st.slider("自己記録の進捗（%）",0,100,current.get(field,0))
            elif field=="deadline":
                use=st.checkbox("目標日を設定する（任意）",bool(current.get(field)))
                day=st.date_input("目標日",date.fromisoformat(current.get(field) or today.isoformat()),min_value=date(1900,1,1),max_value=date(2200,12,31))
                values[field]=day.isoformat() if use else ""
            else:
                values[field]=st.text_area(LABELS[field],current.get(field,""),max_chars=10000,key=key+field)
        submitted=st.form_submit_button("保存",type="primary")
    if submitted:
        if not values["title"].strip():
            st.warning("タイトルを入力してください。"); return
        values["title"]=values["title"].strip()
        if table=="plans" and any(r["kind"]==values["kind"] and r["strategy_id"]==values["strategy_id"] and r["id"]!=current.get("id") for r in data["plans"]):
            st.warning("同じ作戦にはA・B・Cを各1件登録できます。既存のプランを編集してください。");return
        if row: row.update(values)
        else: data[table].append(new_record(**values))
        save()

def show_record(table,r):
    with st.container(border=True):
        st.subheader(r["title"])
        st.caption(" ・ ".join(str(r[k]) for k in ("date","area","kind","horizon","state","decision") if r.get(k)))
        if table in REFERENCES:
            field,parent=REFERENCES[table]
            st.caption(("目標：" if parent=="goals" else "作戦：")+title_for(parent,r[field]))
        if table=="goals":
            st.progress(r["progress"]/100,text=f'進捗 {r["progress"]}%')
            if r["deadline"]: st.caption("目標日："+r["deadline"])
        for field,label in LABELS.items():
            if r.get(field):
                st.markdown("**"+label+"**")
                st.text(r[field])

def filtered(table):
    query=st.text_input("キーワード検索",key=table+"_query").strip().casefold()
    rows=sorted(data[table],key=lambda r:r["date"],reverse=True)
    if "area" in SCHEMA[table]:
        area=st.selectbox("分野",["すべて",*AREAS],key=table+"_area")
        rows=[r for r in rows if area=="すべて" or r["area"]==area]
    if table in REFERENCES:
        field,parent=REFERENCES[table]
        options=["",*[r["id"] for r in data[parent]]]
        ref=st.selectbox("関連記録",options,format_func=lambda i:title_for(parent,i) if i else "すべて",key=table+"_filter")
        if ref: rows=[r for r in rows if r[field]==ref]
    return [r for r in rows if not query or query in " ".join(str(v) for k,v in r.items() if k!="id").casefold()]

def section(table):
    st.header(TITLES[table])
    mode=st.radio("操作",["一覧","新規登録","編集・削除"],horizontal=True,key=table+"_mode")
    if mode=="新規登録": editor(table);return
    if mode=="編集・削除":
        selected=select_ref(table,"編集する記録",key=table+"_edit")
        if not selected:
            st.info("まだ記録がありません。");return
        row=next(r for r in data[table] if r["id"]==selected)
        editor(table,row)
        children=dependent_count(data,table,selected)
        if children: st.caption(f"関連記録が{children}件あります。先に関連記録を削除または別の目標・作戦へ移してください。")
        if st.checkbox("削除を確認",key="confirm_"+selected) and st.button("削除",disabled=bool(children),key="delete_"+selected):
            data[table]=[r for r in data[table] if r["id"]!=selected];save("削除しました")
        return
    rows=filtered(table)
    if not rows: st.info("該当する記録はありません。");return
    if table=="swot":
        cols=st.columns(2)
        for i,kind in enumerate(SWOT):
            with cols[i%2]:
                st.subheader(kind)
                for r in rows:
                    if r["kind"]==kind: show_record(table,r)
    elif table=="plans":
        for strategy in data["strategies"]:
            group=[r for r in rows if r["strategy_id"]==strategy["id"]]
            if not group: continue
            st.subheader(strategy["title"])
            by_type={r["kind"]:r for r in group}
            matrix={"比較項目":["タイトル","方針","メリット","制約・リスク","必要な資源","切替条件","状態"]}
            for kind in PLAN_TYPES:
                r=by_type.get(kind)
                matrix[kind]=[r[k] if r else "—" for k in ("title","approach","benefits","risks","resources","trigger","state")]
            st.dataframe(pd.DataFrame(matrix),hide_index=True,use_container_width=True)
            for r in group: show_record(table,r)
    else:
        for r in rows: show_record(table,r)

pages=["🏠 作戦本部",*TITLES.values(),"⚙️ データ管理"]
page=st.sidebar.radio("メニュー",pages)
st.sidebar.caption("計画の変更・保留も選択肢です。")
if page==pages[0]:
    stats=summarize(data)
    cols=st.columns(4)
    for col,k,label in zip(cols,stats,["登録目標","進行中の作戦","プラン候補・記録","レビュー"]):
        col.metric(label,stats[k])
    st.subheader("目標の状況")
    if data["goals"]:
        frame=pd.DataFrame(data["goals"])
        counts=frame["state"].value_counts().rename_axis("状態").reset_index(name="件数")
        st.plotly_chart(px.bar(counts,x="状態",y="件数"),use_container_width=True)
        for r in data["goals"]:
            show_record("goals",r)
    else: st.info("目標設定から、必要なときに目標を登録できます。")
    st.subheader("最近のレビュー")
    for r in sorted(data["reviews"],key=lambda r:r["date"],reverse=True)[:3]: show_record("reviews",r)
    if not data["reviews"]: st.caption("レビューはまだありません。")
elif page in TITLES.values():
    section(next(k for k,v in TITLES.items() if v==page))
else:
    st.header("⚙️ データ管理")
    st.caption("個人用のローカル保存。API・クラウド同期はありません。")
    st.download_button("JSONバックアップ",encode(data),"LifeStrategy.json","application/json")
    st.download_button("CSV一括ZIP",csv_zip(data),"LifeStrategy_CSV.zip","application/zip")
    st.divider()
    st.warning("復元は現在の記録を置き換えます。先にバックアップを保存してください。")
    upload=st.file_uploader("JSONバックアップ（20MB以下）",type=["json"])
    confirm=st.checkbox("現在の記録を置き換えることに同意する")
    if st.button("復元",disabled=not (upload and confirm),type="primary"):
        try: db.restore(upload.getvalue())
        except Exception as e: st.error(f"復元できませんでした: {e}")
        else:
            st.session_state["flash"]="復元しました";st.rerun()
