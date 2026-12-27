from datetime import date
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
import pandas as pd
import plotly.express as px
import streamlit as st
from storage import (PATH, CATEGORIES, MARGIN, PRIORITIES, BURDENS, uid, totals, margin, week_days, load, save, dumps, loads)

st.set_page_config(page_title="Life Margin",page_icon="🌿",layout="wide")
st.markdown("""
<style>
[data-testid="stAppViewContainer"] {background:linear-gradient(150deg,#f7f8f2,#eef5f0);color:#304b3d}
[data-testid="stHeader"] {background:transparent}
[data-testid="stSidebar"] {background:#e2ece3}
[data-testid="stSidebar"] p,[data-testid="stSidebar"] label {color:#304b3d}
[data-testid="stMetric"] {background:white;border:1px solid #dce5d8;border-radius:16px;padding:16px}
[data-testid="stMetric"] * {color:#304b3d!important}
h1,h2,h3 {color:#315c49}
</style>
""",unsafe_allow_html=True)
try:
    db=load()
except (OSError,ValueError,TypeError) as e:
    st.error(f"データを読み込めません。上書きせず停止しました：{e}")
    st.caption(str(PATH))
    st.stop()

today=date.today().isoformat()
def commit():
    try:
        save(db)
    except (OSError,ValueError,TypeError) as e:
        st.error(f"保存できませんでした：{e}")
        st.stop()
    st.session_state["notice"]="保存しました。"
    st.rerun()

def duration(m):
    return f"{m//60}時間{m%60:02d}分"

def day_input(label,key):
    return st.date_input(label,key=key).isoformat()

def chart_counts(counts,title):
    frame=pd.DataFrame([{"カテゴリ":c,"分":v} for c,v in counts.items() if v>0])
    if not frame.empty:
        st.plotly_chart(px.pie(frame,names="カテゴリ",values="分",title=title,hole=.55),use_container_width=True)
    else:
        st.info("まだ時間のデータがありません。")

def allocation_form(key,values,caption,on_save):
    with st.form(key):
        st.caption(caption)
        cols=st.columns(2)
        result={c:cols[i%2].number_input(c+"（分）",min_value=0,max_value=1440,value=int(values[c]),step=5,key=key+c)
                for i,c in enumerate(CATEGORIES)}
        if st.form_submit_button("時間配分を保存",type="primary"):
            if sum(result.values())>1440:
                st.warning("合計を1440分以内にしてください。")
            else:
                on_save(result)
                commit()
    st.caption("保存済みの配分合計："+duration(sum(values.values()))+" ｜ 未配分："+duration(1440-sum(values.values())))

def routine_form(r=None):
    with st.form("routine-"+(r["id"] if r else "new"),clear_on_submit=r is None):
        r0=r or {}
        title=st.text_input("日課名",r0.get("title",""))
        cat=st.selectbox("カテゴリ",CATEGORIES,index=CATEGORIES.index(r0.get("category","その他")))
        mins=st.number_input("目安時間（分）",1,1440,r0.get("minutes",30))
        priority=st.selectbox("優先順位",PRIORITIES,index=PRIORITIES.index(r0.get("priority","できれば")))
        burden=st.selectbox("負担感",BURDENS,index=BURDENS.index(r0.get("burden","未評価")))
        note=st.text_area("メモ・短縮案",r0.get("note",""))
        if st.form_submit_button("更新" if r else "日課を登録"):
            if title.strip():
                row=dict(title=title.strip(),category=cat,minutes=mins,priority=priority,burden=burden,note=note)
                if r:
                    r.update(row)
                else:
                    db["routines"].append(dict(id=uid(),**row))
                commit()
            else:
                st.warning("日課名を入力してください。")

def activity_form(day,a=None):
    with st.form("activity-"+(a["id"] if a else day),clear_on_submit=a is None):
        a0=a or {}
        title=st.text_input("活動名",a0.get("title",""))
        cat=st.selectbox("カテゴリ",CATEGORIES,index=CATEGORIES.index(a0.get("category","その他")))
        mins=st.number_input("実際の時間（分）",1,1440,a0.get("minutes",30))
        note=st.text_area("メモ",a0.get("note",""))
        if st.form_submit_button("更新" if a else "活動を記録"):
            current=sum(totals(db["activities"],day).values())-(a["minutes"] if a else 0)
            if not title.strip():
                st.warning("活動名を入力してください。")
            elif current+mins>1440:
                st.warning("一日の合計が24時間を超えます。重複を確認してください。")
            else:
                row=dict(title=title.strip(),category=cat,minutes=mins,date=day,note=note)
                if a:
                    a.update(row)
                else:
                    db["activities"].append(dict(id=uid(),**row))
                commit()

if "notice" in st.session_state:
    st.toast(st.session_state.pop("notice"),icon="✅")
with st.sidebar:
    st.title("🌿 Life Margin")
    st.caption("Day 349 / 365")
    page=st.radio("メニュー",["ダッシュボード","日課管理","時間設計","余白時間管理","リフレッシュリスト","活動記録","負担チェック","バランス分析","週間レポート","データ管理"])
    st.divider()
    st.caption("余白は、埋めなくても大丈夫。")

if page=="ダッシュボード":
    st.title("人生の余白設計室")
    st.write("予定と休息を、自分に合った配分に。")
    actual=totals(db["activities"],today)
    plan=db["plans"].get(today)
    c=st.columns(4)
    c[0].metric("記録した時間",duration(sum(actual.values())))
    c[1].metric("記録した余白",duration(margin(actual)))
    c[2].metric("予定した余白",duration(margin(plan)) if plan is not None else "未設定")
    c[3].metric("登録日課",len(db["routines"]))
    st.caption("未記録の時間は自由時間とみなさず、未記録として扱います。")
    chart_counts(actual,"今日の記録")
    st.subheader("今日の予定")
    if plan is None:
        st.info("「時間設計」で今日の計画を作れます。")
    else:
        st.dataframe(pd.DataFrame([{"カテゴリ":k,"予定（分）":v} for k,v in plan.items()]),hide_index=True,use_container_width=True)
elif page=="日課管理":
    st.title("📋 日課管理")
    routine_form()
    st.subheader("登録済み日課")
    for r in db["routines"]:
        with st.expander(f'{r["title"]} ｜ {duration(r["minutes"])} ｜ {r["priority"]}'):
            routine_form(r)
            if st.button("削除",key="rdel"+r["id"]):
                db["routines"].remove(r)
                commit()
elif page=="時間設計":
    st.title("🕒 時間設計")
    st.caption("分単位で計画します。睡眠・休息も含め、24時間のすべてを埋める必要はありません。")
    with st.expander("理想の一日（比較用）",expanded=True):
        allocation_form("ideal",db["ideal"],"理想の時間配分を設定",lambda result:db.update(ideal=result))
    day=day_input("計画する日","plan-day")
    plan=db["plans"].get(day)
    base=plan if plan is not None else db["ideal"]
    st.subheader(day+" の計画")
    st.caption("未作成の日は理想の配分を初期値として表示します。保存すると日別計画になります。")
    allocation_form("plan-"+day,base,"その日に合わせて調整",lambda result:db["plans"].update({day:result}))
    active=[r for r in db["routines"] if r["priority"]!="お休み中"]
    st.caption("登録済み日課の目安合計（計画には自動加算しません）："+duration(sum(r["minutes"] for r in active)))
elif page=="余白時間管理":
    st.title("🌿 余白時間管理")
    day=day_input("確認する日","margin-day")
    actual=totals(db["activities"],day)
    plan=db["plans"].get(day)
    c1,c2,c3=st.columns(3)
    c1.metric("理想の余白",duration(margin(db["ideal"])))
    c2.metric("予定した余白",duration(margin(plan)) if plan is not None else "未設定")
    c3.metric("記録した余白",duration(margin(actual)))
    st.caption("余白は「休息」と「趣味・自由時間」の合計です。")
    if plan is not None:
        st.write("予定に未配分の時間："+duration(1440-sum(plan.values())))
        st.caption("未配分時間は自動的に余白には加算されません。")
    st.write("記録されていない時間："+duration(1440-sum(actual.values())))
    st.subheader("一日の振り返り")
    prev=next((r for r in db["reflections"] if r["date"]==day),None)
    values=["ゆとりがあった","ちょうどよかった","少し詰め込みすぎた","わからない"]
    with st.form("reflection-"+day):
        feeling=st.selectbox("今日の感覚",values,index=values.index(prev["feeling"]) if prev and prev["feeling"] in values else 1)
        note=st.text_area("自由に過ごせたこと・気づき",prev["note"] if prev else "")
        next_step=st.text_area("明日、減らしたいこと／大切にしたいこと",prev["next"] if prev else "")
        if st.form_submit_button("振り返りを保存"):
            row=dict(date=day,feeling=feeling,note=note,next=next_step)
            if prev:
                prev.update(row)
            else:
                db["reflections"].append(dict(id=uid(),**row))
            commit()
elif page=="リフレッシュリスト":
    st.title("🎨 リフレッシュリスト")
    st.caption("好きな過ごし方をメモして、時間ができたときに選べるようにします。")
    def refresh_form(r=None):
        with st.form("refresh-"+(r["id"] if r else "new"),clear_on_submit=r is None):
            r0=r or {}
            title=st.text_input("過ごし方",r0.get("title",""),placeholder="散歩、音楽を聴く、ぼんやりする")
            mins=st.number_input("目安時間（分）",1,1440,r0.get("minutes",15))
            note=st.text_area("メモ",r0.get("note",""))
            favorite=st.checkbox("お気に入り",r0.get("favorite",False))
            if st.form_submit_button("更新" if r else "登録"):
                if title.strip():
                    row=dict(title=title.strip(),minutes=mins,note=note,favorite=favorite)
                    if r:
                        r.update(row)
                    else:
                        db["refresh"].append(dict(id=uid(),**row))
                    commit()
                else:
                    st.warning("過ごし方を入力してください。")
    refresh_form()
    available=st.number_input("今使える時間（分）",1,1440,30)
    fav=st.checkbox("お気に入りのみ")
    results=[r for r in db["refresh"] if r["minutes"]<=available and (not fav or r["favorite"])]
    st.subheader("時間に合う過ごし方")
    if not results:
        st.caption("該当なし。何も予定しない時間も選択肢です。")
    for r in results:
        st.write(f'{r["title"]} ｜ {duration(r["minutes"])}')
    st.subheader("登録リスト")
    for r in db["refresh"]:
        with st.expander(("⭐ " if r["favorite"] else "")+r["title"]):
            refresh_form(r)
            if st.button("削除",key="refresh-del"+r["id"]):
                db["refresh"].remove(r)
                commit()
elif page=="活動記録":
    st.title("📝 活動記録")
    day=day_input("記録する日","actual-day")
    actual=totals(db["activities"],day)
    st.caption("記録済み："+duration(sum(actual.values()))+" ｜ 未記録："+duration(1440-sum(actual.values())))
    st.caption("同じ時間帯の活動を二重計上しないようにしてください。")
    activity_form(day)
    for a in [r for r in db["activities"] if r["date"]==day]:
        with st.expander(f'{a["title"]} ｜ {duration(a["minutes"])}'):
            activity_form(day,a)
            if st.button("削除",key="activity-del"+a["id"]):
                db["activities"].remove(a)
                commit()
elif page=="負担チェック":
    st.title("⚖️ 負担チェック")
    st.caption("負担感は自分で選んだ目安です。体調や能力の評価ではありません。")
    rows=[r for r in db["routines"] if r["priority"]!="お休み中"]
    c1,c2,c3=st.columns(3)
    c1.metric("日課の目安合計",duration(sum(r["minutes"] for r in rows)))
    c2.metric("負担感が重い日課",sum(r["burden"]=="重い" for r in rows))
    c3.metric("お休み中",sum(r["priority"]=="お休み中" for r in db["routines"]))
    candidates=[r for r in rows if r["priority"]=="できれば" or r["burden"]=="重い"]
    st.subheader("見直し候補")
    if not candidates:
        st.info("現在、入力条件に合う候補はありません。")
    for r in candidates:
        with st.expander(r["title"]+" ｜ "+r["priority"]+" ｜ "+r["burden"]):
            routine_form(r)
    st.caption("候補は「できれば」または「負担感が重い」の日課です。必要な予定を無理に減らす提案ではありません。")
elif page=="バランス分析":
    st.title("📊 バランス分析")
    day=day_input("比較する日","compare-day")
    actual=totals(db["activities"],day)
    plan=db["plans"].get(day)
    series={"理想":db["ideal"],"実際（記録分）":actual}
    if plan is not None:
        series["日別計画"]=plan
    frame=pd.DataFrame([{"カテゴリ":c,"種類":k,"分":p[c]} for k,p in series.items() for c in CATEGORIES])
    st.plotly_chart(px.bar(frame,x="カテゴリ",y="分",color="種類",barmode="group",color_discrete_sequence=["#a9bfaa","#477d69","#c7b683"]),use_container_width=True)
    st.dataframe(pd.DataFrame([{"カテゴリ":c,**{k:p[c] for k,p in series.items()}} for c in CATEGORIES]),hide_index=True,use_container_width=True)
    st.caption("実際の時間は記録分のみです。差分は不足や失敗を示すものではありません。")
elif page=="週間レポート":
    st.title("📅 週間レポート")
    d=st.date_input("対象の週の日付")
    days=week_days(d)
    summaries=[]
    for day in days:
        actual=totals(db["activities"],day)
        plan=db["plans"].get(day)
        summaries.append({"日付":day,"記録分（分）":sum(actual.values()),
                          "休息（分）":actual["休息"] if sum(actual.values()) else None,
                          "自由時間（分）":actual["趣味・自由時間"] if sum(actual.values()) else None,
                          "予定余白（分）":margin(plan) if plan is not None else None})
    f=pd.DataFrame(summaries)
    logged=int((f["記録分（分）"]>0).sum())
    c1,c2=st.columns(2)
    c1.metric("記録のある日",str(logged)+" / 7")
    c2.metric("記録のある日の平均余白",duration(round((f["休息（分）"].sum()+f["自由時間（分）"].sum())/logged)) if logged else "—")
    st.plotly_chart(px.bar(f,x="日付",y=["休息（分）","自由時間（分）"],title="記録した余白時間",color_discrete_sequence=["#739d87","#c0ad83"]),use_container_width=True)
    st.dataframe(f,hide_index=True,use_container_width=True)
    st.caption("未記録日は空欄です。平均は記録のある日だけで計算します（部分記録を含む）。")
    st.subheader("振り返り")
    for r in sorted(db["reflections"],key=lambda r:r["date"]):
        if r["date"] in days:
            with st.expander(r["date"]+" ｜ "+r["feeling"]):
                st.write(r["note"])
                st.write("次に大切にしたいこと："+r["next"])
else:
    st.title("⚙️ データ管理")
    st.caption("データは端末内に保存され、暗号化・クラウド同期はされません。")
    st.download_button("JSONバックアップ",dumps(db),"life_margin_backup.json","application/json")
    buf=BytesIO()
    def safe(v):
        if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")):
            return "'"+v
        return v
    schemas={"routines":["id","title","category","minutes","priority","burden","note"],
             "activities":["id","title","category","minutes","date","note"],
             "refresh":["id","title","minutes","note","favorite"],
             "reflections":["id","date","feeling","note","next"]}
    with ZipFile(buf,"w",ZIP_DEFLATED) as z:
        for key,cols in schemas.items():
            f=pd.DataFrame(db[key],columns=cols)
            for col in f:
                f[col]=f[col].map(safe)
            z.writestr(key+".csv",f.to_csv(index=False).encode("utf-8-sig"))
        f=pd.DataFrame([{"日付":d,**p} for d,p in db["plans"].items()],columns=["日付",*CATEGORIES])
        z.writestr("plans.csv",f.to_csv(index=False).encode("utf-8-sig"))
        z.writestr("ideal.csv",pd.DataFrame([db["ideal"]],columns=CATEGORIES).to_csv(index=False).encode("utf-8-sig"))
    st.download_button("CSV一括出力",buf.getvalue(),"life_margin_csv.zip","application/zip")
    st.subheader("復元")
    upload=st.file_uploader("JSONバックアップを選択",type=["json"])
    if upload:
        try:
            candidate=loads(upload.getvalue())
            st.write(f'復元内容：日課 {len(candidate["routines"])} 件、活動 {len(candidate["activities"])} 件')
            confirm=st.checkbox("現在の全データが置き換わることを確認しました")
            if st.button("復元する",disabled=not confirm):
                db.clear()
                db.update(candidate)
                commit()
        except (ValueError,TypeError) as e:
            st.error(f"復元できません：{e}")
