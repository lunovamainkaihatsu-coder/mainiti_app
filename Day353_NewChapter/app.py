from datetime import date
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
import pandas as pd
import plotly.express as px
import streamlit as st
from storage import (PATH,CATEGORIES,STATES,CHOICES,SCHEMAS,uid,year_rows,monthly_stats,remove_goal,load,save,dumps,loads)

st.set_page_config(page_title="New Chapter",page_icon="🌅",layout="wide")
st.markdown("""
<style>
[data-testid="stAppViewContainer"] {background:linear-gradient(145deg,#fcf7ef,#eef3f7);color:#29394b}
[data-testid="stHeader"] {background:transparent}
[data-testid="stSidebar"] {background:#e6ecef}
[data-testid="stSidebar"] p,[data-testid="stSidebar"] label {color:#29394b}
[data-testid="stMetric"] {background:white;border:1px solid #e4ded3;border-radius:15px;padding:16px}
[data-testid="stMetric"] * {color:#29394b!important}
h1,h2,h3 {color:#3e6074}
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
    if st.button("削除",disabled=not confirm,key="delete-"+row["id"]):
        if group=="goals":
            remove_goal(db,row["id"])
        else:
            db[group].remove(row)
        commit()

if "notice" in st.session_state:
    st.toast(st.session_state.pop("notice"),icon="✅")
with st.sidebar:
    st.title("🌅 New Chapter")
    st.caption("Day 353 / 365")
    year=st.number_input("対象年",1900,2200,date.today().year,step=1)
    page=st.radio("メニュー",["ダッシュボード","今年のテーマ","始めたいこと","手放したいこと","年間目標","12ヶ月計画","挑戦の記録","月別振り返り","年間ロードマップ","データ管理"])
    st.divider()
    st.caption("始める。続ける。手放す。")

def rows(group):
    return year_rows(db,group,year)

goals={r["id"]:r for r in rows("goals")}
theme=next(iter(rows("themes")),None)
def goal_label(gid):
    return "関連付けなし" if not gid else goals[gid]["title"]+" ｜ "+gid[:6]

def choice_form(kind,row=None):
    r=row or {}
    with st.form("choice-"+r.get("id",f"{year}-{kind}"),clear_on_submit=row is None):
        title=st.text_input("タイトル",r.get("title",""))
        reason=st.text_area("理由・大切にしたいこと",r.get("reason",""))
        step=st.text_area("無理なく試せる一歩",r.get("next_step",""))
        status=st.selectbox("状態",STATES,index=STATES.index(r.get("status",STATES[0])))
        if st.form_submit_button("更新" if row else "登録"):
            write("choices",row,dict(year=year,kind=kind,title=title,reason=reason,next_step=step,status=status))

def goal_form(row=None):
    r=row or {}
    with st.form("goal-"+r.get("id",str(year)),clear_on_submit=row is None):
        title=st.text_input("目標",r.get("title",""))
        category=st.selectbox("分野",CATEGORIES,index=CATEGORIES.index(r.get("category","その他")))
        detail=st.text_area("希望する変化・目安",r.get("detail",""))
        status=st.selectbox("状態",STATES,index=STATES.index(r.get("status",STATES[0])))
        if st.form_submit_button("更新" if row else "目標を登録"):
            write("goals",row,dict(year=year,title=title,category=category,detail=detail,status=status))

def plan_form(month,row=None):
    r=row or {}
    with st.form("plan-"+r.get("id",f"{year}-{month}"),clear_on_submit=row is None):
        title=st.text_input("行動・予定",r.get("title",""))
        m=st.selectbox("対象月",list(range(1,13)),index=r.get("month",month)-1,format_func=lambda x:f"{x}月")
        options=["",*goals]
        gid=st.selectbox("関連目標",options,index=options.index(r.get("goal_id","")),format_func=goal_label)
        detail=st.text_area("内容・調整メモ",r.get("detail",""))
        status=st.selectbox("状態",STATES,index=STATES.index(r.get("status",STATES[0])))
        if st.form_submit_button("更新" if row else "計画を登録"):
            write("plans",row,dict(year=year,month=m,goal_id=gid,title=title,detail=detail,status=status))

def challenge_form(row=None):
    r=row or {}
    default=date.today() if date.today().year==year else date(year,1,1)
    with st.form("challenge-"+r.get("id",str(year)),clear_on_submit=row is None):
        title=st.text_input("挑戦・経験",r.get("title",""))
        d=st.date_input("日付",date.fromisoformat(r["date"]) if r else default,min_value=date(year,1,1),max_value=date(year,12,31))
        category=st.selectbox("分野",CATEGORIES,index=CATEGORIES.index(r.get("category","その他")))
        experience=st.text_area("試したこと・経験",r.get("experience",""))
        learning=st.text_area("気づき・学び",r.get("learning",""))
        if st.form_submit_button("更新" if row else "記録を追加"):
            write("challenges",row,dict(year=year,date=d.isoformat(),title=title,category=category,experience=experience,learning=learning))

if page=="ダッシュボード":
    st.title(f"{year}年｜人生の新章")
    if theme:
        st.subheader(theme["title"])
        st.write(theme["detail"])
        st.caption("大切にしたいこと："+theme["values"])
    else:
        st.info("「今年のテーマ」で一年のテーマを設定できます。")
    c=st.columns(4)
    c[0].metric("年間目標",len(goals))
    c[1].metric("月別計画",len(rows("plans")))
    c[2].metric("挑戦の記録",len(rows("challenges")))
    c[3].metric("振り返った月",len(rows("reviews")))
    st.subheader("今月の計画" if year==date.today().year else "登録した計画")
    targets=[r for r in rows("plans") if year!=date.today().year or r["month"]==date.today().month]
    if targets:
        st.dataframe(pd.DataFrame([{"月":r["month"],"行動":r["title"],"状態":r["status"]} for r in targets]),hide_index=True,use_container_width=True)
    else:
        st.caption("表示する計画はまだありません。")
    st.subheader("始める・続ける・手放す")
    cols=st.columns(3)
    for col,kind in zip(cols,CHOICES):
        col.markdown("**"+kind+"**")
        for r in [r for r in rows("choices") if r["kind"]==kind][:5]:
            col.write(r["title"])
elif page=="今年のテーマ":
    st.title("🌟 今年のテーマ")
    r=theme or {}
    with st.form(f"theme-{year}"):
        title=st.text_input("一年のテーマ",r.get("title",""))
        values=st.text_area("大切にしたい価値観",r.get("values",""))
        detail=st.text_area("どんな一年にしたいか",r.get("detail",""),height=150)
        if st.form_submit_button("テーマを保存",type="primary"):
            write("themes",theme,dict(year=year,title=title,values=values,detail=detail))
    if theme:
        remove("themes",theme)
elif page in ("始めたいこと","手放したいこと"):
    st.title(("🚀 " if page=="始めたいこと" else "🍃 ")+page)
    if page=="始めたいこと":
        st.caption("新しく試したいこと、すでに大切にしていることも整理できます。")
        kind=st.radio("種類",CHOICES[:2],horizontal=True)
    else:
        kind="手放したい"
        st.caption("減らす・休む・見直すことも選択肢です。")
    choice_form(kind)
    for r in [r for r in rows("choices") if r["kind"]==kind]:
        with st.expander(r["title"]+" ｜ "+r["status"]):
            choice_form(kind,r)
            remove("choices",r)
elif page=="年間目標":
    st.title("🎯 年間目標")
    goal_form()
    cat=st.selectbox("分野で絞り込み",["すべて",*CATEGORIES])
    for r in goals.values():
        if cat!="すべて" and r["category"]!=cat:
            continue
        with st.expander(r["title"]+" ｜ "+r["status"]):
            goal_form(r)
            plans=[p for p in rows("plans") if p["goal_id"]==r["id"]]
            if plans:
                n=sum(p["status"]=="ひと区切り" for p in plans)
                st.progress(n/len(plans),text=f"ひと区切り {n}/{len(plans)} 件")
            st.caption("目標を削除しても月別計画は残り、関連付けだけが解除されます。")
            remove("goals",r)
elif page=="12ヶ月計画":
    st.title("📅 12ヶ月計画")
    month=st.selectbox("表示月",list(range(1,13)),index=date.today().month-1,format_func=lambda m:f"{m}月")
    plan_form(month)
    for r in [r for r in rows("plans") if r["month"]==month]:
        with st.expander(r["title"]+" ｜ "+r["status"]):
            plan_form(month,r)
            remove("plans",r)
elif page=="挑戦の記録":
    st.title("💎 挑戦の記録")
    st.caption("結果だけでなく、試したことや気づいたことを残しましょう。")
    challenge_form()
    keyword=st.text_input("検索")
    for r in sorted(rows("challenges"),key=lambda r:r["date"],reverse=True):
        if keyword.casefold() not in (r["title"]+" "+r["experience"]+" "+r["learning"]).casefold():
            continue
        with st.expander(r["date"]+" ｜ "+r["title"]):
            challenge_form(r)
            remove("challenges",r)
elif page=="月別振り返り":
    st.title("📝 月別振り返り")
    month=st.selectbox("対象月",list(range(1,13)),index=date.today().month-1,format_func=lambda m:f"{m}月")
    r=next((r for r in rows("reviews") if r["month"]==month),None)
    with st.form(f"review-{year}-{month}"):
        reflection=st.text_area("今月の気づき・出来事",r["reflection"] if r else "")
        keep=st.text_area("これからも大切にしたいこと",r["keep"] if r else "")
        change=st.text_area("次の月に調整したいこと",r["change"] if r else "")
        if st.form_submit_button("振り返りを保存"):
            write("reviews",r,dict(year=year,month=month,reflection=reflection,keep=keep,change=change))
    if r:
        remove("reviews",r)
    st.subheader("今月の記録")
    for p in [p for p in rows("plans") if p["month"]==month]:
        st.write(p["title"]+" ｜ "+p["status"])
    for log in [l for l in rows("challenges") if date.fromisoformat(l["date"]).month==month]:
        st.write(log["date"]+" ｜ "+log["title"])
elif page=="年間ロードマップ":
    st.title(f"📊 {year}年 年間ロードマップ")
    frame=pd.DataFrame(monthly_stats(db,year))
    frame["月"]=frame["月"].map(lambda m:f"{m}月")
    st.plotly_chart(px.bar(frame,x="月",y=["計画","ひと区切り","挑戦記録"],barmode="group",
                          color_discrete_sequence=["#6b8b9e","#7fa78f","#d7ad70"],labels={"value":"件数","variable":"種類"}),use_container_width=True)
    for month in range(1,13):
        items=[r for r in rows("plans") if r["month"]==month]
        with st.expander(f"{month}月 ｜ 計画 {len(items)}件",expanded=bool(items)):
            for r in items:
                st.write(r["title"]+" ｜ "+r["status"])
                if r["goal_id"]:
                    st.caption("関連目標："+goals[r["goal_id"]]["title"])
            if not items:
                st.caption("未登録")
    st.caption("件数は記録の集計です。予定の件数や完了率で自分の価値を測る必要はありません。")
else:
    st.title("⚙️ データ管理")
    st.caption("全年度のデータを端末に保存します。暗号化やクラウド同期はありません。")
    st.download_button("JSONバックアップ",dumps(db),"new_chapter_backup.json","application/json")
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
    st.download_button("CSV一括出力",buf.getvalue(),"new_chapter_csv.zip","application/zip")
    st.subheader("バックアップの復元")
    upload=st.file_uploader("JSONファイル",type=["json"])
    if upload:
        try:
            candidate=loads(upload.getvalue())
            st.write(f'復元対象：年間目標 {len(candidate["goals"])}件、月別計画 {len(candidate["plans"])}件')
            confirm=st.checkbox("全年度のデータが置き換わることを確認しました")
            if st.button("復元",disabled=not confirm):
                db.clear()
                db.update(candidate)
                commit()
        except (ValueError,TypeError) as e:
            st.error(f"復元できません：{e}")
