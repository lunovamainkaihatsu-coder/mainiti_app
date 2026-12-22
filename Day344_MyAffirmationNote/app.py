"""Day344 — 人生の自己肯定ノート"""
import os
import random
from datetime import date
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
from storage import *

st.set_page_config(page_title="人生の自己肯定ノート",page_icon="🌱",layout="wide")
st.markdown("""<style>
.block-container{max-width:1060px;padding-top:2rem}
[data-testid="stMetric"]{background:rgba(73,136,103,.09);padding:16px;border-radius:14px}
</style>""",unsafe_allow_html=True)
db=Store(os.environ.get("AFFIRMATION_NOTE_DATA",str(Path(__file__).parent/"data"/"note.json")))
try: data=db.load()
except Exception as e:
    st.error(f"データを読み込めません。元ファイルを保全してください: {e}");st.stop()
today=date.today()
TITLES={"strengths":"💎 自分の良いところ","steps":"🌱 今日できたこと","words":"💬 自分への言葉","thoughts":"🧠 思考整理","letters":"💌 未来の自分への手紙"}
FIELDS={"note":"メモ（任意）","message":"メッセージ","facts":"実際に起きたこと（事実）","feelings":"感じたこと","interpretation":"自分が考えたこと・解釈","alternative":"他の見方があるとしたら（任意）","support":"今必要なこと・支え（任意）"}
PROMPTS=["書けない日があっても大丈夫。","少し休むという選択もできます。","今は答えを出さなくても大丈夫。","今日の気持ちをそのまま書いてもいい。"]
st.title("🌱 人生の自己肯定ノート")
st.caption("MY AFFIRMATION NOTE / DAY 344")
st.write("できたこと、感じたことを、書きたいときに。自分に点数をつけなくていい。")
if st.session_state.get("flash"): st.success(st.session_state.pop("flash"))

def save(msg="保存しました"):
    try: db.save(data)
    except Exception as e: st.error(f"保存できませんでした: {e}");st.stop()
    st.session_state.pop("support_id",None)
    st.session_state["flash"]=msg;st.rerun()
def editor(table,row=None):
    r=row or {};key=table+"_"+(r["id"] if row else "new")
    with st.form(key):
        v={"title":st.text_input("タイトル（必須）",r.get("title",""),max_chars=200).strip(),
           "date":st.date_input("記録日",date.fromisoformat(r.get("date",today.isoformat())),min_value=date(1900,1,1),max_value=date(2200,12,31)).isoformat()}
        for field in SCHEMA[table]:
            if field in v: continue
            if field=="category": v[field]=st.selectbox("分類",CATEGORIES,index=CATEGORIES.index(r.get(field,CATEGORIES[0])))
            elif field=="favorite": v[field]=st.checkbox("応援メッセージとして表示してもよい",r.get(field,False))
            elif field=="open_on":
                use=st.checkbox("読み返す目安の日を設定する",bool(r.get(field)))
                day=st.date_input("読み返す日",date.fromisoformat(r.get(field) or today.isoformat()),min_value=date(1900,1,1),max_value=date(2200,12,31))
                v[field]=day.isoformat() if use else ""
            else: v[field]=st.text_area(FIELDS[field],r.get(field,""),max_chars=10000,key=key+field)
        submit=st.form_submit_button("保存する",type="primary")
    if submit:
        if not v["title"] or (table in ("words","letters") and not v["message"].strip()):
            st.warning("タイトルと、必要な場合はメッセージを入力してください。");return
        if v.get("open_on") and v["open_on"]<v["date"]:
            st.warning("読み返す日は記録日以降にしてください。");return
        if row: row.update(v)
        else: data[table].append(record(**v))
        save()

def show(table,r,hide_content=False):
    with st.container(border=True):
        st.subheader(r["title"]);st.caption(r["date"]+" ・ "+LABELS[table]+(" ・ "+r["category"] if "category" in r else ""))
        if r.get("open_on"): st.caption("読み返す目安："+r["open_on"])
        if table=="words" and r["favorite"]: st.caption("応援メッセージに登録済み")
        if not hide_content:
            for k,label in FIELDS.items():
                if r.get(k): st.markdown("**"+label+"**");st.text(r[k])

def section(table):
    st.header(TITLES[table])
    if table=="strengths": st.caption("思いつかないときは書かなくても大丈夫。小さな好みや個性でも。")
    if table=="steps": st.caption("休めたこと、頼れたこと、何かを試したことも記録できます。")
    if table=="thoughts": st.caption("考えを変えることを強制しません。つらいときは空欄でも、記録をやめても大丈夫です。")
    if table=="letters": st.caption("読み返す日は目安です。いつでも開けます。通知や自動送信はありません。")
    mode=st.radio("操作",["一覧","新規登録","編集・削除"],horizontal=True,key=table+"_mode")
    if mode=="新規登録": editor(table);return
    if mode=="編集・削除":
        rows={r["id"]:r for r in data[table]}
        if not rows: st.info("まだ記録がありません。");return
        uid=st.selectbox("記録を選ぶ",list(rows),format_func=lambda i:rows[i]["title"]+" / "+rows[i]["date"]+" ("+i[:6]+")",key=table+"_edit")
        editor(table,rows[uid])
        if st.checkbox("削除を確認",key="confirm_"+uid) and st.button("削除",key="delete_"+uid):
            data[table]=[r for r in data[table] if r["id"]!=uid];save("削除しました")
        return
    q=st.text_input("検索",key=table+"_q").strip().casefold()
    rows=[r for r in data[table] if not q or q in " ".join(str(v) for k,v in r.items() if k!="id").casefold()]
    if not rows: st.info("該当する記録はありません。")
    for r in sorted(rows,key=lambda r:r["date"],reverse=True):
        if table=="letters":
            with st.expander(r["title"]+" / "+r["date"]): show(table,r)
        else: show(table,r)

pages=["🏠 マイノート",*TITLES.values(),"🍀 応援メッセージ","📅 振り返りカレンダー","📖 自己理解レポート","⚙️ データ管理"]
page=st.sidebar.radio("メニュー",pages)
st.sidebar.caption("記録は任意。ノルマや点数はありません。")
if page==pages[0]:
    st.info(PROMPTS[today.toordinal()%len(PROMPTS)])
    st.subheader("最近の記録")
    if not entries(data): st.caption("まだ記録はありません。書きたくなったら、好きなメニューを開いてください。")
    for table,r in entries(data)[:5]:
        show(table,r,hide_content=table in ("thoughts","letters"))
    st.caption("このノートは個人の振り返り用で、医療・診断・緊急対応の代わりではありません。")
elif page in TITLES.values(): section(next(k for k,v in TITLES.items() if v==page))
elif page==pages[6]:
    st.header("🍀 応援メッセージ")
    st.caption("自分で表示を許可した言葉だけを読み返せます。")
    pool={r["id"]:r for r in support_pool(data)}
    if not pool: st.info("自分への言葉で、応援メッセージに使いたい言葉を登録できます。")
    elif st.button("言葉をひとつ見る / 別の言葉",type="primary"): st.session_state["support_id"]=random.choice(list(pool))
    selected=st.session_state.get("support_id")
    if selected in pool: show("words",pool[selected])
elif page==pages[7]:
    st.header("📅 振り返りカレンダー")
    c1,c2=st.columns(2)
    year=c1.number_input("年",min_value=1900,max_value=2200,value=today.year,step=1)
    month=c2.selectbox("月",list(range(1,13)),index=today.month-1,format_func=lambda m:f"{m}月")
    grid=pd.DataFrame(month_grid(data,int(year),int(month)),columns=["月","火","水","木","金","土","日"])
    st.dataframe(grid,hide_index=True,use_container_width=True)
    st.caption("● は記録のある日。空白の日も問題ありません。")
    dates=sorted({r["date"] for _,r in entries(data) if r["date"].startswith(f"{year:04d}-{month:02d}")},reverse=True)
    if not dates: st.caption("この月の記録はありません。")
    else:
        selected=st.selectbox("読み返す日",dates)
        day=date.fromisoformat(selected)
        for table,r in entries(data,day,day):
            with st.expander(LABELS[table]+"："+r["title"]): show(table,r)
elif page==pages[8]:
    st.header("📖 自己理解レポート")
    st.caption("選んだ期間と種類の記録を整理します。自己肯定感を評価する機能ではありません。")
    c1,c2=st.columns(2)
    start=c1.date_input("開始日",date(today.year,today.month,1),min_value=date(1900,1,1),max_value=date(2200,12,31))
    end=c2.date_input("終了日",today,min_value=date(1900,1,1),max_value=date(2200,12,31))
    tables=st.multiselect("含める記録",list(SCHEMA),default=["strengths","steps","words"],format_func=lambda k:LABELS[k])
    if start>end: st.warning("終了日を開始日以降にしてください。")
    elif not tables: st.info("種類を選択してください。")
    else:
        rows=entries(data,start,end,tables)
        frame=pd.DataFrame([{"種類":LABELS[k],"記録件数":sum(t==k for t,r in rows)} for k in tables])
        if rows:
            st.plotly_chart(px.bar(frame,x="種類",y="記録件数"),use_container_width=True)
            for table,r in rows:
                with st.expander(LABELS[table]+"："+r["title"]): show(table,r)
            st.download_button("選択した記録をMarkdownで保存",report(data,start,end,tables),"MyReflection.md","text/markdown")
        else: st.info("選択した期間には記録がありません。")
else:
    st.header("⚙️ データ管理")
    st.caption("記録は端末上のJSONに平文保存されます。外部API・クラウド同期なし。他人と共有する端末では注意してください。")
    st.download_button("JSONバックアップ（全記録）",encode(data),"AffirmationNote.json","application/json")
    st.download_button("CSV一括ZIP（全記録）",csv_zip(data),"AffirmationNote_CSV.zip","application/zip")
    st.warning("復元すると現在の記録を置き換えます。先にバックアップしてください。")
    upload=st.file_uploader("復元するJSON（20MB以下）",type=["json"])
    consent=st.checkbox("現在の記録を置き換えることに同意する")
    if st.button("復元",disabled=not(upload and consent),type="primary"):
        try: db.restore(upload.getvalue())
        except Exception as e: st.error(f"復元できませんでした: {e}")
        else:
            st.session_state.pop("support_id",None)
            st.session_state["flash"]="復元しました";st.rerun()
