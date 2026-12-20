"""Day342 — 人生の実績博物館"""
import os
from datetime import date
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
from storage import *

st.set_page_config(page_title="人生の実績博物館",page_icon="🏛️",layout="wide")
st.markdown("""<style>
.block-container{max-width:1160px;padding-top:2rem}
[data-testid="stMetric"]{background:rgba(156,125,72,.10);padding:16px;border-radius:14px}
[data-testid="stImage"] img{border-radius:12px}
</style>""",unsafe_allow_html=True)
db=Store(os.environ.get("ACHIEVEMENT_MUSEUM_DATA",str(Path(__file__).parent/"data"/"museum.json")))
try: data=db.load()
except Exception as e:
    st.error(f"データを読み込めません。元のファイルを保全してください: {e}");st.stop()
today=date.today()
st.title("🏛️ 人生の実績博物館")
st.caption("ACHIEVEMENT MUSEUM  /  DAY 342")
st.write("これまでの歩みを、自分のペースで展示する。")
if st.session_state.get("flash"): st.success(st.session_state.pop("flash"))

LABELS={"description":"概要・取り組んだこと","role":"自分の担当・役割","skills":"使用技術・学んだこと","result":"成果・気づき","evidence":"出典・参考URL・証拠のメモ"}
rooms={"🏅 実績展示室":KINDS[0],"💻 作品展示室":KINDS[1],"📜 資格展示室":KINDS[2],"🌱 小さな成功展示室":KINDS[3]}
pages=["🏠 博物館ホール",*rooms,"🕰️ 人生の年表","💎 特別展示室","📊 実績分析","📁 ポートフォリオ","⚙️ データ管理"]

def save(msg="保存しました"):
    try: db.save(data)
    except Exception as e: st.error(f"保存できませんでした: {e}");st.stop()
    st.session_state.pop("portfolio",None)
    st.session_state["flash"]=msg;st.rerun()

def editor(kind,row=None):
    r=row or {};key=kind+(r["id"] if row else "_new")
    with st.form(key):
        title=st.text_input("展示タイトル（必須）",r.get("title",""),max_chars=300)
        c1,c2=st.columns(2)
        area=c1.selectbox("分野",AREAS,index=AREAS.index(r.get("area",AREAS[0])))
        day=c2.date_input("実績・経験の日付",date.fromisoformat(r.get("date",today.isoformat())),min_value=date(1900,1,1),max_value=date(2200,12,31))
        new_kind=st.selectbox("展示室",KINDS,index=KINDS.index(r.get("kind",kind)))
        fields={k:st.text_area(label,r.get(k,""),max_chars=12000,key=key+k) for k,label in LABELS.items()}
        image=st.file_uploader("画像（任意・10MBまで）",type=["png","jpg","jpeg","webp"])
        remove=st.checkbox("現在の画像を外す") if r.get("image") else False
        favorite=st.checkbox("特別展示に追加",r.get("favorite",False))
        submit=st.form_submit_button("展示を保存",type="primary")
    if submit:
        if not title.strip(): st.warning("タイトルを入力してください。");return
        picture="" if remove else r.get("image","")
        if image:
            try: picture=normalize_image(image.getvalue())
            except Exception as e: st.error(f"画像を読み込めませんでした: {e}");return
        values=dict(title=title.strip(),kind=new_kind,area=area,date=day.isoformat(),favorite=favorite,image=picture,**fields)
        if row: row.update(values)
        else: data["exhibits"].append(record(**values))
        save("展示を保存しました")

def show(r):
    with st.container(border=True):
        st.subheader(r["title"])
        st.caption(" ・ ".join([r["date"],r["kind"],r["area"],"⭐ 特別展示" if r["favorite"] else ""]).rstrip(" ・"))
        if r["image"]: st.image(decode_image(r["image"]),width=320)
        for k,label in LABELS.items():
            if r[k]: st.markdown("**"+label+"**");st.text(r[k])

def browse(prefix,kind="",favorite=False):
    c1,c2,c3=st.columns(3)
    area=c1.selectbox("分野",["",*AREAS],format_func=lambda v:v or "すべて",key=prefix+"area")
    years=sorted({r["date"][:4] for r in data["exhibits"]},reverse=True)
    year=c2.selectbox("年",["",*years],format_func=lambda v:v or "すべて",key=prefix+"year")
    q=c3.text_input("キーワード",key=prefix+"q")
    rows=filter_rows(data,kind,area,year,q,favorite)
    if not rows: st.info("該当する展示はありません。")
    return rows

page=st.sidebar.radio("メニュー",pages)
st.sidebar.caption("記録件数は自分の価値を測るものではありません。")
if page==pages[0]:
    rows=data["exhibits"]
    cols=st.columns(4)
    for col,kind in zip(cols,KINDS): col.metric(kind,sum(r["kind"]==kind for r in rows))
    st.subheader("最近の展示")
    if not rows: st.info("各展示室から、最初の記録を登録できます。")
    for r in filter_rows(data)[:5]: show(r)
elif page in rooms:
    kind=rooms[page];st.header(page)
    mode=st.radio("操作",["一覧","新規登録","編集・削除"],horizontal=True,key=kind+"_mode")
    if mode=="新規登録": editor(kind)
    elif mode=="編集・削除":
        rows={r["id"]:r for r in filter_rows(data,kind=kind)}
        if not rows: st.info("まだ展示がありません。")
        else:
            uid=st.selectbox("展示を選ぶ",list(rows),format_func=lambda i:rows[i]["title"]+" / "+rows[i]["date"]+" ("+i[:6]+")",key=kind+"_edit")
            editor(kind,rows[uid])
            if st.checkbox("この展示を削除する",key="confirm_"+uid) and st.button("削除",key="delete_"+uid):
                data["exhibits"]=[r for r in data["exhibits"] if r["id"]!=uid];save("削除しました")
    else:
        for r in browse(kind,kind=kind): show(r)
elif page==pages[5]:
    st.header("🕰️ 人生の年表")
    rows=browse("timeline")
    order=st.radio("並び順",["新しい順","古い順"],horizontal=True)
    if order=="古い順": rows=list(reversed(rows))
    previous=None
    for r in rows:
        if r["date"][:4]!=previous:
            previous=r["date"][:4];st.header(previous+"年")
        show(r)
elif page==pages[6]:
    st.header("💎 特別展示室")
    for r in browse("favorite",favorite=True): show(r)
elif page==pages[7]:
    st.header("📊 実績分析")
    st.caption("件数は記録の分布です。能力や成果の優劣を判定しません。")
    if not data["exhibits"]: st.info("記録を登録するとグラフが表示されます。")
    else:
        df=pd.DataFrame([{k:v for k,v in r.items() if k!="image"} for r in data["exhibits"]])
        c1,c2=st.columns(2)
        a=df["area"].value_counts().rename_axis("分野").reset_index(name="件数")
        b=df["kind"].value_counts().rename_axis("展示室").reset_index(name="件数")
        c1.plotly_chart(px.bar(a,x="分野",y="件数"),use_container_width=True)
        c2.plotly_chart(px.bar(b,x="展示室",y="件数"),use_container_width=True)
        df["年"]=df["date"].str[:4]
        y=df.groupby(["年","kind"]).size().reset_index(name="件数").rename(columns={"kind":"展示室"})
        st.plotly_chart(px.bar(y,x="年",y="件数",color="展示室",barmode="stack"),use_container_width=True)
elif page==pages[8]:
    st.header("📁 ポートフォリオ")
    st.caption("共有したい記録だけを選んでMarkdown・CSV・任意の画像をZIPにまとめます。公開前に個人情報や機密情報を確認してください。")
    rows={r["id"]:r for r in filter_rows(data)}
    title=st.text_input("ポートフォリオのタイトル","My Portfolio",max_chars=300)
    picked=st.multiselect("掲載する展示",list(rows),format_func=lambda i:rows[i]["title"]+" / "+rows[i]["date"]+" ("+i[:6]+")")
    images=st.checkbox("画像も含める（任意）",False)
    if st.button("ZIPを作成",type="primary",disabled=not picked or not title.strip()):
        st.session_state["portfolio"]=(title,picked,images,portfolio_zip([rows[i] for i in picked],title.strip(),images))
    cached=st.session_state.get("portfolio")
    if cached and cached[:3]==(title,picked,images):
        st.download_button("ポートフォリオをダウンロード",cached[3],"AchievementPortfolio.zip","application/zip")
elif page==pages[9]:
    st.header("⚙️ データ管理")
    st.caption("写真を含め、ローカルのJSONに保存します。")
    st.download_button("画像付きJSONバックアップ",encode(data),"AchievementMuseum.json","application/json")
    st.download_button("展示一覧CSV（画像なし）",csv_bytes(data["exhibits"]),"AchievementMuseum.csv","text/csv")
    st.warning("復元は現在の記録を置き換えます。先にバックアップしてください。")
    upload=st.file_uploader("復元するJSON（40MB以下）",type=["json"])
    consent=st.checkbox("現在の記録を置き換えることに同意する")
    if st.button("復元",disabled=not(upload and consent),type="primary"):
        try: db.restore(upload.getvalue())
        except Exception as e: st.error(f"復元できませんでした: {e}")
        else:
            st.session_state.pop("portfolio",None)
            st.session_state["flash"]="復元しました";st.rerun()
