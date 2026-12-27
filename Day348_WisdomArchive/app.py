from datetime import date
from pathlib import Path
import random
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
import pandas as pd
import plotly.express as px
import streamlit as st
from storage import (PATH, KINDS, CATEGORIES, STATES, uid, note, load, save, dumps, loads, remove_note, search)

st.set_page_config(page_title="Wisdom Archive",page_icon="📚",layout="wide")
st.markdown("""
<style>
[data-testid="stAppViewContainer"] {background: #f7f5ef;color:#253d36}
[data-testid="stHeader"] {background:transparent}
[data-testid="stSidebar"] {background:#e4ece4}
[data-testid="stSidebar"] p,[data-testid="stSidebar"] label {color:#253d36}
[data-testid="stMetric"] {background:#ffffff;border:1px solid #d8e1d6;border-radius:14px;padding:16px}
[data-testid="stMetric"] * {color:#253d36!important}
h1,h2,h3 {color:#254e41}
</style>
""",unsafe_allow_html=True)

try:
    db=load()
except (OSError,ValueError,TypeError) as exc:
    st.error(f"保存データを読み込めません。上書きせず停止しました: {exc}")
    st.caption(str(PATH))
    st.stop()
notes=db["notes"]
names={n["id"]:f'{n["title"]} ｜ {n["id"][:6]}' for n in notes}
by_id={n["id"]:n for n in notes}

def commit():
    try:
        save(db)
    except (OSError,ValueError,TypeError) as exc:
        st.error(f"保存できませんでした: {exc}")
        st.stop()
    st.session_state["notice"]="保存しました。"
    st.rerun()

def choose(key, excludes=()):
    ids=[n["id"] for n in notes if n["id"] not in excludes]
    if not ids:
        st.info("選択できる知恵がありません。")
        return None
    return st.selectbox("知恵を選択",ids,format_func=names.get,key=key)

def show(n):
    st.caption(f'{n["kind"]} ｜ {n["category"]} ｜ {n["created"]}')
    if n["source"]:
        st.write("出典・きっかけ："+n["source"])
    st.write(n["content"])
    if n["insight"]:
        st.markdown("**自分なりの解釈・教訓**")
        st.write(n["insight"])
    if n["tags"]:
        st.caption(" ".join("#"+t for t in n["tags"]))

def note_form(kind, old=None):
    with st.form("note-"+(old["id"] if old else kind),clear_on_submit=old is None):
        n=old or {}
        title=st.text_input("タイトル",n.get("title",""))
        category=st.selectbox("カテゴリ",CATEGORIES,index=CATEGORIES.index(n.get("category","その他")))
        source=st.text_input("出典・書籍名・著者・経験",n.get("source",""))
        content=st.text_area("学んだ内容・言葉",n.get("content",""),height=140)
        insight=st.text_area("自分なりの解釈・どう活かすか",n.get("insight",""))
        tags=st.text_input("タグ（カンマ区切り）",", ".join(n.get("tags",[])))
        favorite=st.checkbox("お気に入り",n.get("favorite",False))
        if st.form_submit_button("更新" if old else "知恵を登録",type="primary"):
            if not title.strip() or not content.strip():
                st.warning("タイトルと内容を入力してください。")
            else:
                item=note(kind,title,category,source,content,insight,tags.replace("、",",").split(","))
                item["favorite"]=favorite
                if old:
                    item.update(id=old["id"],created=old["created"])
                    old.update(item)
                else:
                    notes.append(item)
                commit()

def browse(items,key):
    if not items:
        st.info("該当する知恵はありません。")
    for n in reversed(items):
        with st.expander(("⭐ " if n["favorite"] else "")+n["title"]):
            show(n)
            related=[l for l in db["links"] if n["id"] in (l["a"],l["b"])]
            if related:
                st.markdown("**関連する知恵**")
                for l in related:
                    other=l["b"] if l["a"]==n["id"] else l["a"]
                    st.write(f'{by_id[other]["title"]} — {l["reason"]}')
            if st.button("編集",key=key+"edit"+n["id"]):
                st.session_state["editing"]=n["id"]
            if st.session_state.get("editing")==n["id"]:
                note_form(n["kind"],n)
                if st.button("編集を閉じる",key=key+"close"+n["id"]):
                    st.session_state.pop("editing",None)
                    st.rerun()
            confirm=st.checkbox("関連付け・実践記録も削除する",key=key+"confirm"+n["id"])
            if st.button("削除",key=key+"delete"+n["id"],disabled=not confirm):
                remove_note(db,n["id"])
                st.session_state.pop("editing",None)
                commit()

if "notice" in st.session_state:
    st.toast(st.session_state.pop("notice"),icon="✅")
with st.sidebar:
    st.title("📚 Wisdom Archive")
    st.caption("Day 348 / 365")
    page=st.radio("メニュー",["ダッシュボード","知恵の登録","読書ノート","哲学・名言集","知識の関連付け","実践ノート","今日の知恵","知識検索","分析レポート","データ管理"])
    st.divider()
    st.caption("学びを記録し、日々の選択に活かす。")

if page=="ダッシュボード":
    st.title("人生の知恵の書庫")
    st.write("読書や経験から得た学びを、未来の自分に残そう。")
    c=st.columns(4)
    c[0].metric("蓄積した知恵",len(notes))
    c[1].metric("読書ノート",sum(n["kind"]=="読書ノート" for n in notes))
    c[2].metric("知識のつながり",len(db["links"]))
    c[3].metric("振り返り済み",sum(p["status"]=="振り返り済み" for p in db["practices"]))
    st.subheader("最近の学び")
    browse(notes[-5:],"home")
elif page in ("知恵の登録","読書ノート","哲学・名言集"):
    kind={"知恵の登録":"知恵・教訓","読書ノート":"読書ノート","哲学・名言集":"哲学・名言"}[page]
    st.title({"知恵の登録":"💡 知恵の登録","読書ノート":"📖 読書ノート","哲学・名言集":"🏛️ 哲学・名言集"}[page])
    if kind!="知恵・教訓":
        st.caption("書籍・著者など出典を記録し、自分の言葉で要点や解釈を残しましょう。")
    note_form(kind)
    st.subheader("登録済み")
    browse(search(notes,kind=kind),"kind")
elif page=="知識の関連付け":
    st.title("🔗 知識の関連付け")
    st.caption("共通点や違い、応用できる場面などを自分の言葉でつなげましょう。")
    if len(notes)<2:
        st.info("知恵を2件以上登録してください。")
    else:
        a=choose("link-a")
        b=choose("link-b-"+a,(a,))
        reason=st.text_area("つながり・共通点・対比")
        if st.button("関連付けを保存",type="primary"):
            if any({l["a"],l["b"]}=={a,b} for l in db["links"]):
                st.warning("すでに関連付けされています。")
            elif not reason.strip():
                st.warning("つながりの理由を入力してください。")
            else:
                db["links"].append({"id":uid(),"a":a,"b":b,"reason":reason})
                commit()
        st.subheader("つながり一覧")
        for l in db["links"]:
            with st.expander(by_id[l["a"]]["title"]+" ↔ "+by_id[l["b"]]["title"]):
                st.write(l["reason"])
                if st.button("関連付けを解除",key=l["id"]):
                    db["links"].remove(l)
                    commit()
elif page=="実践ノート":
    st.title("🚀 実践ノート")
    nid=choose("practice")
    if nid:
        st.info("活かす知恵："+by_id[nid]["title"])
        with st.form("practice-add-"+nid,clear_on_submit=True):
            d=st.date_input("実践日・予定日")
            action=st.text_area("試してみる行動")
            status=st.selectbox("状態",STATES)
            result=st.text_area("結果・気づき")
            next_step=st.text_area("次に試すこと")
            if st.form_submit_button("記録を追加"):
                if action.strip():
                    db["practices"].append(dict(id=uid(),note_id=nid,date=d.isoformat(),action=action,status=status,result=result,next=next_step))
                    commit()
                else:
                    st.warning("行動を入力してください。")
        for p in reversed([p for p in db["practices"] if p["note_id"]==nid]):
            with st.expander(p["date"]+" ｜ "+p["status"]+" ｜ "+p["action"][:40]):
                with st.form("practice-edit-"+p["id"]):
                    d=st.date_input("日付",date.fromisoformat(p["date"]))
                    action=st.text_area("行動",p["action"])
                    status=st.selectbox("状態",STATES,index=STATES.index(p["status"]))
                    result=st.text_area("結果・気づき",p["result"])
                    next_step=st.text_area("次に試すこと",p["next"])
                    if st.form_submit_button("更新"):
                        if action.strip():
                            p.update(date=d.isoformat(),action=action,status=status,result=result,next=next_step)
                            commit()
                        else:
                            st.warning("行動を入力してください。")
                if st.button("実践記録を削除",key=p["id"]):
                    db["practices"].remove(p)
                    commit()
elif page=="今日の知恵":
    st.title("🎲 今日の知恵")
    if notes:
        favorite=st.checkbox("お気に入りから選ぶ")
        pool=[n for n in notes if not favorite or n["favorite"]]
        if not pool:
            st.info("お気に入りはまだありません。")
        else:
            ids=[n["id"] for n in pool]
            previous=st.session_state.get("daily")
            if st.button("別の知恵を読む") or previous not in ids:
                st.session_state["daily"]=random.choice([i for i in ids if i!=previous] or ids)
            n=by_id[st.session_state["daily"]]
            st.subheader(n["title"])
            show(n)
            st.caption("今日の生活のどんな場面で活かせそうですか？")
            if st.button("お気に入り解除" if n["favorite"] else "⭐ お気に入りに追加"):
                n["favorite"]=not n["favorite"]
                commit()
    else:
        st.info("知恵を登録すると、ここから振り返れます。")
elif page=="知識検索":
    st.title("🔍 知識検索")
    keyword=st.text_input("キーワード（空白区切りでAND検索）")
    c1,c2=st.columns(2)
    kind=c1.selectbox("種類",["すべて",*KINDS])
    category=c2.selectbox("カテゴリ",["すべて",*CATEGORIES])
    tags=st.multiselect("タグ（すべて一致）",sorted({t for n in notes for t in n["tags"]}))
    favorite=st.checkbox("お気に入りのみ")
    matches=search(notes,keyword,None if kind=="すべて" else kind,None if category=="すべて" else category,tags,favorite)
    st.caption(f"{len(matches)} 件")
    browse(matches,"search")
elif page=="分析レポート":
    st.title("📊 分析レポート")
    if not notes:
        st.info("知恵を登録すると分析が表示されます。")
    else:
        frame=pd.DataFrame(notes)
        cat=frame["category"].value_counts().rename_axis("カテゴリ").reset_index(name="件数")
        kind=frame["kind"].value_counts().rename_axis("種類").reset_index(name="件数")
        c1,c2=st.columns(2)
        c1.plotly_chart(px.bar(cat,x="カテゴリ",y="件数",title="分野別の蓄積",color_discrete_sequence=["#548269"]),use_container_width=True)
        c2.plotly_chart(px.pie(kind,names="種類",values="件数",title="知識の種類",hole=.5),use_container_width=True)
        trend=frame.groupby("created").size().sort_index().cumsum().rename("累計").reset_index()
        st.plotly_chart(px.line(trend,x="created",y="累計",title="知恵の蓄積推移",markers=True,labels={"created":"登録日"},color_discrete_sequence=["#548269"]),use_container_width=True)
        if db["practices"]:
            pr=pd.DataFrame(db["practices"])["status"].value_counts().rename_axis("状態").reset_index(name="件数")
            st.plotly_chart(px.bar(pr,x="状態",y="件数",title="実践記録の状態",color_discrete_sequence=["#548269"]),use_container_width=True)
        st.caption("記録の件数は参考値です。知恵の価値を測るものではありません。")
else:
    st.title("⚙️ データ管理")
    st.caption("保存先は端末内のJSONです。暗号化されません。バックアップの共有にはご注意ください。")
    st.download_button("JSONバックアップ",dumps(db),"wisdom_backup.json","application/json")
    buf=BytesIO()
    def excel_safe(v):
        if isinstance(v,list):
            v=", ".join(v)
        if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")):
            return "'"+v
        return v
    with ZipFile(buf,"w",ZIP_DEFLATED) as z:
        schema={"notes":["id","kind","title","category","source","content","insight","tags","created","favorite"],
                "links":["id","a","b","reason"],"practices":["id","note_id","date","action","result","next","status"]}
        for group,cols in schema.items():
            frame=pd.DataFrame(db[group],columns=cols)
            for col in frame.columns:
                frame[col]=frame[col].map(excel_safe)
            z.writestr(group+".csv",frame.to_csv(index=False).encode("utf-8-sig"))
    st.download_button("CSV一括出力",buf.getvalue(),"wisdom_csv.zip","application/zip")
    st.subheader("バックアップ復元")
    upload=st.file_uploader("JSONを選択",type=["json"])
    if upload:
        try:
            candidate=loads(upload.getvalue())
            st.write(f'復元対象：知恵 {len(candidate["notes"])} 件')
            confirm=st.checkbox("現在の全データを置き換えることを確認しました")
            if st.button("復元",disabled=not confirm):
                db.clear()
                db.update(candidate)
                st.session_state.pop("daily",None)
                st.session_state.pop("editing",None)
                commit()
        except (ValueError,TypeError) as exc:
            st.error(f"復元できません: {exc}")
