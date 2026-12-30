from datetime import date
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
import random
import pandas as pd
import plotly.express as px
import streamlit as st
from storage import (PATH,CATEGORIES,STATES,VERDICTS,SCHEMAS,uid,load,save,dumps,loads,delete_topic,search_topics)

st.set_page_config(page_title="Curiosity Lab",page_icon="🔬",layout="wide")
st.markdown("""
<style>
[data-testid="stAppViewContainer"] {background:linear-gradient(135deg,#f8fafc,#eef0fb);color:#24364e}
[data-testid="stHeader"] {background:transparent}
[data-testid="stSidebar"] {background:#e6e8f5}
[data-testid="stSidebar"] label,[data-testid="stSidebar"] p {color:#24364e}
[data-testid="stMetric"] {background:white;border:1px solid #dce1f0;border-radius:16px;padding:16px}
[data-testid="stMetric"] * {color:#24364e!important}
h1,h2,h3 {color:#3b477a}
</style>
""",unsafe_allow_html=True)
try:
    db=load()
except (OSError,ValueError,TypeError) as e:
    st.error(f"保存データを読み込めません。上書きせず停止しました：{e}")
    st.caption(str(PATH))
    st.stop()

today=date.today().isoformat()
topics={t["id"]:t for t in db["topics"]}

def commit():
    try:
        save(db)
    except (OSError,ValueError,TypeError) as e:
        st.error(f"保存できませんでした：{e}")
        st.stop()
    st.session_state["notice"]="保存しました。"
    st.rerun()

def topic_label(tid):
    t=topics[tid]
    return f'{t["title"]} ｜ {t["category"]} ｜ {tid[:6]}'

def choose_topic(key,exclude=()):
    options=[tid for tid in topics if tid not in exclude]
    if not options:
        st.info("好奇心リストでテーマを登録してください。")
        return None
    return st.selectbox("対象テーマ",options,format_func=topic_label,key=key)

def save_row(group,row,fields):
    if not fields["title"].strip():
        st.warning("タイトルを入力してください。")
        return
    fields["title"]=fields["title"].strip()
    if row is None:
        db[group].append(dict(id=uid(),**fields))
    else:
        row.update(fields)
    commit()

def delete_row(group,row):
    confirm=st.checkbox("削除を確認しました",key="confirm-"+row["id"])
    if st.button("削除",key="delete-"+row["id"],disabled=not confirm):
        if group=="topics":
            delete_topic(db,row["id"])
        else:
            db[group].remove(row)
        commit()

def topic_form(row=None,prefix="topic",default_status="気になる"):
    r=row or {}
    with st.form(prefix+"-"+r.get("id","new"),clear_on_submit=row is None):
        title=st.text_input("テーマ名",r.get("title",""))
        category=st.selectbox("分野",CATEGORIES,index=CATEGORIES.index(r.get("category","その他")))
        question=st.text_area("知りたいこと・疑問",r.get("question",""))
        reason=st.text_area("興味を持った理由",r.get("reason",""))
        status=st.selectbox("状態",STATES,index=STATES.index(r.get("status",default_status)))
        favorite=st.checkbox("お気に入り",r.get("favorite",False))
        if st.form_submit_button("更新" if row else "登録",type="primary"):
            save_row("topics",row,dict(title=title,category=category,question=question,reason=reason,
                                        status=status,created=r.get("created",today),favorite=favorite))

def show_topic(t):
    st.caption(f'{t["category"]} ｜ {t["status"]} ｜ {t["created"]}')
    if t["question"]:
        st.write("疑問："+t["question"])
    if t["reason"]:
        st.write("きっかけ："+t["reason"])
    for group,name in [("hypotheses","仮説"),("research","調査"),("discoveries","発見")]:
        st.caption(f'{name} {sum(r["topic_id"]==t["id"] for r in db[group])}件')

def browse_topics(rows,prefix):
    if not rows:
        st.info("該当するテーマはありません。")
    for t in rows:
        with st.expander(("⭐ " if t["favorite"] else "")+t["title"]+" ｜ "+t["status"]):
            show_topic(t)
            topic_form(t,prefix)
            st.caption("テーマ削除時には関連する仮説・調査・発見・つながりも削除されます。")
            delete_row("topics",t)

def notebook_form(group,tid,row=None):
    r=row or {}
    with st.form(group+"-"+r.get("id","new-"+tid),clear_on_submit=row is None):
        title=st.text_input("タイトル",r.get("title",""))
        d=st.date_input("記録日",date.fromisoformat(r.get("date",today)),min_value=date(1900,1,1),max_value=date(2200,12,31))
        fields=dict(topic_id=tid,title=title,date=d.isoformat())
        if group=="hypotheses":
            fields["detail"]=st.text_area("仮説",r.get("detail",""))
            fields["method"]=st.text_area("確認したいこと・検証方法",r.get("method",""))
            fields["evidence"]=st.text_area("根拠・反証・結果",r.get("evidence",""))
            fields["verdict"]=st.selectbox("検証状況",VERDICTS,index=VERDICTS.index(r.get("verdict",VERDICTS[0])))
        elif group=="research":
            fields["detail"]=st.text_area("調べた内容・要点",r.get("detail",""))
            fields["source"]=st.text_input("出典・著者・URL等",r.get("source",""))
            fields["caution"]=st.text_area("不明点・信頼性の確認メモ",r.get("caution",""))
        else:
            fields["detail"]=st.text_area("発見・気づき",r.get("detail",""))
            fields["source"]=st.text_input("根拠・出典（あれば）",r.get("source",""))
            fields["next_question"]=st.text_area("次に気になること",r.get("next_question",""))
        if st.form_submit_button("更新" if row else "記録を追加",type="primary"):
            save_row(group,row,fields)

if "notice" in st.session_state:
    st.toast(st.session_state.pop("notice"),icon="✅")
with st.sidebar:
    st.title("🔬 Curiosity Lab")
    st.caption("Day 351 / 365")
    page=st.radio("メニュー",["ダッシュボード","好奇心リスト","探究テーマ","仮説ノート","調査ノート","発見コレクション","知識の関連付け","好奇心ガチャ","探究レポート","データ管理"])
    st.divider()
    st.caption("答えを急がず、知ることを楽しむ。")

if page=="ダッシュボード":
    st.title("人生の好奇心研究所")
    st.write("気になることを集め、自分だけの探究ノートを作ろう。")
    cols=st.columns(4)
    cols[0].metric("好奇心・テーマ",len(topics))
    cols[1].metric("探究中",sum(t["status"]=="探究中" for t in topics.values()))
    cols[2].metric("調査ノート",len(db["research"]))
    cols[3].metric("発見",len(db["discoveries"]))
    st.subheader("最近のテーマ")
    for t in list(topics.values())[-5:][::-1]:
        with st.expander(t["title"]):
            show_topic(t)
    if not topics:
        st.info("「好奇心リスト」で最初の疑問を登録できます。")
    st.subheader("最近の発見")
    for r in db["discoveries"][-5:][::-1]:
        with st.expander(r["title"]+" ｜ "+r["date"]):
            st.caption(topics[r["topic_id"]]["title"])
            st.write(r["detail"])
elif page=="好奇心リスト":
    st.title("💡 好奇心リスト")
    topic_form()
    st.subheader("テーマ一覧")
    keyword=st.text_input("キーワード（空白区切り）")
    cat=st.selectbox("分野",["すべて",*CATEGORIES])
    states=st.multiselect("状態",STATES,default=STATES)
    favorite=st.checkbox("お気に入りのみ")
    browse_topics(search_topics(db,keyword,None if cat=="すべて" else cat,states,favorite),"list")
elif page=="探究テーマ":
    st.title("🔬 探究テーマ")
    st.caption("好奇心リストのテーマを深掘りしたいときは「探究中」に変更できます。")
    topic_form(prefix="research-top",default_status="探究中")
    states=st.multiselect("状態を絞り込む",STATES,default=STATES[1:])
    browse_topics(search_topics(db,states=states),"explore")
elif page in ("仮説ノート","調査ノート","発見コレクション"):
    group={"仮説ノート":"hypotheses","調査ノート":"research","発見コレクション":"discoveries"}[page]
    st.title({"hypotheses":"🧪 ","research":"📚 ","discoveries":"💎 "}[group]+page)
    st.caption({"hypotheses":"仮説と確認できた事実を分けて記録しましょう。",
                "research":"情報の出典と不確かな点も残しましょう。自動検索・事実確認は行いません。",
                "discoveries":"新しい気づきや、さらに調べたいことを記録しましょう。"}[group])
    tid=choose_topic("select-"+group)
    if tid:
        notebook_form(group,tid)
        rows=[r for r in db[group] if r["topic_id"]==tid]
        st.subheader("記録一覧")
        keyword=st.text_input("記録内検索")
        for r in sorted(rows,key=lambda r:r["date"],reverse=True):
            if keyword.casefold() not in " ".join(str(v) for v in r.values()).casefold():
                continue
            with st.expander(r["date"]+" ｜ "+r["title"]):
                notebook_form(group,tid,r)
                delete_row(group,r)
elif page=="知識の関連付け":
    st.title("🔗 知識の関連付け")
    if len(topics)<2:
        st.info("テーマを2件以上登録してください。")
    else:
        a=choose_topic("link-a")
        b=choose_topic("link-b-"+a,(a,))
        reason=st.text_area("共通点・違い・つながり")
        if st.button("関連付けを保存",type="primary"):
            if not reason.strip():
                st.warning("つながりの理由を入力してください。")
            elif any({l["a"],l["b"]}=={a,b} for l in db["links"]):
                st.warning("すでに関連付けされています。")
            else:
                db["links"].append(dict(id=uid(),a=a,b=b,reason=reason))
                commit()
        st.subheader("つながり一覧")
        for l in db["links"]:
            with st.expander(topics[l["a"]]["title"]+" ↔ "+topics[l["b"]]["title"]):
                st.write(l["reason"])
                delete_row("links",l)
elif page=="好奇心ガチャ":
    st.title("🎲 好奇心ガチャ")
    cat=st.selectbox("分野",["すべて",*CATEGORIES])
    favorites=st.checkbox("お気に入りのみ")
    pool=search_topics(db,category=None if cat=="すべて" else cat,states=["気になる","探究中"],favorite=favorites)
    if not pool:
        st.info("条件に合うテーマがありません。好奇心リストで登録できます。")
    else:
        ids=[r["id"] for r in pool]
        old=st.session_state.get("draw")
        if st.button("テーマを抽選",type="primary") or old not in ids:
            st.session_state["draw"]=random.choice([x for x in ids if x!=old] or ids)
        t=topics[st.session_state["draw"]]
        st.subheader(t["title"])
        show_topic(t)
        if t["status"]!="探究中" and st.button("探究中にする"):
            t["status"]="探究中"
            commit()
        st.caption("抽選結果に取り組む必要はありません。気が向いたときに楽しみましょう。")
elif page=="探究レポート":
    st.title("📊 探究レポート")
    if not topics:
        st.info("テーマ登録後に分析が表示されます。")
    else:
        df=pd.DataFrame(list(topics.values()))
        cats=df["category"].value_counts().rename_axis("分野").reset_index(name="件数")
        states=df["status"].value_counts().rename_axis("状態").reset_index(name="件数")
        c1,c2=st.columns(2)
        c1.plotly_chart(px.bar(cats,x="分野",y="件数",title="関心のある分野",color_discrete_sequence=["#6374b2"]),use_container_width=True)
        c2.plotly_chart(px.pie(states,names="状態",values="件数",hole=.5,title="テーマの状態"),use_container_width=True)
        rows=[{"テーマ":t["title"],"分野":t["category"],"仮説":sum(r["topic_id"]==tid for r in db["hypotheses"]),
               "調査":sum(r["topic_id"]==tid for r in db["research"]),"発見":sum(r["topic_id"]==tid for r in db["discoveries"])}
              for tid,t in topics.items()]
        st.dataframe(pd.DataFrame(rows),hide_index=True,use_container_width=True)
        st.caption("入力した記録数の集計です。知識の深さや価値を評価するものではありません。")
else:
    st.title("⚙️ データ管理")
    st.caption("端末内にJSONで保存します。暗号化・同期はありません。")
    st.download_button("JSONバックアップ",dumps(db),"curiosity_backup.json","application/json")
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
    st.download_button("CSV一括出力",buf.getvalue(),"curiosity_csv.zip","application/zip")
    st.subheader("バックアップの復元")
    upload=st.file_uploader("JSONファイル",type=["json"])
    if upload:
        try:
            candidate=loads(upload.getvalue())
            st.write(f'復元対象：テーマ {len(candidate["topics"])}件')
            confirmed=st.checkbox("現在の全データを置き換えることを確認しました")
            if st.button("復元する",disabled=not confirmed):
                db.clear()
                db.update(candidate)
                st.session_state.pop("draw",None)
                commit()
        except (ValueError,TypeError) as e:
            st.error(f"復元できません：{e}")
