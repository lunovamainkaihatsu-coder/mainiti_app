"""Day346 — 人生の冒険地図"""
import os
import random
from datetime import date
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
from storage import *

st.set_page_config(page_title="人生の冒険地図",page_icon="🗺️",layout="wide")
st.markdown("""<style>
.block-container{max-width:1180px;padding-top:2rem}
[data-testid="stMetric"]{background:rgba(135,112,60,.10);padding:16px;border-radius:14px}
[data-testid="stImage"] img{border-radius:12px}
</style>""",unsafe_allow_html=True)
db=Store(os.environ.get("LIFE_ADVENTURE_DATA",str(Path(__file__).parent/"data"/"adventure.json")))
try: data=db.load()
except Exception as e:
    st.error(f"データを読み込めません。元ファイルを保全してください: {e}");st.stop()
today=date.today()
TITLES={"quests":"📜 クエストボード","interests":"🧭 未知の世界","logs":"⚔️ 冒険日誌","discoveries":"💎 発見の宝箱"}
LABELS={"note":"メモ・体験の記録","purpose":"やってみたい理由","step":"小さな一歩","place":"場所（任意）","discovery":"気づいたこと"}
st.title("🗺️ 人生の冒険地図")
st.caption("LIFE ADVENTURE MAP / DAY 346")
st.write("行き先も、休むタイミングも、自分で選べる冒険。")
if st.session_state.get("flash"): st.success(st.session_state.pop("flash"))
def save(msg="保存しました"):
    try: db.save(data)
    except Exception as e: st.error(f"保存できませんでした: {e}");st.stop()
    st.session_state.pop("idea",None)
    st.session_state["flash"]=msg;st.rerun()
def title_for(table,uid): return next((r["title"] for r in data[table] if r["id"]==uid),"未設定")
def select_ref(table,label,key,current="",optional=False):
    ids=[r["id"] for r in data[table]]
    if optional: ids=["",*ids]
    if not ids:return None
    return st.selectbox(label,ids,index=ids.index(current) if current in ids else 0,format_func=lambda i:title_for(table,i)+" ("+i[:6]+")" if i else "未設定",key=key)
def editor(table,row=None):
    r=row or {};key=table+"_"+(r["id"] if row else "new")
    with st.form(key):
        v={"title":st.text_input("タイトル（必須）",r.get("title",""),max_chars=250).strip()}
        c1,c2=st.columns(2)
        v["region"]=c1.selectbox("冒険の分野",REGIONS,index=REGIONS.index(r.get("region",REGIONS[0])))
        v["date"]=c2.date_input("日付",date.fromisoformat(r.get("date",today.isoformat())),min_value=date(1900,1,1),max_value=date(2200,12,31)).isoformat()
        for k in SCHEMA[table]:
            if k in v:continue
            if k in REFS.get(table,{}):
                p=REFS[table][k];v[k]=select_ref(p,"関連する"+TITLES[p],key+k,r.get(k,""),True)
            elif k=="state": v[k]=st.selectbox("状態",STATES,index=STATES.index(r.get(k,STATES[0])))
            elif k=="favorite":v[k]=st.checkbox("お気に入り",r.get(k,False))
            elif k=="image":
                img=st.file_uploader("写真（任意・10MBまで）",type=["png","jpg","jpeg","webp"])
                remove=st.checkbox("今の写真を外す") if r.get("image") else False
                v[k]="" if remove else r.get(k,"")
            else:v[k]=st.text_area(LABELS[k],r.get(k,""),max_chars=10000,key=key+k)
        complete=st.checkbox("関連クエストを体験済みにする") if table=="logs" else False
        treasure=st.checkbox("気づきを発見の宝箱に追加する") if table=="logs" else False
        submit=st.form_submit_button("保存",type="primary")
    if submit:
        if not v["title"]:st.warning("タイトルを入力してください。");return
        if table=="logs" and img:
            try:v["image"]=normalize_image(img.getvalue())
            except Exception as e:st.error(f"写真を読み込めませんでした: {e}");return
        if row:row.update(v);saved=row
        else:saved=record(**v);data[table].append(saved)
        if complete and v["quest_id"]:
            next(q for q in data["quests"] if q["id"]==v["quest_id"])["state"]="体験済み"
        if treasure and v["discovery"].strip():
            existing=next((r for r in data["discoveries"] if r["log_id"]==saved["id"]),None)
            values=dict(title=saved["title"],region=saved["region"],date=saved["date"],log_id=saved["id"],note=saved["discovery"])
            if existing:existing.update(values)
            else:data["discoveries"].append(record(**values))
        save()
def card(table,r,photo=True):
    with st.container(border=True):
        st.subheader(r["title"])
        st.caption(ICONS[REGIONS.index(r["region"])]+" "+r["region"]+" ・ "+r["date"]+(" ・ "+r["state"] if r.get("state") else ""))
        for field,parent in REFS.get(table,{}).items():
            if r[field]:st.caption("関連："+title_for(parent,r[field]))
        if photo and r.get("image"):st.image(decode_image(r["image"]),use_container_width=True)
        if r.get("favorite"):st.caption("⭐ お気に入り")
        for k,label in LABELS.items():
            if r.get(k):st.markdown("**"+label+"**");st.text(r[k])
def section(table):
    st.header(TITLES[table])
    mode=st.radio("操作",["一覧","新規登録","編集・削除"],horizontal=True,key=table+"_mode")
    if mode=="新規登録":editor(table);return
    if mode=="編集・削除":
        if not data[table]:st.info("まだ記録がありません。");return
        uid=select_ref(table,"編集する記録",table+"_edit")
        row=next(r for r in data[table] if r["id"]==uid)
        editor(table,row)
        children=dependents(data,table,uid)
        if children:st.caption("関連記録があるため、先に参照を解除または削除してください。")
        if st.checkbox("削除を確認",key="confirm_"+uid) and st.button("削除",disabled=bool(children),key="delete_"+uid):
            data[table]=[r for r in data[table] if r["id"]!=uid];save("削除しました")
        return
    rows=browse(table,table)
    if table=="quests":
        state=st.selectbox("状態",["すべて",*STATES],key="quest_state")
        if state!="すべて":rows=[r for r in rows if r["state"]==state]
    if not rows:st.info("該当する記録はありません。")
    for r in rows:
        card(table,r)
        if table=="interests" and st.button("クエストに追加",key="convert_"+r["id"]):
            data["quests"].append(record(title=r["title"],region=r["region"],date=today.isoformat(),interest_id=r["id"],state="いつか",purpose=r["note"],step="",note=""));save("クエストに追加しました")
def browse(table,prefix):
    c1,c2,c3=st.columns(3)
    region=c1.selectbox("分野",["",*REGIONS],format_func=lambda a:a or "すべて",key=prefix+"_region")
    years=sorted({r["date"][:4] for r in data[table]},reverse=True)
    year=c2.selectbox("年",["",*years],format_func=lambda y:y or "すべて",key=prefix+"_year")
    q=c3.text_input("検索",key=prefix+"_q")
    return filter_rows(data,table,region,q,year)
pages=["🏠 冒険者ギルド","🗺️ ワールドマップ",*TITLES.values(),"🎲 ランダムクエスト","📸 思い出ギャラリー","📊 冒険の足跡","⚙️ データ管理"]
page=st.sidebar.radio("メニュー",pages)
st.sidebar.caption("クエストに期限・失敗ペナルティはありません。")
if page==pages[0]:
    cols=st.columns(4)
    for c,t,label in zip(cols,("interests","quests","logs","discoveries"),("未知の世界","クエスト","冒険記録","発見")):c.metric(label,len(data[t]))
    st.subheader("最近の冒険")
    if not data["logs"]:st.info("冒険日誌から、日常の小さな体験を記録できます。")
    for r in filter_rows(data,"logs")[:4]:card("logs",r)
elif page==pages[1]:
    st.header("🗺️ ワールドマップ")
    st.caption("実際の地理地図ではなく、8つの冒険分野を表した世界地図です。")
    counts=region_counts(data)
    cols=st.columns(4)
    for i,r in enumerate(counts):
        with cols[i%4]:
            with st.container(border=True):
                st.title(ICONS[i]);st.subheader(r["分野"])
                st.caption(f'興味 {r["興味"]} 件 / クエスト {r["クエスト"]} 件')
                st.write(f'冒険 {r["冒険記録"]} 件 · 発見 {r["発見"]} 件')
    chosen=st.selectbox("探索するエリア",REGIONS)
    for table in ("interests","quests","logs","discoveries"):
        st.subheader(TITLES[table])
        rows=filter_rows(data,table,region=chosen)
        if not rows:st.caption("まだ記録はありません。")
        for r in rows:card(table,r,photo=False)
elif page in TITLES.values():section(next(k for k,v in TITLES.items() if v==page))
elif page==pages[6]:
    st.header("🎲 ランダムクエスト")
    st.caption("できそうな提案だけを選んでね。何もしない選択もできます。")
    region=st.selectbox("冒険の分野",["",*REGIONS],format_func=lambda x:x or "すべて")
    pool=idea_pool(data,region)
    if st.button("提案を見る / 別の提案",type="primary") or st.session_state.get("idea") not in pool:st.session_state["idea"]=random.choice(pool)
    a,title,uid=st.session_state["idea"]
    with st.container(border=True):
        st.caption(a);st.subheader(title)
        if uid:st.caption("登録済みのクエスト")
        elif st.button("クエストに登録"):
            data["quests"].append(record(title=title,region=a,date=today.isoformat(),interest_id="",state="いつか",purpose="",step="",note=""));save("クエストに追加しました")
elif page==pages[7]:
    st.header("📸 思い出ギャラリー")
    rows=[r for r in browse("logs","gallery") if r["image"]]
    favorite=st.checkbox("お気に入りのみ")
    if favorite:rows=[r for r in rows if r["favorite"]]
    if not rows:st.info("写真付きの冒険記録はありません。")
    for i in range(0,len(rows),3):
        for c,r in zip(st.columns(3),rows[i:i+3]):
            with c:
                st.image(decode_image(r["image"]),use_container_width=True);st.subheader(r["title"]);st.caption(r["date"])
                with st.expander("思い出"):st.text(r["note"])
elif page==pages[8]:
    st.header("📊 冒険の足跡")
    st.caption("記録件数は経験の分布です。冒険の優劣や人の価値を測るものではありません。")
    df=pd.DataFrame(region_counts(data))
    if df[["興味","クエスト","冒険記録","発見"]].sum().sum():
        st.plotly_chart(px.bar(df.melt(id_vars="分野",var_name="種類",value_name="件数"),x="分野",y="件数",color="種類",barmode="group"),use_container_width=True)
    if data["logs"]:
        months=pd.Series([r["date"][:7] for r in data["logs"]]).value_counts().sort_index().rename_axis("年月").reset_index(name="冒険記録")
        st.plotly_chart(px.bar(months,x="年月",y="冒険記録"),use_container_width=True)
    else:st.info("冒険日誌に記録すると、月別の足跡が表示されます。")
else:
    st.header("⚙️ データ管理")
    st.caption("写真も含め、ローカルJSONに平文保存されます。")
    st.download_button("写真付きJSONバックアップ",encode(data),"LifeAdventureMap.json","application/json")
    st.download_button("CSV一括ZIP（写真なし）",csv_zip(data),"LifeAdventureMap_CSV.zip","application/zip")
    st.warning("復元すると現在の記録が置き換わります。先にバックアップしてください。")
    upload=st.file_uploader("復元するJSON（40MB以下）",type=["json"])
    consent=st.checkbox("現在の記録を置き換えることに同意する")
    if st.button("復元",disabled=not(upload and consent),type="primary"):
        try:db.restore(upload.getvalue())
        except Exception as e:st.error(f"復元できませんでした: {e}")
        else:
            st.session_state.pop("idea",None);st.session_state["flash"]="復元しました";st.rerun()
