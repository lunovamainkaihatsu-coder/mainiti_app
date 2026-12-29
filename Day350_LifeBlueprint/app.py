from datetime import date
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
import pandas as pd
import plotly.express as px
import streamlit as st
from storage import (PATH,HORIZONS,CATEGORIES,STATES,SCHEMAS,uid,load,save,loads,dumps,update_vision,delete_vision,delete_goal,progress)

st.set_page_config(page_title="Life Blueprint",page_icon="🧭",layout="wide")
st.markdown("""
<style>
[data-testid="stAppViewContainer"] {background:linear-gradient(145deg,#f5f8fd,#eef3f7);color:#233c56}
[data-testid="stHeader"] {background:transparent}
[data-testid="stSidebar"] {background:#e4edf7}
[data-testid="stSidebar"] p,[data-testid="stSidebar"] label {color:#233c56}
[data-testid="stMetric"] {background:white;border:1px solid #d5e1ef;border-radius:14px;padding:16px}
[data-testid="stMetric"] * {color:#233c56!important}
h1,h2,h3 {color:#224c72}
</style>
""",unsafe_allow_html=True)
try:
    db=load()
except (OSError,ValueError,TypeError) as e:
    st.error(f"データを読み込めません。上書きせず停止しました：{e}")
    st.caption(str(PATH))
    st.stop()

today=date.today().isoformat()
visions={r["id"]:r for r in db["visions"]}
goals={r["id"]:r for r in db["goals"]}

def commit():
    try:
        save(db)
    except (OSError,ValueError,TypeError) as e:
        st.error(f"保存できませんでした：{e}")
        st.stop()
    st.session_state["notice"]="保存しました。"
    st.rerun()

def write_row(group,row,fields):
    if not fields["title"].strip():
        st.warning("タイトルを入力してください。")
        return
    fields["title"]=fields["title"].strip()
    if row is None:
        db[group].append(dict(id=uid(),**fields))
    elif group=="visions":
        update_vision(db,row,fields)
    else:
        row.update(fields)
    commit()

def delete_row(group,row):
    confirm=st.checkbox("削除を確認",key="confirm-"+row["id"])
    if st.button("削除",key="delete-"+row["id"],disabled=not confirm):
        if group=="visions":
            delete_vision(db,row["id"])
        elif group=="goals":
            delete_goal(db,row["id"])
        else:
            db[group].remove(row)
        commit()

def label(mapping,k):
    return mapping[k]["title"]+" ｜ "+k[:6] if k else "未設定"

def select_goal(key):
    if not goals:
        st.info("先に分野別目標を登録してください。")
        return None
    return st.selectbox("対象の目標",list(goals),format_func=lambda k:label(goals,k),key=key)

def goal_table(rows):
    results=[]
    for r in rows:
        m,n=progress(db,r["id"],"milestones")
        a,b=progress(db,r["id"],"actions")
        results.append({"目標":r["title"],"分野":r["category"],"目安期限":r["due"],"状態":r["status"],
                        "中間目標":f"{m}/{n}" if n else "未登録","行動":f"{a}/{b}" if b else "未登録"})
    return pd.DataFrame(results)

def vision_form(row=None):
    r=row or {}
    with st.form("vision-"+r.get("id","new")):
        horizon=st.selectbox("期間",HORIZONS,index=HORIZONS.index(r.get("horizon",HORIZONS[0])))
        title=st.text_input("ビジョン名",r.get("title",""))
        detail=st.text_area("どんな日々を送りたいか",r.get("detail",""),height=140)
        if st.form_submit_button("更新" if row else "登録",type="primary"):
            write_row("visions",row,dict(horizon=horizon,title=title,detail=detail,updated=today))

def goal_form(row=None):
    r=row or {}
    with st.form("goal-"+r.get("id","new")):
        title=st.text_input("目標",r.get("title",""))
        cat=st.selectbox("分野",CATEGORIES,index=CATEGORIES.index(r.get("category","その他")))
        options=["",*visions]
        vid=st.selectbox("関連ビジョン",options,index=options.index(r.get("vision_id","")),format_func=lambda k:label(visions,k))
        detail=st.text_area("達成の目安・理由",r.get("detail",""))
        due=st.date_input("目安期限",date.fromisoformat(r.get("due",today)),min_value=date(1900,1,1),max_value=date(2200,12,31))
        status=st.selectbox("状態",STATES,index=STATES.index(r.get("status",STATES[0])))
        if st.form_submit_button("更新" if row else "登録",type="primary"):
            write_row("goals",row,dict(title=title,category=cat,vision_id=vid,detail=detail,due=due.isoformat(),status=status))

def step_form(group,gid,row=None):
    r=row or {}
    with st.form(group+"-"+r.get("id","new-"+gid)):
        title=st.text_input("タイトル",r.get("title",""))
        due=st.date_input("目安期限",date.fromisoformat(r.get("due",goals[gid]["due"])),min_value=date(1900,1,1),max_value=date(2200,12,31))
        note=st.text_area("メモ・具体的な内容",r.get("note",""))
        done=st.checkbox("完了",r.get("done",False))
        if st.form_submit_button("更新" if row else "登録"):
            write_row(group,row,dict(goal_id=gid,title=title,due=due.isoformat(),note=note,done=done))

def text_form(group,row=None):
    r=row or {}
    with st.form(group+"-"+r.get("id","new")):
        title=st.text_input("タイトル",r.get("title",""))
        detail=st.text_area("内容",r.get("detail",""),height=120)
        fields=dict(title=title,detail=detail)
        if group=="notes":
            d=st.date_input("記録日",date.fromisoformat(r.get("date",today)),min_value=date(1900,1,1),max_value=date(2200,12,31))
            fields["date"]=d.isoformat()
        if st.form_submit_button("更新" if row else "登録"):
            write_row(group,row,fields)

if "notice" in st.session_state:
    st.toast(st.session_state.pop("notice"),icon="✅")
with st.sidebar:
    st.title("🧭 Life Blueprint")
    st.caption("Day 350 / 365")
    page=st.radio("メニュー",["ダッシュボード","未来ビジョン","人生の価値観","分野別目標","ロードマップ","マイルストーン","アクションプラン","未来設計ノート","進捗レポート","データ管理"])
    st.divider()
    st.caption("計画はいつでも見直せる。")

if page=="ダッシュボード":
    st.title("人生の未来設計図")
    st.write("大切なことを軸に、これからの暮らしを描く。")
    c=st.columns(4)
    c[0].metric("ビジョン",len(visions))
    c[1].metric("登録目標",len(goals))
    c[2].metric("達成",sum(r["status"]=="達成" for r in goals.values()))
    c[3].metric("完了した行動",sum(r["done"] for r in db["actions"]))
    st.subheader("未来のビジョン")
    for horizon in HORIZONS:
        rows=[r for r in visions.values() if r["horizon"]==horizon]
        with st.expander(horizon,expanded=bool(rows)):
            if not rows:
                st.caption("未登録")
            for r in rows:
                st.markdown("**"+r["title"]+"**")
                st.write(r["detail"])
    st.subheader("次に取り組む行動")
    pending=sorted([r for r in db["actions"] if not r["done"] and goals[r["goal_id"]]["status"] not in ("達成","保留","見直し")],key=lambda r:r["due"])
    if pending:
        for r in pending[:8]:
            st.write(f'{r["due"]} ｜ {goals[r["goal_id"]]["title"]} — {r["title"]}')
    else:
        st.caption("表示対象の未完了行動はありません。")

elif page=="未来ビジョン":
    st.title("🌟 未来ビジョン")
    vision_form()
    st.subheader("登録済みビジョン")
    for r in sorted(visions.values(),key=lambda r:HORIZONS.index(r["horizon"])):
        with st.expander(r["horizon"]+" ｜ "+r["title"]):
            vision_form(r)
            st.caption("削除すると関連する目標は残り、ビジョンとの接続と変更履歴だけが解除・削除されます。")
            delete_row("visions",r)

elif page=="人生の価値観":
    st.title("🧭 人生の価値観")
    st.caption("大切にしたいことや、意思決定の基準を自由に記録します。")
    text_form("values")
    for r in db["values"]:
        with st.expander(r["title"]):
            text_form("values",r)
            delete_row("values",r)

elif page=="分野別目標":
    st.title("🎯 分野別目標")
    goal_form()
    cat=st.selectbox("分野で絞り込み",["すべて",*CATEGORIES])
    keyword=st.text_input("キーワード検索")
    rows=[r for r in goals.values() if (cat=="すべて" or r["category"]==cat) and keyword.casefold() in (r["title"]+" "+r["detail"]).casefold()]
    if rows:
        st.dataframe(goal_table(rows),hide_index=True,use_container_width=True)
    for r in rows:
        with st.expander(r["title"]+" ｜ "+r["status"]):
            goal_form(r)
            st.caption("削除すると関連するマイルストーンと行動も削除されます。")
            delete_row("goals",r)

elif page=="ロードマップ":
    st.title("🗺️ ロードマップ")
    statuses=st.multiselect("表示する状態",STATES,default=STATES)
    items=[r for r in goals.values() if r["status"] in statuses]
    points=[]
    for g in items:
        points.append({"期限":g["due"],"目標":label(goals,g["id"]),"項目":g["title"],"種類":"目標"})
        for group,kind in [("milestones","中間目標"),("actions","行動")]:
            for r in db[group]:
                if r["goal_id"]==g["id"]:
                    points.append({"期限":r["due"],"目標":label(goals,g["id"]),"項目":r["title"],"種類":kind})
    if points:
        frame=pd.DataFrame(points)
        frame["期限"]=pd.to_datetime(frame["期限"])
        fig=px.scatter(frame,x="期限",y="目標",color="種類",symbol="種類",hover_name="項目",
                       color_discrete_sequence=["#315f92","#71a6a5","#d0a36d"])
        fig.update_traces(marker=dict(size=12))
        fig.update_layout(height=max(360,100+len(items)*45))
        st.plotly_chart(fig,use_container_width=True)
        st.dataframe(frame.sort_values("期限"),hide_index=True,use_container_width=True)
    else:
        st.info("表示する目標がありません。")
    st.caption("点は目安期限です。予定の長さや達成の確実性を示しません。")

elif page in ("マイルストーン","アクションプラン"):
    group="milestones" if page=="マイルストーン" else "actions"
    st.title(("🏁 " if group=="milestones" else "🚀 ")+page)
    gid=select_goal("step-"+group)
    if gid:
        done,count=progress(db,gid,group)
        if count:
            st.progress(done/count,text=f"完了 {done}/{count} 件")
        step_form(group,gid)
        for r in sorted([r for r in db[group] if r["goal_id"]==gid],key=lambda r:(r["done"],r["due"])):
            with st.expander(("✅ " if r["done"] else "⬜ ")+r["title"]+" ｜ "+r["due"]):
                step_form(group,gid,r)
                delete_row(group,r)

elif page=="未来設計ノート":
    st.title("📖 未来設計ノート")
    text_form("notes")
    for r in sorted(db["notes"],key=lambda r:r["date"],reverse=True):
        with st.expander(r["date"]+" ｜ "+r["title"]):
            text_form("notes",r)
            delete_row("notes",r)
    st.subheader("ビジョンの変更履歴")
    if not db["history"]:
        st.caption("ビジョンを変更すると以前の内容がここに残ります。")
    for r in reversed(db["history"]):
        with st.expander(r["updated"]+" ｜ "+r["horizon"]+" ｜ "+r["title"]):
            st.write(r["detail"])

elif page=="進捗レポート":
    st.title("📊 進捗レポート")
    if not goals:
        st.info("目標を登録すると分析が表示されます。")
    else:
        frame=pd.DataFrame(list(goals.values()))
        by_status=frame["status"].value_counts().rename_axis("状態").reset_index(name="件数")
        by_cat=frame.groupby(["category","status"]).size().reset_index(name="件数")
        c1,c2=st.columns(2)
        c1.plotly_chart(px.pie(by_status,names="状態",values="件数",hole=.55,title="登録目標の状態"),use_container_width=True)
        c2.plotly_chart(px.bar(by_cat,x="category",y="件数",color="status",title="分野別の目標",labels={"category":"分野","status":"状態"}),use_container_width=True)
        st.dataframe(goal_table(list(goals.values())),hide_index=True,use_container_width=True)
        for r in goals.values():
            m,n=progress(db,r["id"],"milestones")
            a,b=progress(db,r["id"],"actions")
            with st.container(border=True):
                st.markdown("**"+r["title"]+"**")
                st.caption(r["status"])
                if n:
                    st.progress(m/n,text=f"中間目標 {m}/{n}")
                if b:
                    st.progress(a/b,text=f"行動 {a}/{b}")
                if not (n or b):
                    st.caption("中間目標・行動は未登録です。")
        st.caption("進捗は登録済み項目の完了件数を集計した参考値です。人生の価値を評価するものではありません。")

else:
    st.title("⚙️ データ管理")
    st.caption("データは端末内に保存され、暗号化・クラウド同期はされません。")
    st.download_button("JSONバックアップ",dumps(db),"life_blueprint_backup.json","application/json")
    buf=BytesIO()
    def safe(v):
        if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")):
            return "'"+v
        return v
    with ZipFile(buf,"w",ZIP_DEFLATED) as z:
        for key,schema in SCHEMAS.items():
            frame=pd.DataFrame(db[key],columns=["id",*schema])
            for col in frame:
                frame[col]=frame[col].map(safe)
            z.writestr(key+".csv",frame.to_csv(index=False).encode("utf-8-sig"))
    st.download_button("CSV一括出力",buf.getvalue(),"life_blueprint_csv.zip","application/zip")
    st.subheader("バックアップの復元")
    upload=st.file_uploader("JSONファイル",type=["json"])
    if upload:
        try:
            candidate=loads(upload.getvalue())
            st.write(f'復元対象：ビジョン {len(candidate["visions"])} 件、目標 {len(candidate["goals"])} 件')
            confirmed=st.checkbox("現在の全データを置き換えることを確認しました")
            if st.button("復元",disabled=not confirmed):
                db.clear()
                db.update(candidate)
                commit()
        except (ValueError,TypeError) as e:
            st.error(f"復元できません：{e}")
