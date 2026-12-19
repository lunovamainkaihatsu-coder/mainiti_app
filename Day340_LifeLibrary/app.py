"""Day340 — 人生の知識図書館"""
import os
from datetime import date
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
from storage import (CATEGORIES,READING,ACTION,SCHEMA,Store,record,encode,due_cards,
                     review_card,counts,markdown_outline,csv_zip)

st.set_page_config(page_title="人生の知識図書館",page_icon="📚",layout="wide")
st.markdown("""<style>
.block-container{max-width:1160px;padding-top:2rem}
[data-testid="stMetric"]{background:rgba(138,104,67,.10);padding:16px;border-radius:14px}
</style>""",unsafe_allow_html=True)
db=Store(os.environ.get("LIFE_LIBRARY_DATA",str(Path(__file__).parent/"data"/"library.json")))
try: data=db.load()
except Exception as exc:
    st.error(f"データを読み込めません。元ファイルを保全してください: {exc}")
    st.stop()

today=date.today()
titles={"books":"📖 読書記録","knowledge":"🧠 知識データベース","quotes":"💎 言葉のコレクション","actions":"⚡ 知識の実践","cards":"🔄 復習ルーム","outlines":"✍️ 執筆支援"}
labels={"author":"著者","source":"出典・書籍名・URL","summary":"自分の言葉で要約","impression":"感想・気づき","content":"知識・説明","example":"用途・具体例","tags":"タグ（カンマ区切り）","quote":"短い引用・言葉","reflection":"自分の解釈","action":"具体的な行動","result":"実践して分かったこと","answer":"答え・解説","audience":"想定読者","purpose":"目的・伝えたいこと","outline":"章立て・構成案","references":"参考メモ・出典"}
st.title("📚 人生の知識図書館")
st.caption("LIFE LIBRARY  /  DAY 340")
st.write("学んだことを、自分のための知識資産に。")
if st.session_state.get("flash"): st.success(st.session_state.pop("flash"))

def save(message="保存しました"):
    try: db.save(data)
    except Exception as exc:
        st.error(f"保存できませんでした: {exc}")
        st.stop()
    st.session_state["flash"]=message
    st.rerun()

def add(table,**fields):
    data[table].append(record(**fields))

def editor(table,row=None):
    current=row or {}
    key=table+"_"+(row["id"] if row else "new")
    with st.form(key,clear_on_submit=False):
        title=st.text_input("質問（必須）" if table=="cards" else "タイトル（必須）",current.get("title",""),max_chars=500)
        c1,c2=st.columns(2)
        category=c1.selectbox("分野",CATEGORIES,index=CATEGORIES.index(current.get("category",CATEGORIES[0])))
        day=c2.date_input("記録日",date.fromisoformat(current.get("date",today.isoformat())),min_value=date(1900,1,1),max_value=date(2200,12,31))
        values=dict(title=title.strip(),category=category,date=day.isoformat())
        for field in SCHEMA[table]:
            if field in values: continue
            if field in ("due","interval","reviews"):
                values[field]=current.get(field,today.isoformat() if field=="due" else 0)
            elif field=="status":
                opts=READING if table=="books" else ACTION
                values[field]=st.selectbox("状態",opts,index=opts.index(current.get(field,opts[0])))
            elif field in ("author","source","tags","audience"):
                values[field]=st.text_input(labels[field],current.get(field,""),max_chars=1000,key=key+field)
            else:
                values[field]=st.text_area(labels[field],current.get(field,""),max_chars=15000,key=key+field)
        submit=st.form_submit_button("保存",type="primary")
    if submit:
        if not values["title"] or (table=="cards" and not values["answer"].strip()):
            st.warning("必須項目を入力してください。");return
        if row: row.update(values)
        else: add(table,**values)
        save()

def show_record(table,r,actions=True):
    with st.container(border=True):
        st.subheader(r["title"])
        st.caption(" ・ ".join([r["category"],r["date"],r.get("status","")]).rstrip(" ・"))
        for field,label in labels.items():
            if r.get(field):
                st.markdown("**"+label+"**")
                st.text(r[field])
        if table=="cards":
            st.caption(f'次回復習：{r["due"]} ・ 復習回数：{r["reviews"]}')
        if actions and table=="knowledge":
            c1,c2=st.columns(2)
            if c1.button("復習カードに追加",key="card_"+r["id"]):
                answer="\n".join(x for x in [r["content"],r["example"]] if x.strip())
                if not answer:
                    st.warning("知識の説明または用途を登録してください。")
                elif len(answer)>20000:
                    st.warning("説明が長すぎます。短くまとめてから登録してください。")
                else:
                    add("cards",title=r["title"]+"とは？",category=r["category"],date=today.isoformat(),source=r["source"],answer=answer,due=today.isoformat(),interval=0,reviews=0)
                    save("復習カードを追加しました")
            if c2.button("実践リストに追加",key="action_"+r["id"]):
                add("actions",title=r["title"],category=r["category"],date=today.isoformat(),source=r["source"] or r["title"],status="いつか",action="",result="")
                save("実践リストに追加しました")
        if actions and table=="outlines":
            st.download_button("構成案をMarkdownで保存",markdown_outline(r),"outline_"+r["id"][:8]+".md","text/markdown",key="export_"+r["id"])

def list_records(table):
    c1,c2=st.columns(2)
    category=c1.selectbox("分野",["すべて",*CATEGORIES],key=table+"_category")
    q=c2.text_input("キーワード・タグ検索",key=table+"_q").strip().casefold()
    rows=[r for r in data[table] if (category=="すべて" or r["category"]==category) and (not q or q in " ".join(str(v) for k,v in r.items() if k!="id").casefold())]
    if not rows: st.info("条件に合う記録はありません。")
    for r in sorted(rows,key=lambda x:x["date"],reverse=True): show_record(table,r)

def section(table,include_review=False,show_header=True):
    if show_header: st.header(titles[table])
    modes=["一覧","新規登録","編集・削除"]
    if include_review: modes.insert(0,"今日の復習")
    mode=st.radio("操作",modes,horizontal=True,key=table+"_mode")
    if mode=="新規登録": editor(table)
    elif mode=="編集・削除":
        rows={r["id"]:r for r in data[table]}
        if not rows: st.info("まだ記録がありません。");return
        rid=st.selectbox("記録選択",list(rows),format_func=lambda i:rows[i]["title"]+" ("+i[:6]+")",key=table+"_edit")
        editor(table,rows[rid])
        if st.checkbox("削除を確認",key="confirm_"+rid) and st.button("削除する",key="delete_"+rid):
            data[table]=[r for r in data[table] if r["id"]!=rid]
            save("削除しました")
    elif mode=="今日の復習":
        cards=due_cards(data,today)
        st.metric("今日までに復習予定のカード",len(cards))
        if not cards: st.info("復習予定のカードはありません。新規登録や知識データベースから追加できます。");return
        r=cards[0]
        st.subheader(r["title"])
        st.caption(r["category"])
        if st.checkbox("答えを見る",key="reveal_"+r["id"]):
            st.text(r["answer"])
            c=st.columns(3)
            for col,grade,label in zip(c,["again","hard","good"],["もう一度","少し難しい","覚えていた"]):
                if col.button(label,key=grade+r["id"]):
                    review_card(r,grade,today)
                    save("次の復習日を設定しました")
    else: list_records(table)

pages=["🏠 図書館ホーム",titles["books"],titles["knowledge"],titles["quotes"],titles["actions"],titles["cards"],"📊 知識マップ",titles["outlines"],"⚙️ データ管理"]
page=st.sidebar.radio("メニュー",pages)
st.sidebar.caption("必要な知識を、必要なときに。")
if page==pages[0]:
    c=st.columns(4)
    c[0].metric("書籍",len(data["books"]))
    c[1].metric("知識",len(data["knowledge"]))
    c[2].metric("言葉",len(data["quotes"]))
    c[3].metric("復習予定",len(due_cards(data,today)))
    st.subheader("最近の記録")
    recent=sorted([(r,t) for t in ("books","knowledge","quotes") for r in data[t]],key=lambda v:v[0]["date"],reverse=True)[:5]
    if not recent: st.info("読書記録や知識データベースから、最初の知識を登録できます。")
    for r,t in recent: show_record(t,r,actions=False)
elif page=="📊 知識マップ":
    st.header(page)
    st.caption("件数は学習の記録であり、理解度を判定するものではありません。")
    df=pd.DataFrame(counts(data))
    if df[["書籍","知識","言葉","カード"]].sum().sum():
        st.plotly_chart(px.bar(df.melt(id_vars="分野",var_name="種類",value_name="件数"),x="分野",y="件数",color="種類",barmode="group"),use_container_width=True)
        st.dataframe(df,hide_index=True,use_container_width=True)
    else: st.info("記録が増えると、分野ごとの件数が表示されます。")
elif page==titles["outlines"]:
    st.header("✍️ 執筆支援")
    st.caption("登録済みの知識から、記事や本の構成を自分で整理できます。")
    mode=st.radio("操作",["一覧・編集","知識から構成案を作る"],horizontal=True,key="writing_mode")
    if mode=="一覧・編集":
        section("outlines",show_header=False)
    else:
        pool={r["id"]:(t,r) for t in ("books","knowledge","quotes") for r in data[t]}
        with st.form("build_outline"):
            name=st.text_input("企画タイトル（必須）",max_chars=500)
            cat=st.selectbox("分野",CATEGORIES)
            audience=st.text_input("読者",max_chars=1000)
            purpose=st.text_area("目的",max_chars=10000)
            selected=st.multiselect("構成に使う知識（選択順に章を生成）",list(pool),format_func=lambda i:pool[i][1]["title"]+" ["+pool[i][0]+"]")
            submit=st.form_submit_button("構成案を保存",type="primary")
        if submit:
            if not name.strip() or not selected: st.warning("タイトルと参考記録を選択してください。")
            else:
                outline=[];refs=[]
                for i,rid in enumerate(selected,1):
                    t,r=pool[rid]
                    outline.append(f'第{i}章：{r["title"]}\n  - 主な論点：\n  - 実践例：')
                    refs.append(r["title"]+" / "+(r.get("source") or r.get("author") or "出典未入力"))
                o="\n\n".join(outline); ref="\n".join(refs)
                if max(len(o),len(ref))>15000: st.warning("選択件数を減らしてください。")
                else:
                    add("outlines",title=name.strip(),category=cat,date=today.isoformat(),audience=audience,purpose=purpose,outline=o,references=ref)
                    save("構成案を保存しました。一覧・編集で確認できます。")
elif page in titles.values():
    table=next(k for k,v in titles.items() if v==page)
    section(table,include_review=table=="cards")
else:
    st.header("⚙️ データ管理")
    st.caption("個人用ローカル保存。外部APIやクラウド同期はありません。")
    st.download_button("JSONバックアップ",encode(data),"LifeLibrary.json","application/json")
    st.download_button("CSV一括ZIP",csv_zip(data),"LifeLibrary_CSV.zip","application/zip")
    st.divider()
    st.warning("復元すると現在の記録が置き換わります。先にバックアップを保存してください。")
    upload=st.file_uploader("復元するJSON（20MB以下）",type=["json"])
    confirm=st.checkbox("現在の記録を置き換えることに同意する")
    if st.button("復元する",disabled=not (upload and confirm),type="primary"):
        try: db.restore(upload.getvalue())
        except Exception as exc: st.error(f"復元できませんでした: {exc}")
        else:
            st.session_state["flash"]="復元しました"
            st.rerun()
