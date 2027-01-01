from datetime import date
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
import pandas as pd
import plotly.express as px
import streamlit as st
from storage import (PATH,CATEGORIES,STATES,DECISIONS,SCHEMAS,uid,related,usage,action_progress,delete_challenge,load,save,dumps,loads)

st.set_page_config(page_title="Challenge Lab",page_icon="🚀",layout="wide")
st.markdown("""
<style>
[data-testid="stAppViewContainer"] {background:linear-gradient(145deg,#f9f7f1,#eef4f8);color:#253c4c}
[data-testid="stHeader"] {background:transparent}
[data-testid="stSidebar"] {background:#e2ebef}
[data-testid="stSidebar"] label,[data-testid="stSidebar"] p {color:#253c4c}
[data-testid="stMetric"] {background:white;border:1px solid #d6e1e6;border-radius:14px;padding:16px}
[data-testid="stMetric"] * {color:#253c4c!important}
h1,h2,h3 {color:#315b70}
</style>
""",unsafe_allow_html=True)
try:
    db=load()
except (OSError,ValueError,TypeError) as e:
    st.error(f"保存データを読み込めません。上書きせず停止しました：{e}")
    st.caption(str(PATH))
    st.stop()

today=date.today().isoformat()
challenges={r["id"]:r for r in db["challenges"]}

def commit():
    try:
        save(db)
    except (OSError,ValueError,TypeError) as e:
        st.error(f"保存できませんでした：{e}")
        st.stop()
    st.session_state["notice"]="保存しました。"
    st.rerun()

def write(group,row,fields):
    if "title" in fields:
        fields["title"]=fields["title"].strip()
        if not fields["title"]:
            st.warning("タイトルを入力してください。")
            return
    if row is None:
        db[group].append(dict(id=uid(),**fields))
    else:
        row.update(fields)
    commit()

def remove(group,row):
    confirm=st.checkbox("削除を確認",key="confirm-"+row["id"])
    if st.button("削除",key="delete-"+row["id"],disabled=not confirm):
        if group=="challenges":
            delete_challenge(db,row["id"])
        else:
            db[group].remove(row)
        commit()

def pick(key):
    if not challenges:
        st.info("先に「挑戦アイデア」で挑戦を登録してください。")
        return None
    return st.selectbox("対象の挑戦",list(challenges),format_func=lambda cid:challenges[cid]["title"]+" ｜ "+cid[:6],key=key)

def dt(label,value):
    return st.date_input(label,date.fromisoformat(value),min_value=date(1900,1,1),max_value=date(2200,12,31)).isoformat()

def idea_form(row=None):
    r=row or {}
    with st.form("idea-"+r.get("id","new"),clear_on_submit=row is None):
        title=st.text_input("挑戦名",r.get("title",""))
        category=st.selectbox("分野",CATEGORIES,index=CATEGORIES.index(r.get("category","その他")))
        reason=st.text_area("試したい理由",r.get("reason",""))
        status=st.selectbox("状態",STATES,index=STATES.index(r.get("status",STATES[0])))
        if st.form_submit_button("更新" if row else "挑戦を登録",type="primary"):
            write("challenges",row,dict(title=title,category=category,reason=reason,status=status,created=r.get("created",today)))

def record_form(group,cid,row=None):
    r=row or {}
    with st.form(group+"-"+r.get("id","new-"+cid),clear_on_submit=row is None):
        fields=dict(challenge_id=cid,title=st.text_input("タイトル",r.get("title","")))
        if group=="actions":
            fields["due"]=dt("目安期限",r.get("due",today))
            fields["note"]=st.text_area("具体的な行動",r.get("note",""))
            fields["done"]=st.checkbox("完了",r.get("done",False))
        else:
            fields["date"]=dt("記録日",r.get("date",today))
            if group=="logs":
                fields["detail"]=st.text_area("実践した内容",r.get("detail",""))
                fields["minutes"]=st.number_input("使った時間（分）",0,1440000,r.get("minutes",0))
                fields["cost"]=st.number_input("使った費用（円）",0,100000000,r.get("cost",0))
            elif group=="discoveries":
                fields["detail"]=st.text_area("発見・学び・気づき",r.get("detail",""))
            else:
                fields["result"]=st.text_area("結果・振り返り",r.get("result",""))
                fields["decision"]=st.selectbox("今後の判断",DECISIONS,index=DECISIONS.index(r.get("decision",DECISIONS[0])))
                fields["next_step"]=st.text_area("次に試したいこと",r.get("next_step",""))
        if st.form_submit_button("更新" if row else "記録を追加"):
            write(group,row,fields)

if "notice" in st.session_state:
    st.toast(st.session_state.pop("notice"),icon="✅")
with st.sidebar:
    st.title("🚀 Challenge Lab")
    st.caption("Day 354 / 365")
    page=st.radio("メニュー",["ダッシュボード","挑戦アイデア","挑戦計画","リソース管理","アクションプラン","実践ログ","発見ノート","改善研究室","挑戦レポート","データ管理"])
    st.divider()
    st.caption("小さく試して、気づきを残す。")

if page=="ダッシュボード":
    st.title("人生の小さな挑戦研究所")
    st.write("興味を持ったことを、無理のない範囲で試してみよう。")
    c=st.columns(4)
    c[0].metric("登録した挑戦",len(challenges))
    c[1].metric("実践中",sum(r["status"]=="実践中" for r in challenges.values()))
    c[2].metric("実践ログ",len(db["logs"]))
    c[3].metric("発見",len(db["discoveries"]))
    st.subheader("最近の挑戦")
    for r in list(challenges.values())[-6:][::-1]:
        with st.expander(r["title"]+" ｜ "+r["status"]):
            st.caption(r["category"])
            st.write(r["reason"])
            done,n=action_progress(db,r["id"])
            if n:
                st.progress(done/n,text=f"行動 {done}/{n}件")
    if not challenges:
        st.info("挑戦アイデアから最初の挑戦を登録できます。")
elif page=="挑戦アイデア":
    st.title("💡 挑戦アイデア")
    idea_form()
    keyword=st.text_input("キーワード検索")
    category=st.selectbox("分野",["すべて",*CATEGORIES])
    statuses=st.multiselect("状態",STATES,default=STATES)
    for r in challenges.values():
        if r["status"] not in statuses or (category!="すべて" and r["category"]!=category) or keyword.casefold() not in (r["title"]+" "+r["reason"]).casefold():
            continue
        with st.expander(r["title"]+" ｜ "+r["status"]):
            idea_form(r)
            st.caption("削除すると、その挑戦に関連する計画・記録も削除されます。")
            remove("challenges",r)
elif page=="挑戦計画":
    st.title("🎯 挑戦計画")
    cid=pick("plan")
    if cid:
        r=next(iter(related(db,"plans",cid)),None)
        old=r or {}
        with st.form("plan-"+cid):
            purpose=st.text_area("目的",old.get("purpose",""))
            start=dt("開始予定日",old.get("start",today))
            end=dt("終了予定日",old.get("end",today))
            criteria=st.text_area("確認したいこと・区切りの目安",old.get("criteria",""))
            if st.form_submit_button("計画を保存"):
                if end<start:
                    st.warning("終了日は開始日以降にしてください。")
                else:
                    write("plans",r,dict(challenge_id=cid,start=start,end=end,purpose=purpose,criteria=criteria))
        if r:
            remove("plans",r)
elif page=="リソース管理":
    st.title("⏳ リソース管理")
    cid=pick("resource")
    if cid:
        r=next(iter(related(db,"resources",cid)),None)
        old=r or {}
        minutes,cost=usage(db,cid)
        a,b=st.columns(2)
        a.metric("記録した時間（分）",f"{minutes:,}")
        b.metric("記録した費用（円）",f"{cost:,}")
        if r:
            a.caption(f'予定時間との差：{r["minutes"]-minutes:,}分（予定−実績）')
            b.caption(f'予算との差：{r["budget"]-cost:,}円（予定−実績）')
        with st.form("resource-"+cid):
            planned=st.number_input("予定時間（分）",0,1440000,old.get("minutes",0))
            budget=st.number_input("予算（円）",0,100000000,old.get("budget",0))
            prep=st.text_area("必要な準備・道具・協力",old.get("preparation",""))
            if st.form_submit_button("リソースを保存"):
                write("resources",r,dict(challenge_id=cid,minutes=planned,budget=budget,preparation=prep))
        if r:
            remove("resources",r)
        st.caption("使用時間・金額は実践ログの入力値から集計します。")
elif page in ("アクションプラン","実践ログ","発見ノート","改善研究室"):
    group={"アクションプラン":"actions","実践ログ":"logs","発見ノート":"discoveries","改善研究室":"reviews"}[page]
    st.title({"actions":"🚀 ","logs":"📝 ","discoveries":"💎 ","reviews":"🔄 "}[group]+page)
    cid=pick(group)
    if cid:
        if group=="actions":
            done,n=action_progress(db,cid)
            if n:
                st.progress(done/n,text=f"完了 {done}/{n}件")
        record_form(group,cid)
        for r in sorted(related(db,group,cid),key=lambda r:r.get("date",r.get("due","")),reverse=group!="actions"):
            label=("✅ " if r.get("done") else "")+r["title"]+" ｜ "+r.get("date",r.get("due",""))
            with st.expander(label):
                record_form(group,cid,r)
                remove(group,r)
        if group=="reviews":
            st.caption("継続・変更・保留・終了はどれも選択肢です。挑戦の状態は以下で別途更新できます。")
            state=st.selectbox("挑戦の状態",STATES,index=STATES.index(challenges[cid]["status"]),key="state-"+cid)
            if st.button("状態を更新"):
                challenges[cid]["status"]=state
                commit()
elif page=="挑戦レポート":
    st.title("📊 挑戦レポート")
    if not challenges:
        st.info("挑戦を登録すると分析が表示されます。")
    else:
        frame=pd.DataFrame(list(challenges.values()))
        cats=frame["category"].value_counts().rename_axis("分野").reset_index(name="件数")
        states=frame["status"].value_counts().rename_axis("状態").reset_index(name="件数")
        a,b=st.columns(2)
        a.plotly_chart(px.bar(cats,x="分野",y="件数",title="分野別の挑戦",color_discrete_sequence=["#52869b"]),use_container_width=True)
        b.plotly_chart(px.pie(states,names="状態",values="件数",hole=.5,title="挑戦の状態"),use_container_width=True)
        rows=[]
        for cid,r in challenges.items():
            mins,cost=usage(db,cid)
            done,n=action_progress(db,cid)
            rows.append({"挑戦":r["title"],"分野":r["category"],"状態":r["status"],"行動":f"{done}/{n}","時間（分）":mins,"費用（円）":cost,"発見":len(related(db,"discoveries",cid))})
        st.dataframe(pd.DataFrame(rows),hide_index=True,use_container_width=True)
        st.caption("入力された記録の集計です。挑戦の価値や本人の能力を採点しません。")
else:
    st.title("⚙️ データ管理")
    st.caption("端末内に保存されます。認証・暗号化・クラウド同期はありません。")
    st.download_button("JSONバックアップ",dumps(db),"challenge_backup.json","application/json")
    buf=BytesIO()
    def safe(v):
        if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")):
            return "'"+v
        return v
    with ZipFile(buf,"w",ZIP_DEFLATED) as z:
        for group,schema in SCHEMAS.items():
            df=pd.DataFrame(db[group],columns=["id",*schema])
            for col in df:
                df[col]=df[col].map(safe)
            z.writestr(group+".csv",df.to_csv(index=False).encode("utf-8-sig"))
    st.download_button("CSV一括出力",buf.getvalue(),"challenge_csv.zip","application/zip")
    st.subheader("バックアップの復元")
    upload=st.file_uploader("JSONファイル",type=["json"])
    if upload:
        try:
            candidate=loads(upload.getvalue())
            st.write(f'復元対象：挑戦 {len(candidate["challenges"])}件')
            confirm=st.checkbox("全データを置き換えることを確認しました")
            if st.button("復元する",disabled=not confirm):
                db.clear()
                db.update(candidate)
                commit()
        except (ValueError,TypeError) as e:
            st.error(f"復元できません：{e}")
