"""Day337 — 人生の宝箱"""
import os
import random
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from storage import CATEGORIES, KINDS, Store, csv_zip, encode, markdown, uid

st.set_page_config(page_title="人生の宝箱", page_icon="💎", layout="wide")
st.markdown("""
<style>
.block-container {max-width: 1180px; padding-top: 2rem;}
[data-testid="stMetric"] {background: rgba(150,120,200,.09); border-radius: 14px; padding: 15px;}
[data-testid="stImage"] img {border-radius: 12px;}
</style>
""", unsafe_allow_html=True)
store = Store(os.environ.get("LIFE_TREASURES_DATA", str(Path(__file__).parent / "data")))
try:
    data = store.load()
except Exception as exc:
    st.error(f"保存データを読み込めません。data フォルダを保全して確認してください。: {exc}")
    st.stop()

ICONS = dict(zip(CATEGORIES, ["💛","💜","❤️","💙","🏆","💚","🎨","🌿"]))
TODAY = date.today()

def commit(message="保存しました"):
    try:
        store.save(data)
    except Exception as exc:
        st.error(f"保存できませんでした: {exc}")
        st.stop()
    st.session_state["flash"] = message
    st.rerun()

def new(table, **values):
    row = {"id": uid(), **values}
    data[table].append(row)
    return row

def remove(table, row):
    data[table] = [r for r in data[table] if r["id"] != row["id"]]
    commit("削除しました（写真ファイルは残ります）" if table=="treasures" else "削除しました")

def label(row):
    return f'{row.get("title", row["date"])} / {row["date"]}'

def select_record(table, key, rows=None):
    rows = data[table] if rows is None else rows
    options = {r["id"]:r for r in rows}
    if not options:
        st.caption("まだ記録がありません。")
        return None
    selected = st.selectbox("記録を選択", list(options), format_func=lambda x: label(options[x]), key=key)
    return options[selected]

def show_treasure(row, photo=True):
    st.markdown(f'**{ICONS[row["category"]]} {row["category"]}の宝石**')
    st.subheader(row["title"])
    st.caption(" ・ ".join(x for x in [row["date"], row["place"], row["companion"], "⭐ お気に入り" if row["favorite"] else "", "🌈 再体験したい" if row["repeat"] else ""] if x))
    if photo and row["photo"] and (store.photos / row["photo"]).is_file():
        st.image(str(store.photos / row["photo"]), width=320)
    if row["rating"]:
        st.caption("心が動いた度：" + "★" * row["rating"])
    if row["detail"]:
        st.text(row["detail"])

def filter_treasures(prefix, photos=False):
    c1,c2,c3 = st.columns(3)
    keyword = c1.text_input("キーワード", key=prefix+"q").strip().casefold()
    cat = c2.selectbox("宝石の種類", ["すべて", *CATEGORIES], key=prefix+"cat")
    months = sorted({r["date"][:7] for r in data["treasures"]}, reverse=True)
    month = c3.selectbox("年月", ["すべて", *months], key=prefix+"month")
    only_fav = st.checkbox("お気に入りのみ", key=prefix+"fav")
    return sorted([r for r in data["treasures"] if (not photos or (r["photo"] and (store.photos/r["photo"]).is_file())) and (cat=="すべて" or cat==r["category"]) and (month=="すべて" or r["date"].startswith(month)) and (not only_fav or r["favorite"]) and (not keyword or keyword in " ".join([r["title"],r["detail"],r["place"],r["companion"]]).casefold())], key=lambda r:r["date"], reverse=True)

def treasure_form(row=None):
    existing = row or {"title":"","date":TODAY.isoformat(),"category":CATEGORIES[0],"detail":"","place":"","companion":"","rating":0,"photo":"","favorite":False,"repeat":False}
    key = "treasure_" + (row["id"] if row else "new")
    with st.form(key, clear_on_submit=False):
        title = st.text_input("宝物の名前 *", existing["title"], max_chars=200)
        c1,c2 = st.columns(2)
        day = c1.date_input("日付", date.fromisoformat(existing["date"]), min_value=date(1900,1,1), max_value=date(2200,12,31))
        cat = c2.selectbox("宝石の種類", CATEGORIES, index=CATEGORIES.index(existing["category"]), format_func=lambda x: ICONS[x]+" "+x+"の宝石")
        detail = st.text_area("どんな出来事だった？", existing["detail"], max_chars=12000)
        c1,c2 = st.columns(2)
        place = c1.text_input("場所（任意）", existing["place"], max_chars=200)
        companion = c2.text_input("一緒にいた人（任意）", existing["companion"], max_chars=200)
        rating = st.select_slider("心が動いた度（任意）", [0,1,2,3,4,5], value=existing["rating"], format_func=lambda n: "未評価" if n==0 else "★"*n)
        image = st.file_uploader("写真（任意・10MBまで）", type=["jpg","jpeg","png","webp"])
        clear = st.checkbox("登録済みの写真を外す") if existing["photo"] else False
        c1,c2 = st.columns(2)
        favorite = c1.checkbox("お気に入り", existing["favorite"])
        repeat = c2.checkbox("もう一度体験したい", existing["repeat"])
        submit = st.form_submit_button("宝箱に保存", type="primary")
    if submit:
        if not title.strip():
            st.warning("名前を入力してね。")
            return
        photo = "" if clear else existing["photo"]
        if image is not None:
            try:
                photo = store.add_photo(image.getvalue())
            except Exception as exc:
                st.error(f"写真を保存できませんでした: {exc}")
                return
        values = dict(title=title.strip(),date=day.isoformat(),category=cat,detail=detail,place=place,companion=companion,rating=rating,photo=photo,favorite=favorite,repeat=repeat)
        if row:
            row.update(values)
        else:
            row = new("treasures", **values)
            # Reset this form's draft by changing mode on next render.
        if repeat and not any(w["source"]==row["id"] for w in data["experience_wishes"]):
            new("experience_wishes",title=row["title"],date=day.isoformat(),detail=row["detail"],status="いつか",source=row["id"])
        commit("宝物を保存しました 💎")

def favorites_form(row=None):
    r = row or dict(title="",kind=KINDS[0],status="今も好き",date=TODAY.isoformat(),detail="")
    states = ["今も好き","以前好きだった","また触れたい"]
    with st.form("likes_"+(row["id"] if row else "new")):
        title=st.text_input("好きなもの *",r["title"],max_chars=200)
        kind=st.selectbox("種類",KINDS,index=KINDS.index(r["kind"]))
        status=st.radio("今の気持ち",states,index=states.index(r["status"]),horizontal=True)
        day=st.date_input("記録日",date.fromisoformat(r["date"]),min_value=date(1900,1,1),max_value=date(2200,12,31))
        detail=st.text_area("思い出・好きだった理由",r["detail"],max_chars=12000)
        submit=st.form_submit_button("保存",type="primary")
    if submit:
        if not title.strip():
            st.warning("名前を入力してね。"); return
        values=dict(title=title.strip(),kind=kind,status=status,date=day.isoformat(),detail=detail)
        if row: row.update(values)
        else: new("favorites",**values)
        commit()

def wish_form(row=None):
    r=row or dict(title="",date=TODAY.isoformat(),detail="",status="いつか",source="")
    with st.form("wish_"+(row["id"] if row else "new")):
        title=st.text_input("体験したいこと *",r["title"],max_chars=200)
        detail=st.text_area("どんな体験？",r["detail"],max_chars=12000)
        submit=st.form_submit_button("保存",type="primary")
    if submit:
        if not title.strip(): st.warning("名前を入力してね。"); return
        if row: row.update(title=title.strip(),detail=detail)
        else: new("experience_wishes",title=title.strip(),date=TODAY.isoformat(),detail=detail,status="いつか",source="")
        commit()

st.title("💎 人生の宝箱")
st.caption("MY LIFE TREASURES  |  Day 337 / 365")
st.write("大切だった瞬間を、ひとつずつ。何も見つからない日も、記録しない日も大丈夫。")
if st.session_state.get("flash"):
    st.success(st.session_state.pop("flash"))

pages=["🏠 宝物庫","🔍 宝物発見","💎 コレクション","📚 好きなもの図鑑","📸 アルバム","🌈 再体験リスト","🍀 幸福図鑑","⚙️ データ管理"]
page=st.sidebar.radio("メニュー",pages)
st.sidebar.caption("あなたのペースで、いつでも。")

if page==pages[0]:
    t=data["treasures"]
    c=st.columns(4)
    c[0].metric("宝物",len(t))
    c[1].metric("お気に入り",sum(r["favorite"] for r in t))
    c[2].metric("今月の記録",sum(r["date"].startswith(TODAY.isoformat()[:7]) for r in t))
    c[3].metric("再体験したい",sum(w["status"]=="いつか" for w in data["experience_wishes"]))
    st.subheader("今日の宝物")
    if t:
        ids={r["id"]:r for r in t}
        if st.button("宝物をひとつ思い出す") or st.session_state.get("random_id") not in ids:
            st.session_state["random_id"]=random.choice(t)["id"]
        with st.container(border=True):
            show_treasure(ids[st.session_state["random_id"]])
    else: st.info("宝物発見から、最初の一つを保存できます。")

elif page==pages[1]:
    st.header("🔍 宝物発見")
    mode=st.radio("操作",["新しい宝物","編集・削除"],horizontal=True,key="treasure_mode")
    if mode=="新しい宝物":
        treasure_form()
    else:
        row=select_record("treasures","edit_treasure")
        if row:
            treasure_form(row)
            if st.checkbox("この宝物を削除する",key="confirm_t_"+row["id"]) and st.button("削除を実行",key="delete_t_"+row["id"]):
                remove("treasures",row)

elif page==pages[2]:
    st.header("💎 宝石コレクション")
    cols=st.columns(4)
    for i,cat in enumerate(CATEGORIES):
        cols[i%4].metric(ICONS[cat]+" "+cat,sum(r["category"]==cat for r in data["treasures"]))
    rows=filter_treasures("collection")
    if not rows: st.info("条件に合う宝物はまだありません。")
    for row in rows:
        with st.container(border=True): show_treasure(row)

elif page==pages[3]:
    st.header("📚 好きなもの図鑑")
    st.caption("今も好きなもの、昔の好きなもの。変化しても大丈夫。")
    mode=st.radio("操作",["一覧","登録","編集・削除"],horizontal=True,key="likes_mode")
    if mode=="登録": favorites_form()
    elif mode=="編集・削除":
        row=select_record("favorites","edit_likes")
        if row:
            favorites_form(row)
            if st.checkbox("削除する",key="confirm_f_"+row["id"]) and st.button("削除を実行",key="delete_f_"+row["id"]): remove("favorites",row)
    else:
        kind=st.selectbox("種類",["すべて",*KINDS])
        status=st.selectbox("今の気持ち",["すべて","今も好き","以前好きだった","また触れたい"])
        rows=[r for r in data["favorites"] if kind in ("すべて",r["kind"]) and status in ("すべて",r["status"])]
        if not rows: st.info("好きなものの記録はまだありません。")
        for r in rows:
            with st.container(border=True):
                st.subheader(r["title"])
                st.caption(f'{r["kind"]} ・ {r["status"]} ・ {r["date"]}')
                st.text(r["detail"])

elif page==pages[4]:
    st.header("📸 思い出アルバム")
    rows=filter_treasures("album",photos=True)
    if not rows: st.info("写真付きの宝物が見つかりませんでした。")
    for i in range(0,len(rows),3):
        for col,row in zip(st.columns(3),rows[i:i+3]):
            with col:
                st.image(str(store.photos/row["photo"]),use_container_width=True)
                st.subheader(row["title"])
                st.caption(f'{row["date"]} ・ {row["category"]}')
                with st.expander("思い出"): st.text(row["detail"])

elif page==pages[5]:
    st.header("🌈 もう一度体験したい")
    st.caption("期限もノルマもありません。いつか、また。")
    mode=st.radio("操作",["一覧・再体験","登録","編集・削除"],horizontal=True,key="wish_mode")
    if mode=="登録": wish_form()
    elif mode=="編集・削除":
        row=select_record("experience_wishes","edit_wish")
        if row:
            wish_form(row)
            if st.checkbox("削除する",key="confirm_w_"+row["id"]) and st.button("削除を実行",key="delete_w_"+row["id"]):
                for r in data["treasures"]:
                    if r["id"]==row["source"]: r["repeat"]=False
                remove("experience_wishes",row)
    else:
        row=select_record("experience_wishes","log_wish")
        if row:
            st.subheader(row["title"])
            st.caption(row["status"])
            st.text(row["detail"])
            with st.form("experience_"+row["id"]):
                day=st.date_input("体験日",TODAY,min_value=date(1900,1,1),max_value=date(2200,12,31))
                detail=st.text_area("体験・気づき",max_chars=12000)
                add=st.checkbox("新しい宝物としても記録する",True)
                submit=st.form_submit_button("体験を記録する",type="primary")
            if submit:
                new("experience_logs",title=row["title"],date=day.isoformat(),detail=detail,wish_id=row["id"])
                row["status"]="体験済み"
                if add: new("treasures",title=row["title"],date=day.isoformat(),category="思い出",detail=detail,place="",companion="",rating=0,photo="",favorite=False,repeat=False)
                commit("再体験を記録しました 🌈")
            if row["status"]=="体験済み" and st.button("またいつか体験したい",key="wish_reset_"+row["id"]):
                row["status"]="いつか"; commit()
        st.subheader("再体験の履歴")
        for r in sorted(data["experience_logs"],key=lambda x:x["date"],reverse=True):
            with st.expander(label(r)):
                st.text(r["detail"])
                if st.checkbox("履歴を削除する",key="confirm_log_"+r["id"]) and st.button("削除",key="delete_log_"+r["id"]): remove("experience_logs",r)

elif page==pages[6]:
    st.header("🍀 幸福図鑑")
    st.caption("記録件数は幸福度ではありません。自分の好みや思い出を知るための手がかりです。")
    if data["treasures"]:
        df=pd.DataFrame(data["treasures"])
        cats=df["category"].value_counts().reindex(CATEGORIES,fill_value=0).rename_axis("種類").reset_index(name="件数")
        months=df["date"].str[:7].value_counts().sort_index().rename_axis("年月").reset_index(name="件数")
        a,b=st.columns(2)
        a.plotly_chart(px.bar(cats,x="種類",y="件数",title="宝石の種類"),use_container_width=True)
        b.plotly_chart(px.bar(months,x="年月",y="件数",title="月ごとの記録"),use_container_width=True)
        st.subheader("記録によく登場する場所")
        places=df.loc[df["place"].str.strip()!="","place"].value_counts().head(10)
        if len(places): st.bar_chart(places)
        else: st.caption("場所の記録はまだありません。")
    else: st.info("宝物を登録するとグラフが表示されます。")
    if data["favorites"]:
        likes=pd.DataFrame(data["favorites"])
        summary=likes.groupby(["kind","status"]).size().reset_index(name="件数")
        st.plotly_chart(px.bar(summary,x="kind",y="件数",color="status",title="好きなものの変化"),use_container_width=True)
    st.metric("再体験の記録",len(data["experience_logs"]))
    st.subheader("今日の気づき")
    with st.form("reflection"):
        message=st.text_area("気づいたこと",max_chars=12000)
        submit=st.form_submit_button("振り返りを保存")
    if submit:
        if message.strip(): new("reflections",date=TODAY.isoformat(),detail=message.strip()); commit()
        else: st.warning("気づきを入力してください。")
    for r in reversed(data["reflections"]):
        with st.expander(r["date"]):
            st.text(r["detail"])
            if st.checkbox("振り返りを削除する",key="confirm_r_"+r["id"]) and st.button("削除",key="delete_r_"+r["id"]): remove("reflections",r)

else:
    st.header("⚙️ データ管理")
    st.caption("記録はこのアプリを動かす端末の data フォルダに平文で保存されます。外部APIへの送信はありません。")
    st.subheader("バックアップ・出力")
    st.download_button("JSON（写真なし）",encode(data),"LifeTreasures.json","application/json")
    if st.button("写真付きZIPを準備"):
        st.session_state["backup"]=store.backup(data)
    if "backup" in st.session_state:
        st.download_button("写真付きZIPをダウンロード",st.session_state["backup"],"LifeTreasures_backup.zip","application/zip")
    st.download_button("CSV一括ZIP",csv_zip(data),"LifeTreasures_csv.zip","application/zip")
    st.download_button("Markdownレポート",markdown(data),"LifeTreasures.md","text/markdown")
    st.divider()
    st.subheader("バックアップを復元")
    st.warning("復元は現在の記録を置き換えます。先に写真付きZIPを保存してください。")
    upload=st.file_uploader("バックアップファイル（100MB以下）",type=["json","zip"])
    confirm=st.checkbox("現在の記録を置き換えることに同意する")
    if st.button("復元する",disabled=not (upload and confirm),type="primary"):
        try:
            store.restore(upload.getvalue(),upload.name.lower().endswith(".zip"))
        except Exception as exc:
            st.error(f"復元できませんでした: {exc}")
        else:
            st.session_state.pop("backup",None)
            st.session_state["flash"]="復元しました"
            st.rerun()
    st.caption("宝物・好きなもの・再体験の編集・削除はそれぞれのメニューから行えます。")
