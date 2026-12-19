"""Day341 — 人生の習慣工房"""
import os
from datetime import date,timedelta
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
from storage import *

st.set_page_config(page_title="人生の習慣工房",page_icon="⚙️",layout="wide")
st.markdown("""<style>
.block-container{max-width:1120px;padding-top:2rem}
[data-testid="stMetric"]{background:rgba(49,130,115,.10);padding:16px;border-radius:14px}
</style>""",unsafe_allow_html=True)
db=Store(os.environ.get("HABIT_STUDIO_DATA",str(Path(__file__).parent/"data"/"habits.json")))
try: data=db.load()
except Exception as e:
    st.error(f"データを読み込めません。元ファイルを保全してください: {e}");st.stop()
today=date.today()
st.title("⚙️ 人生の習慣工房")
st.caption("HABIT STUDIO  /  DAY 341")
st.write("続けやすい形を試しながら、自分のペースで習慣を育てる。")
if st.session_state.get("flash"): st.success(st.session_state.pop("flash"))
LABELS={"purpose":"目的","minimum":"小さく始める行動","cue":"実践のきっかけ・条件","hypothesis":"仮説","method":"試す方法","result":"結果・気づき","issue":"続けにくかった点","change":"変更案","reflection":"振り返り","anchor":"今ある習慣・きっかけ","action":"次につなげる小さな行動","note":"メモ"}
TITLES={"habits":"📝 習慣設計","experiments":"🧪 習慣実験室","improvements":"🔧 習慣改良","stacks":"🔗 習慣スタッキング"}

def save(msg="保存しました"):
    try: db.save(data)
    except Exception as e: st.error(f"保存に失敗しました: {e}");st.stop()
    st.session_state["flash"]=msg;st.rerun()

def name(uid): return next((r["title"] for r in data["habits"] if r["id"]==uid),"不明")
def select_habit(key,current=None,all_option=False):
    ids=[r["id"] for r in data["habits"]]
    if all_option: ids=["",*ids]
    if not ids: st.info("先に習慣設計から習慣を登録してください。");return None
    return st.selectbox("習慣",ids,index=ids.index(current) if current in ids else 0,format_func=lambda x:(name(x)+" ("+x[:6]+")") if x else "すべて",key=key)

def editor(table,row=None):
    if table!="habits" and not data["habits"]: st.info("先に習慣を登録してください。");return
    r=row or {};key=table+"_"+(r["id"] if row else "new")
    with st.form(key):
        v={}
        if "title" in SCHEMA[table]: v["title"]=st.text_input("タイトル（必須）",r.get("title",""),max_chars=200).strip()
        if "habit_id" in SCHEMA[table]: v["habit_id"]=select_habit(key+"_ref",r.get("habit_id"))
        start=st.date_input("開始日" if table=="experiments" else "記録日",date.fromisoformat(r.get("date",today.isoformat())),min_value=date(1900,1,1),max_value=date(2200,12,31))
        v["date"]=start.isoformat()
        for field in SCHEMA[table]:
            if field in v: continue
            if field=="area": v[field]=st.selectbox("分野",AREAS,index=AREAS.index(r.get(field,AREAS[0])))
            elif field=="state":
                opts=HABIT_STATES if table=="habits" else EXP_STATES
                v[field]=st.selectbox("状態",opts,index=opts.index(r.get(field,opts[0])))
            elif field=="days": v[field]=sorted(st.multiselect("実践したい曜日",list(range(7)),default=r.get(field,list(range(7))),format_func=lambda x:WEEKDAYS[x]))
            elif field=="favorite": v[field]=st.checkbox("お気に入りにする",r.get(field,False))
            elif field=="end": v[field]=st.date_input("終了予定日",date.fromisoformat(r.get(field,(today+timedelta(days=6)).isoformat())),min_value=date(1900,1,1),max_value=date(2200,12,31)).isoformat()
            else: v[field]=st.text_area(LABELS[field],r.get(field,""),max_chars=10000,key=key+field)
        apply=st.checkbox("変更案を習慣の『小さく始める行動』に反映する") if table=="improvements" else False
        submit=st.form_submit_button("保存",type="primary")
    if submit:
        if "title" in v and not v["title"]: st.warning("タイトルを入力してください。");return
        if table=="habits" and not v["days"]: st.warning("曜日を1つ以上選択してください。");return
        if table=="experiments" and v["date"]>v["end"]: st.warning("終了予定日は開始日以降にしてください。");return
        if table=="stacks" and (not v["anchor"].strip() or not v["action"].strip()): st.warning("きっかけと行動を入力してください。");return
        if table=="improvements" and not v["change"].strip(): st.warning("変更案を入力してください。");return
        if row: row.update(v)
        else: data[table].append(record(**v))
        if apply:
            next(h for h in data["habits"] if h["id"]==v["habit_id"])["minimum"]=v["change"]
        save()

def show(table,r):
    with st.container(border=True):
        st.subheader(r.get("title") or name(r["habit_id"]))
        st.caption(" ・ ".join(str(r[k]) for k in ("date","area","state") if r.get(k)))
        if table=="habits":
            st.caption("実践予定："+ "・".join(WEEKDAYS[d] for d in r["days"]))
            if r["favorite"]: st.caption("⭐ お気に入り")
        if table=="experiments": st.caption("対象："+name(r["habit_id"])+" / 終了予定："+r["end"])
        for field,label in LABELS.items():
            if r.get(field):
                st.markdown("**"+label+"**");st.text(r[field])
        if table=="stacks": st.info("「"+r["anchor"]+"」の後に → 「"+r["action"]+"」")

def section(table):
    st.header(TITLES[table])
    mode=st.radio("操作",["一覧","新規登録","編集・削除"],horizontal=True,key=table+"_mode")
    if mode=="新規登録": editor(table);return
    if mode=="編集・削除":
        rows={r["id"]:r for r in data[table]}
        if not rows: st.info("まだ記録がありません。");return
        uid=st.selectbox("編集する記録",list(rows),format_func=lambda x:(rows[x].get("title") or name(rows[x]["habit_id"]))+" / "+rows[x]["date"]+" ("+x[:6]+")",key=table+"_edit")
        editor(table,rows[uid])
        linked=table=="habits" and any(r["habit_id"]==uid for key in SCHEMA if key!="habits" for r in data[key])
        if linked: st.caption("関連記録があるため削除できません。状態を終了にするか、関連記録を先に削除してください。")
        if st.checkbox("削除を確認",key="confirm_"+uid) and st.button("削除",disabled=linked,key="delete_"+uid):
            data[table]=[r for r in data[table] if r["id"]!=uid];save("削除しました")
        return
    q=st.text_input("検索",key=table+"_q").strip().casefold()
    rows=[r for r in data[table] if not q or q in (" ".join(str(v) for k,v in r.items() if k!="id")+" "+name(r.get("habit_id",""))).casefold()]
    if not rows: st.info("該当する記録はありません。")
    for r in sorted(rows,key=lambda r:r["date"],reverse=True): show(table,r)

pages=["🏠 習慣工房",TITLES["habits"],TITLES["experiments"],"✅ デイリーログ",TITLES["improvements"],TITLES["stacks"],"📊 習慣分析","🏆 習慣コレクション","⚙️ データ管理"]
page=st.sidebar.radio("メニュー",pages)
st.sidebar.caption("記録しない日も、休む日も大丈夫。")
if page==pages[0]:
    cols=st.columns(4)
    active=[h for h in data["habits"] if h["state"] in HABIT_STATES[:2]]
    for col,label,value in zip(cols,["登録習慣","活動中","実験中","お気に入り"],[len(data["habits"]),len(active),sum(r["state"]=="実験中" for r in data["experiments"]),sum(r["favorite"] for r in data["habits"])]): col.metric(label,value)
    st.subheader("今日の予定")
    rows=[h for h in active if today.weekday() in h["days"] and h["date"]<=today.isoformat()]
    if not rows: st.info("今日の予定はありません。")
    for h in rows:
        log=next((r for r in data["logs"] if r["habit_id"]==h["id"] and r["date"]==today.isoformat()),None)
        with st.container(border=True):
            st.subheader(h["title"]);st.text(h["minimum"]);st.caption(log["state"] if log else "未記録")
    st.caption("実践の記録はデイリーログから入力できます。")
elif page in TITLES.values(): section(next(k for k,v in TITLES.items() if v==page))
elif page==pages[3]:
    st.header("✅ デイリーログ")
    if not data["habits"]: st.info("先に習慣を登録してください。")
    else:
        day=st.date_input("記録する日",today,min_value=date(1900,1,1),max_value=today)
        hid=select_habit("log_habit")
        old=next((r for r in data["logs"] if r["habit_id"]==hid and r["date"]==day.isoformat()),None)
        key=hid+day.isoformat()
        with st.form("log_"+key):
            outcome=st.radio("記録",LOG_STATES,index=LOG_STATES.index(old["state"]) if old else 0,horizontal=True)
            note=st.text_area("気づき・メモ",old["note"] if old else "",max_chars=10000)
            submit=st.form_submit_button("記録を保存",type="primary")
        if submit: upsert_log(data,hid,day,outcome,note);save()
        if old and st.checkbox("この日の記録を削除する",key="confirm_log_"+key) and st.button("削除",key="delete_log_"+key):
            data["logs"]=[r for r in data["logs"] if r["id"]!=old["id"]];save("削除しました")
        st.subheader("選択した日の記録")
        rows=[r for r in data["logs"] if r["date"]==day.isoformat()]
        for r in rows:
            st.write(name(r["habit_id"])+" — "+r["state"])
            if r["note"]: st.text(r["note"])
        if not rows: st.caption("未記録")
elif page==pages[6]:
    st.header("📊 習慣分析")
    end=today;period=st.selectbox("集計期間",[7,30,90],format_func=lambda n:str(n)+"日")
    start=end-timedelta(days=period-1)
    selected=select_habit("analysis_habit",all_option=True) or None
    result=summary(data,start,end,selected)
    cols=st.columns(4)
    for col,state in zip(cols,LOG_STATES): col.metric(state,result[state])
    st.metric("記録した実践日の実践率",str(result["実践率"])+"%" if result["実践率"] is not None else "—")
    st.caption("実践率 =（実践した＋少し実践した）÷ お休みを除く記録件数。未記録日・予定曜日は分母に含めません。")
    frame=pd.DataFrame(daily_counts(data,start,end,selected)).melt(id_vars="日付",var_name="状態",value_name="件数")
    st.plotly_chart(px.bar(frame,x="日付",y="件数",color="状態",barmode="stack"),use_container_width=True)
elif page==pages[7]:
    st.header("🏆 習慣コレクション")
    rows=[r for r in data["habits"] if r["favorite"]]
    if not rows: st.info("習慣設計でお気に入りに設定すると、ここに表示されます。")
    for r in rows: show("habits",r)
else:
    st.header("⚙️ データ管理")
    st.caption("個人用ローカル保存。外部API・クラウド同期なし。")
    st.download_button("JSONバックアップ",encode(data),"HabitStudio.json","application/json")
    st.download_button("CSV一括ZIP",csv_zip(data),"HabitStudio_CSV.zip","application/zip")
    st.divider()
    st.warning("復元すると現在の記録が置き換わります。先にバックアップを保存してください。")
    upload=st.file_uploader("復元するJSON（20MB以下）",type=["json"])
    confirm=st.checkbox("現在の記録を置き換えることに同意する")
    if st.button("復元",disabled=not(upload and confirm),type="primary"):
        try: db.restore(upload.getvalue())
        except Exception as e: st.error(f"復元できませんでした: {e}")
        else: st.session_state["flash"]="復元しました";st.rerun()
