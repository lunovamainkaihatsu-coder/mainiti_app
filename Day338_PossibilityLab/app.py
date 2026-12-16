"""Day338 — 人生の可能性研究所"""
import os
import random
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
from storage import AREAS, STATES, RESULTS, IDEAS, Store, record, encode, csv_zip, area_counts

st.set_page_config(page_title="人生の可能性研究所", page_icon="🔬", layout="wide")
st.markdown("""<style>
.block-container{max-width:1150px;padding-top:2rem}
[data-testid="stMetric"]{background:rgba(31,143,128,.09);border-radius:14px;padding:15px}
</style>""",unsafe_allow_html=True)

db = Store(os.environ.get("POSSIBILITY_LAB_DATA",str(Path(__file__).parent/"data"/"lab.json")))
try:
    data = db.load()
except Exception as e:
    st.error(f"データを読み込めません。元のファイルを保全してください: {e}")
    st.stop()

today = date.today()
pages = ["🏠 研究所","🔭 興味レーダー","🧪 人生実験室","🌱 未経験リスト","💡 発見ノート","🗺️ 可能性マップ","🎲 今日の実験","⚙️ データ管理"]
st.title("🔬 人生の可能性研究所")
st.caption("POSSIBILITY LAB  /  DAY 338")
st.write("気になったことを、小さく試す。休むことも、途中でやめることも、自由です。")
if st.session_state.get("flash"):
    st.success(st.session_state.pop("flash"))

def save(msg="保存しました"):
    try:
        db.save(data)
    except Exception as e:
        st.error(f"保存に失敗しました: {e}")
        st.stop()
    st.session_state.flash=msg
    st.rerun()

def add(table, **fields):
    r = record(**fields)
    data[table].append(r)
    return r

def delete(table, row):
    data[table]=[r for r in data[table] if r["id"]!=row["id"]]
    save("削除しました")

def matches(table):
    c1,c2=st.columns(2)
    area=c1.selectbox("分野",["すべて",*AREAS],key="filter_area_"+table)
    query=c2.text_input("キーワード",key="filter_q_"+table).strip().casefold()
    return sorted([r for r in data[table] if (area=="すべて" or r["area"]==area) and (not query or query in " ".join(str(v) for k,v in r.items() if k!="id").casefold())],key=lambda r:r["date"],reverse=True)

def select_row(table):
    rows={r["id"]:r for r in data[table]}
    if not rows:
        st.info("まだ記録がありません。")
        return None
    choice=st.selectbox("記録を選択",list(rows),format_func=lambda i:f'{rows[i]["title"]} / {rows[i]["date"]}',key="select_"+table)
    return rows[choice]

def defaults(table):
    common=dict(title="",area=AREAS[0],date=today.isoformat())
    extras={
        "interests": dict(curiosity=0,state=STATES[0],note=""),
        "experiments": dict(hypothesis="",action="",state=RESULTS[0],result="",learning="",next_step=""),
        "wish": dict(state="いつか",note=""),
        "discoveries": dict(note="",source=""),
    }
    return {**common,**extras[table]}

def editor(table,row=None):
    r=row or defaults(table)
    k=table+"_"+(row["id"] if row else "new")
    with st.form(k,clear_on_submit=row is None):
        title=st.text_input("タイトル（必須）",r["title"],max_chars=200)
        c1,c2=st.columns(2)
        area=c1.selectbox("分野",AREAS,index=AREAS.index(r["area"]))
        day=c2.date_input("記録日",date.fromisoformat(r["date"]),min_value=date(1900,1,1),max_value=date(2200,12,31))
        extras={}
        if table=="interests":
            extras["curiosity"]=st.select_slider("興味の強さ（任意）",options=list(range(6)),value=r["curiosity"],format_func=lambda x:"未評価" if x==0 else "★"*x)
            extras["state"]=st.selectbox("今の状態",STATES,index=STATES.index(r["state"]))
            extras["note"]=st.text_area("どんなところが気になる？",r["note"],max_chars=10000)
        elif table=="experiments":
            extras["hypothesis"]=st.text_area("仮説：試すと何が分かりそう？",r["hypothesis"],max_chars=10000)
            extras["action"]=st.text_area("小さな行動：何を試す？",r["action"],max_chars=10000)
            extras["state"]=st.selectbox("状態",RESULTS,index=RESULTS.index(r["state"]))
            extras["result"]=st.text_area("結果：何が起きた？",r["result"],max_chars=10000)
            extras["learning"]=st.text_area("気づき：何が分かった？",r["learning"],max_chars=10000)
            extras["next_step"]=st.text_area("次に試したいこと（任意）",r["next_step"],max_chars=10000)
            discovery=st.checkbox("気づきを発見ノートにも登録する")
        elif table=="wish":
            opts=["いつか","試した","今はお休み"]
            extras["state"]=st.selectbox("状態",opts,index=opts.index(r["state"]))
            extras["note"]=st.text_area("試したい理由・メモ",r["note"],max_chars=10000)
        else:
            extras["note"]=st.text_area("気づいたこと",r["note"],max_chars=10000)
            extras["source"]=r["source"]
        submit=st.form_submit_button("保存する",type="primary")
    if submit:
        if not title.strip():
            st.warning("タイトルを入力してね。")
            return
        fields=dict(title=title.strip(),area=area,date=day.isoformat(),**extras)
        if row:
            row.update(fields)
            saved=row
        else:
            saved=add(table,**fields)
        if table=="experiments" and discovery and extras["learning"].strip():
            existing=next((x for x in data["discoveries"] if x["source"]==saved["id"]),None)
            values=dict(title=title.strip(),area=area,date=day.isoformat(),note=extras["learning"],source=saved["id"])
            if existing: existing.update(values)
            else: add("discoveries",**values)
        save()

def card(row,table):
    with st.container(border=True):
        st.subheader(row["title"])
        st.caption(" ・ ".join([row["area"],row["date"],row.get("state","")]).rstrip(" ・"))
        if table=="interests" and row["curiosity"]: st.caption("興味："+"★"*row["curiosity"])
        labels={"note":"メモ" if table!="discoveries" else "発見","hypothesis":"仮説","action":"行動","result":"結果","learning":"気づき","next_step":"次の一歩"}
        for key,label in labels.items():
            if row.get(key):
                st.markdown("**"+label+"**")
                st.text(row[key])
        if table=="wish" and st.button("実験計画に追加",key="convert_"+row["id"]):
            # Leave the wish intact; mark it tried only after the experience.
            add("experiments",title=row["title"],area=row["area"],date=today.isoformat(),hypothesis=row["note"],action="",state="計画中",result="",learning="",next_step="")
            save("人生実験室に計画を追加しました")

def section(table,title):
    st.header(title)
    mode=st.radio("操作",["一覧","新規登録","編集・削除"],horizontal=True,key="mode_"+table)
    if mode=="新規登録":
        editor(table)
    elif mode=="編集・削除":
        row=select_row(table)
        if row:
            editor(table,row)
            if st.checkbox("この記録を削除する",key="confirm_"+row["id"]) and st.button("削除を実行",key="delete_"+row["id"]):
                delete(table,row)
    else:
        rows=matches(table)
        if not rows: st.info("該当する記録はまだありません。")
        for row in rows: card(row,table)

page=st.sidebar.radio("メニュー",pages)
st.sidebar.caption("成功・失敗ではなく、好奇心を記録する。")

if page==pages[0]:
    c=st.columns(4)
    c[0].metric("興味",len(data["interests"]))
    c[1].metric("実験",len(data["experiments"]))
    c[2].metric("未経験リスト",sum(r["state"]=="いつか" for r in data["wish"]))
    c[3].metric("発見",len(data["discoveries"]))
    st.subheader("最近の研究記録")
    recent=sorted([(r,t) for t in ("interests","experiments","discoveries") for r in data[t]],key=lambda x:x[0]["date"],reverse=True)[:6]
    if not recent: st.info("興味レーダーから、気になることを1つ記録してみよう。")
    for row,t in recent: card(row,t)
elif page==pages[1]:
    section("interests","🔭 興味レーダー")
elif page==pages[2]:
    section("experiments","🧪 人生実験室")
elif page==pages[3]:
    section("wish","🌱 未経験リスト")
elif page==pages[4]:
    section("discoveries","💡 発見ノート")
elif page==pages[5]:
    st.header("🗺️ 可能性マップ")
    st.caption("これは記録の分布であり、能力・適性・将来の可能性を判定するものではありません。")
    df=pd.DataFrame(area_counts(data))
    if df[["興味","実験","発見"]].sum().sum()>0:
        long=df.melt(id_vars="分野",var_name="記録",value_name="件数")
        st.plotly_chart(px.bar(long,x="分野",y="件数",color="記録",barmode="group"),use_container_width=True)
        counts=df.set_index("分野")
        st.dataframe(counts,use_container_width=True)
        exp=pd.DataFrame(data["experiments"])
        if not exp.empty:
            progress=exp["state"].value_counts().rename_axis("状態").reset_index(name="件数")
            st.plotly_chart(px.bar(progress,x="状態",y="件数",title="実験の状態"),use_container_width=True)
    else: st.info("記録が増えると、分野ごとの活動が表示されます。")
elif page==pages[6]:
    st.header("🎲 今日の実験")
    st.caption("提案はあくまでヒント。やらない選択もできます。")
    area=st.selectbox("気になる分野",["すべて",*AREAS])
    pool=[i for i in IDEAS if area=="すべて" or i[0]==area]
    pool += [(r["area"],r["title"]) for r in data["wish"] if r["state"]=="いつか" and (area=="すべて" or r["area"]==area)]
    if st.button("提案を見る / 別の提案",type="primary") or st.session_state.get("idea") not in pool:
        st.session_state.idea=random.choice(pool)
    a,title=st.session_state.idea
    with st.container(border=True):
        st.caption(a)
        st.subheader(title)
        if st.button("実験計画に追加"):
            add("experiments",title=title,area=a,date=today.isoformat(),hypothesis="",action="",state="計画中",result="",learning="",next_step="")
            save("実験計画に追加しました")
else:
    st.header("⚙️ データ管理")
    st.caption("個人用のローカル保存です。外部APIへの送信やクラウド同期はありません。")
    st.download_button("JSONバックアップ",encode(data),"PossibilityLab.json","application/json")
    st.download_button("CSV一括ZIP",csv_zip(data),"PossibilityLab_CSV.zip","application/zip")
    st.divider()
    st.warning("復元すると現在の記録が置き換わります。先にバックアップを保存してください。")
    upload=st.file_uploader("復元するJSON（20MB以下）",type=["json"])
    consent=st.checkbox("現在の記録を置き換えることに同意する")
    if st.button("復元",disabled=not (upload and consent),type="primary"):
        try:
            db.restore(upload.getvalue())
        except Exception as e:
            st.error(f"復元に失敗しました: {e}")
        else:
            st.session_state.flash="復元しました"
            st.rerun()
