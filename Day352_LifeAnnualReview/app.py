from datetime import date
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
import pandas as pd
import plotly.express as px
import streamlit as st
from storage import (PATH,KINDS,CATEGORIES,SCHEMAS,uid,year_rows,month_counts,annual_text,load,save,loads,dumps)

st.set_page_config(page_title="Life Annual Review",page_icon="📖",layout="wide")
st.markdown("""
<style>
[data-testid="stAppViewContainer"] {background:linear-gradient(145deg,#faf7f1,#f1f4f7);color:#3c414a}
[data-testid="stHeader"] {background:transparent}
[data-testid="stSidebar"] {background:#e9e9e2}
[data-testid="stSidebar"] p,[data-testid="stSidebar"] label {color:#3c414a}
[data-testid="stMetric"] {background:white;border:1px solid #e2ddd2;border-radius:14px;padding:16px}
[data-testid="stMetric"] * {color:#3c414a!important}
h1,h2,h3 {color:#64523b}
</style>
""",unsafe_allow_html=True)

try:
    db=load()
except (OSError,ValueError,TypeError) as e:
    st.error(f"保存データを読み込めません。上書きせず停止しました：{e}")
    st.caption(str(PATH))
    st.stop()

def commit():
    try:
        save(db)
    except (OSError,ValueError,TypeError) as e:
        st.error(f"保存できませんでした：{e}")
        st.stop()
    st.session_state["notice"]="保存しました。"
    st.rerun()

def write(group,row,fields):
    if "title" in fields and not fields["title"].strip():
        st.warning("タイトルを入力してください。")
        return
    if row:
        row.update(fields)
    else:
        db[group].append(dict(id=uid(),**fields))
    commit()

def remove(group,row):
    confirm=st.checkbox("削除を確認",key="confirm-"+row["id"])
    if st.button("削除",key="delete-"+row["id"],disabled=not confirm):
        db[group].remove(row)
        commit()

if "notice" in st.session_state:
    st.toast(st.session_state.pop("notice"),icon="✅")
with st.sidebar:
    st.title("📖 Life Annual Review")
    st.caption("Day 352 / 365")
    year=st.number_input("振り返る年",1900,2199,min(date.today().year,2199),step=1)
    page=st.radio("メニュー",["ダッシュボード","月別振り返り","実績コレクション","挑戦の記録","学び・教訓","思い出アルバム","分野別振り返り","来年の設計","年間総決算レポート","データ管理"])
    st.divider()
    st.caption("成果だけでなく、歩んだ時間を残す。")

rows=year_rows(db,"entries",year)
next_year=year+1

def entry_form(kind=None,row=None,month=None):
    r=row or {}
    with st.form("entry-"+r.get("id",str(year)+"-"+str(kind)+"-"+str(month)),clear_on_submit=row is None):
        selected=st.selectbox("記録の種類",KINDS,index=KINDS.index(r.get("kind",kind or KINDS[0]))) if kind is None else kind
        m=st.selectbox("月",list(range(1,13)),index=r.get("month",month or date.today().month)-1,format_func=lambda x:f"{x}月")
        cat=st.selectbox("分野",CATEGORIES,index=CATEGORIES.index(r.get("category","その他")))
        title=st.text_input("タイトル",r.get("title",""))
        detail=st.text_area("出来事・内容",r.get("detail",""),height=130)
        learning=st.text_area("気づき・感じたこと（任意）",r.get("learning",""))
        if st.form_submit_button("更新" if row else "記録を追加",type="primary"):
            write("entries",row,dict(year=year,month=m,kind=selected,category=cat,title=title,detail=detail,learning=learning))

def browse(items,kind=None):
    keyword=st.text_input("記録を検索")
    cat=st.selectbox("分野で絞り込み",["すべて",*CATEGORIES])
    filtered=[r for r in items if (cat=="すべて" or r["category"]==cat) and keyword.casefold() in (r["title"]+" "+r["detail"]+" "+r["learning"]).casefold()]
    st.caption(f"{len(filtered)}件")
    if not filtered:
        st.info("該当する記録はありません。")
    for r in sorted(filtered,key=lambda r:r["month"],reverse=True):
        with st.expander(f'{r["month"]}月 ｜ {r["title"]} ｜ {r["category"]}'):
            st.write(r["detail"])
            if r["learning"]:
                st.caption("気づき")
                st.write(r["learning"])
            entry_form(kind,r)
            remove("entries",r)

def plan_form(row=None):
    r=row or {}
    with st.form("plan-"+r.get("id",str(next_year)),clear_on_submit=row is None):
        title=st.text_input("目標・大切にしたいこと",r.get("title",""))
        cat=st.selectbox("分野",CATEGORIES,index=CATEGORIES.index(r.get("category","その他")))
        reason=st.text_area("理由・願い",r.get("reason",""))
        action=st.text_area("最初の小さな一歩",r.get("action",""))
        if st.form_submit_button("更新" if row else "目標を登録"):
            write("plans",row,dict(year=next_year,category=cat,title=title,reason=reason,action=action))

if page=="ダッシュボード":
    st.title(f"{year}年｜人生の一年総決算")
    st.write("一年間の出来事や経験を、自分の言葉で残しましょう。")
    cols=st.columns(4)
    cols[0].metric("全記録",len(rows))
    cols[1].metric("記録のある月",str(sum(v>0 for v in month_counts(db,year).values()))+" / 12")
    cols[2].metric("挑戦の記録",sum(r["kind"]=="挑戦" for r in rows))
    cols[3].metric("学び・教訓",sum(r["kind"]=="学び・教訓" for r in rows))
    st.subheader("月別の記録")
    f=pd.DataFrame([{"月":f"{m}月","件数":n} for m,n in month_counts(db,year).items()])
    st.plotly_chart(px.bar(f,x="月",y="件数",color_discrete_sequence=["#a48d62"]),use_container_width=True)
    st.subheader("最近登録された記録")
    for r in rows[-5:][::-1]:
        with st.expander(f'{r["month"]}月｜{r["title"]}'):
            st.caption(r["kind"]+" ｜ "+r["category"])
            st.write(r["detail"])
    if not rows:
        st.info("「月別振り返り」から記録を始められます。")
elif page=="月別振り返り":
    st.title("📅 月別振り返り")
    month=st.selectbox("対象月",list(range(1,13)),index=date.today().month-1,format_func=lambda m:f"{m}月")
    entry_form(month=month)
    st.subheader(f"{year}年{month}月の記録")
    browse([r for r in rows if r["month"]==month])
elif page in ("実績コレクション","挑戦の記録","学び・教訓","思い出アルバム"):
    kind={"実績コレクション":"実績","挑戦の記録":"挑戦","学び・教訓":"学び・教訓","思い出アルバム":"思い出"}[page]
    st.title({"実績":"🏆 ","挑戦":"🚀 ","学び・教訓":"📚 ","思い出":"💎 "}[kind]+page)
    st.caption({"実績":"小さな達成も、自分にとって大切な出来事も記録できます。",
                "挑戦":"結果や成否にかかわらず、試してみたことを残しましょう。",
                "学び・教訓":"経験で気づいたことを自分の言葉で整理します。",
                "思い出":"印象に残った場面を文章で残すアルバムです。"}[kind])
    entry_form(kind)
    st.subheader("登録済みの記録")
    browse([r for r in rows if r["kind"]==kind],kind)
elif page=="分野別振り返り":
    st.title("🧭 分野別振り返り")
    cat=st.selectbox("分野",CATEGORIES)
    r=next((r for r in year_rows(db,"reviews",year) if r["category"]==cat),None)
    with st.form(f"review-{year}-{cat}"):
        reflection=st.text_area("一年を振り返って",r["reflection"] if r else "")
        keep=st.text_area("これからも大切にしたいこと",r["keep"] if r else "")
        change=st.text_area("変えたいこと・手放したいこと",r["change"] if r else "")
        if st.form_submit_button("振り返りを保存"):
            write("reviews",r,dict(year=year,category=cat,reflection=reflection,keep=keep,change=change))
    if r:
        remove("reviews",r)
    st.subheader("この分野の記録")
    for item in sorted([x for x in rows if x["category"]==cat],key=lambda x:x["month"]):
        with st.expander(f'{item["month"]}月 ｜ {item["title"]}'):
            st.write(item["detail"])
elif page=="来年の設計":
    st.title(f"🎯 {next_year}年の設計")
    theme=next(iter(year_rows(db,"themes",next_year)),None)
    with st.form(f"theme-{next_year}"):
        title=st.text_input("一年のテーマ",theme["title"] if theme else "")
        detail=st.text_area("テーマに込める思い",theme["detail"] if theme else "")
        if st.form_submit_button("テーマを保存",type="primary"):
            write("themes",theme,dict(year=next_year,title=title,detail=detail))
    if theme:
        remove("themes",theme)
    st.subheader("来年の目標")
    plan_form()
    for r in year_rows(db,"plans",next_year):
        with st.expander(r["category"]+" ｜ "+r["title"]):
            plan_form(r)
            remove("plans",r)
elif page=="年間総決算レポート":
    st.title(f"📊 {year}年 年間総決算")
    if rows:
        f=pd.DataFrame(rows)
        counts=f.groupby(["category","kind"]).size().reset_index(name="件数")
        st.plotly_chart(px.bar(counts,x="category",y="件数",color="kind",title="分野・種類別の記録",labels={"category":"分野","kind":"種類"}),use_container_width=True)
    else:
        st.info("記録を追加すると集計が表示されます。")
    st.caption("記録数は入力内容の集計です。未記録の月や分野があっても問題ありません。")
    report=annual_text(db,year)
    st.download_button("年間レポート（テキスト）",report.encode("utf-8"),f"annual_review_{year}.txt","text/plain")
    with st.expander("年間レポート全文",expanded=True):
        st.text(report)
else:
    st.title("⚙️ データ管理")
    st.caption("すべての年のデータを端末内に保存します。暗号化・クラウド同期はありません。")
    st.download_button("JSONバックアップ（全年度）",dumps(db),"annual_review_backup.json","application/json")
    buf=BytesIO()
    def safe(v):
        if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")):
            return "'"+v
        return v
    with ZipFile(buf,"w",ZIP_DEFLATED) as z:
        for group,schema in SCHEMAS.items():
            f=pd.DataFrame(db[group],columns=["id",*schema])
            for col in f:
                f[col]=f[col].map(safe)
            z.writestr(group+".csv",f.to_csv(index=False).encode("utf-8-sig"))
    st.download_button("CSV一括出力（全年度）",buf.getvalue(),"annual_review_csv.zip","application/zip")
    st.subheader("バックアップ復元")
    upload=st.file_uploader("JSONファイル",type=["json"])
    if upload:
        try:
            candidate=loads(upload.getvalue())
            st.write(f'復元対象：記録 {len(candidate["entries"])}件')
            confirm=st.checkbox("現在の全年度のデータを置き換えることを確認しました")
            if st.button("復元する",disabled=not confirm):
                db.clear()
                db.update(candidate)
                commit()
        except (ValueError,TypeError) as e:
            st.error(f"復元できません：{e}")
