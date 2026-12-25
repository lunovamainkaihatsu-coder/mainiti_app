from copy import deepcopy
from datetime import date
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
import pandas as pd
import plotly.express as px
import streamlit as st
from storage import (load, save, loads, dumps, new_issue, new_id, score,
                     priority, STATUSES, CATEGORIES, DATA)

st.set_page_config(page_title="Solution Lab", page_icon="🔍", layout="wide")
st.markdown("""
<style>
[data-testid="stAppViewContainer"] {background: linear-gradient(145deg,#f6f9fc,#edf5f3);color:#173b3b}
[data-testid="stHeader"] {background:transparent}
[data-testid="stSidebar"] {background:#e3efed}
[data-testid="stSidebar"] label, [data-testid="stSidebar"] p {color:#173b3b}
[data-testid="stMetric"] {background:white;border:1px solid #d6e5e2;border-radius:14px;padding:16px}
[data-testid="stMetric"] * {color:#173b3b!important}
h1,h2,h3 {color:#174c4b}
</style>
""", unsafe_allow_html=True)

try:
    data = load()
except (OSError, ValueError, TypeError) as exc:
    st.error(f"保存データを読み込めません。上書きせず停止しました: {exc}")
    st.caption(f"保存先: {DATA}")
    st.stop()

issues = data["issues"]

def commit():
    try:
        save(data)
    except (OSError, ValueError, TypeError) as exc:
        st.error(f"保存できませんでした: {exc}")
        st.stop()
    st.session_state["notice"] = "保存しました。"
    st.rerun()

def choose_issue(key):
    if not issues:
        st.info("まず「課題管理」で課題を登録してください。")
        return None
    ids = [i["id"] for i in issues]
    names = {i["id"]: f'{i["title"]} ｜ {i["status"]} ｜ {i["id"][:6]}' for i in issues}
    chosen = st.selectbox("対象の課題", ids, format_func=names.get, key=key)
    return next(i for i in issues if i["id"] == chosen)

def issue_table(items):
    return pd.DataFrame([{"課題": i["title"], "分類": i["category"], "状況": i["status"],
                          "重要度": i["importance"], "緊急度": i["urgency"],
                          "優先度": priority(i), "登録日": i["created"]} for i in items])

def row_delete(issue, group, row):
    if st.button("削除", key=f'del-{row["id"]}'):
        issue[group].remove(row)
        commit()

def add_row(issue, group, **fields):
    issue[group].append({"id": new_id(), **fields})
    commit()

if "notice" in st.session_state:
    st.toast(st.session_state.pop("notice"), icon="✅")

with st.sidebar:
    st.title("🔍 Solution Lab")
    st.caption("Day 347 / 365")
    page = st.radio("メニュー", ["ダッシュボード", "課題管理", "原因分析", "解決策立案", "解決策比較",
                                "アクションプラン", "効果検証", "解決事例集", "分析レポート", "データ管理"])
    st.divider()
    st.caption("問題は仮説と行動に分けて考えよう。")

if page == "ダッシュボード":
    st.title("人生の問題解決研究所")
    st.write("課題を整理し、解決のための小さな一歩を見つける。")
    solved = sum(i["status"] == "解決済み" for i in issues)
    actions = [a for i in issues for a in i["actions"]]
    c = st.columns(4)
    c[0].metric("登録課題", len(issues))
    c[1].metric("解決済み", solved)
    c[2].metric("未完了アクション", sum(not a["done"] for a in actions))
    c[3].metric("解決率", f"{solved / len(issues):.0%}" if issues else "—")
    st.subheader("優先して確認する課題")
    active = sorted((i for i in issues if i["status"] not in ("解決済み", "保留")), key=priority, reverse=True)
    if active:
        st.dataframe(issue_table(active), hide_index=True, use_container_width=True)
    else:
        st.info("現在、進行中の課題はありません。")
    st.subheader("期限の近いアクション")
    upcoming = sorted([(i["title"], a) for i in issues if i["status"] not in ("解決済み", "保留")
                       for a in i["actions"] if not a["done"]], key=lambda item:item[1]["due"])
    for title, action in upcoming[:8]:
        label = "期限超過" if action["due"] < date.today().isoformat() else "期限"
        st.write(f'{label}: {action["due"]} ｜ {title} — {action["title"]}')
    if not upcoming:
        st.caption("未完了のアクションはありません。")

elif page == "課題管理":
    st.title("📋 課題管理")
    with st.form("create"):
        title = st.text_input("課題名")
        category = st.selectbox("分類", CATEGORIES)
        c1,c2 = st.columns(2)
        importance = c1.slider("重要度",1,5,3)
        urgency = c2.slider("緊急度",1,5,3)
        detail = st.text_area("現在の状況・困っていること")
        goal = st.text_area("望ましい状態・解決の基準")
        if st.form_submit_button("課題を登録", type="primary"):
            if title.strip():
                issues.append(new_issue(title.strip(),category,importance,urgency,detail,goal))
                commit()
            else:
                st.warning("課題名を入力してください。")
    st.subheader("登録済み課題")
    keyword = st.text_input("キーワード検索")
    statuses = st.multiselect("状態で絞り込み",STATUSES,default=STATUSES)
    filtered = [i for i in issues if i["status"] in statuses and keyword.lower() in
                (i["title"]+" "+i["detail"]+" "+i["goal"]).lower()]
    if filtered:
        st.dataframe(issue_table(sorted(filtered,key=priority,reverse=True)),hide_index=True,use_container_width=True)
    else:
        st.caption("該当する課題がありません。")
    issue = choose_issue("edit")
    if issue:
        with st.form("edit-"+issue["id"]):
            title = st.text_input("課題名",issue["title"])
            category = st.selectbox("分類",CATEGORIES,index=CATEGORIES.index(issue["category"]))
            status = st.selectbox("状態",STATUSES,index=STATUSES.index(issue["status"]))
            importance = st.slider("重要度",1,5,issue["importance"])
            urgency = st.slider("緊急度",1,5,issue["urgency"])
            detail = st.text_area("状況",issue["detail"])
            goal = st.text_area("解決基準",issue["goal"])
            if st.form_submit_button("更新"):
                if title.strip():
                    issue.update(title=title.strip(),category=category,status=status,
                                 importance=importance,urgency=urgency,detail=detail,goal=goal)
                    commit()
                else:
                    st.warning("課題名を入力してください。")
        with st.expander("課題を削除"):
            confirm = st.checkbox("関連する原因・解決策・行動・検証記録も削除する",key="confirm-"+issue["id"])
            if st.button("課題を削除",disabled=not confirm):
                issues.remove(issue)
                commit()

elif page == "原因分析":
    st.title("🔍 原因分析")
    st.caption("なぜ？を繰り返す方法。回数にこだわらず、事実と仮説を分けて記録しましょう。")
    issue = choose_issue("cause")
    if issue:
        st.info(issue["detail"] or issue["title"])
        for n,row in enumerate(issue["causes"],1):
            with st.expander(f'{n}. {row["question"]}',expanded=True):
                st.write(row["hypothesis"])
                st.caption("根拠・確認事項")
                st.write(row["evidence"] or "未確認")
                row_delete(issue,"causes",row)
        with st.form("cause-"+issue["id"],clear_on_submit=True):
            q = st.text_input("なぜ？",placeholder="例: なぜ作業に時間がかかるのか")
            hypothesis = st.text_area("原因の仮説")
            evidence = st.text_area("根拠・確認したいこと")
            if st.form_submit_button("原因を追加"):
                if q.strip() and hypothesis.strip():
                    add_row(issue,"causes",question=q,hypothesis=hypothesis,evidence=evidence)
                else:
                    st.warning("問いと仮説を入力してください。")

elif page == "解決策立案":
    st.title("💡 解決策立案")
    issue = choose_issue("solution")
    if issue:
        st.write("解決基準："+(issue["goal"] or "未設定"))
        with st.form("solution-"+issue["id"],clear_on_submit=True):
            title = st.text_input("解決策名")
            detail = st.text_area("具体的な方法")
            impact = st.slider("期待効果（高いほど5）",1,5,3)
            effort = st.slider("負担・コスト（大きいほど5）",1,5,3)
            feasibility = st.slider("実現可能性（高いほど5）",1,5,3)
            if st.form_submit_button("解決策を追加"):
                if title.strip():
                    add_row(issue,"solutions",title=title,detail=detail,impact=impact,effort=effort,feasibility=feasibility)
                else:
                    st.warning("解決策名を入力してください。")
        for row in issue["solutions"]:
            with st.expander(row["title"]):
                with st.form("sol-edit-"+row["id"]):
                    name = st.text_input("解決策名",row["title"])
                    detail = st.text_area("方法",row["detail"])
                    impact = st.slider("期待効果",1,5,row["impact"])
                    effort = st.slider("負担",1,5,row["effort"])
                    feasibility = st.slider("実現可能性",1,5,row["feasibility"])
                    if st.form_submit_button("解決策を更新"):
                        if name.strip():
                            row.update(title=name,detail=detail,impact=impact,effort=effort,feasibility=feasibility)
                            commit()
                        else:
                            st.warning("解決策名を入力してください。")
                row_delete(issue,"solutions",row)

elif page == "解決策比較":
    st.title("⚖️ 解決策比較")
    issue = choose_issue("compare")
    if issue and issue["solutions"]:
        rows = sorted(issue["solutions"],key=score,reverse=True)
        frame = pd.DataFrame([{"解決策":r["title"],"期待効果":r["impact"],"負担":r["effort"],
                               "実現可能性":r["feasibility"],"比較スコア":score(r)} for r in rows])
        st.dataframe(frame,hide_index=True,use_container_width=True)
        chart = frame.assign(案=[f'{n+1}. {r["解決策"]}' for n, r in frame.iterrows()])
        st.plotly_chart(px.bar(chart,x="比較スコア",y="案",orientation="h",range_x=[0,20],
                              color_discrete_sequence=["#248c81"]).update_yaxes(autorange="reversed"),use_container_width=True)
        st.caption("比較スコア = 期待効果×2 + 実現可能性 + (6−負担)。入力した主観的評価を基にした参考指標です。")
        best = [r["title"] for r in rows if score(r)==score(rows[0])]
        st.success("上位候補："+ " / ".join(best))
    elif issue:
        st.info("解決策立案で候補を登録してください。")

elif page == "アクションプラン":
    st.title("🚀 アクションプラン")
    issue = choose_issue("action")
    if issue:
        with st.form("action-"+issue["id"],clear_on_submit=True):
            title = st.text_input("実行する行動")
            due = st.date_input("期限")
            note = st.text_area("手順・メモ")
            if st.form_submit_button("行動を追加"):
                if title.strip():
                    add_row(issue,"actions",title=title,due=due.isoformat(),done=False,note=note)
                else:
                    st.warning("行動名を入力してください。")
        rows = issue["actions"]
        if rows:
            done = sum(r["done"] for r in rows)
            st.progress(done/len(rows),text=f"完了 {done}/{len(rows)} 件")
        for row in sorted(rows,key=lambda r:(r["done"],r["due"])):
            with st.expander(("✅ " if row["done"] else "⬜ ")+row["title"],expanded=not row["done"]):
                with st.form("act-edit-"+row["id"]):
                    title = st.text_input("行動",row["title"])
                    due = st.date_input("期限",date.fromisoformat(row["due"]))
                    note = st.text_area("メモ",row["note"])
                    done = st.checkbox("完了",row["done"])
                    if st.form_submit_button("更新"):
                        if title.strip():
                            row.update(title=title,due=due.isoformat(),note=note,done=done)
                            commit()
                        else:
                            st.warning("行動名を入力してください。")
                row_delete(issue,"actions",row)

elif page == "効果検証":
    st.title("📊 効果検証")
    issue = choose_issue("review")
    if issue:
        st.info("解決基準："+(issue["goal"] or "未設定"))
        with st.form("review-"+issue["id"],clear_on_submit=True):
            when = st.date_input("検証日")
            result = st.text_area("実践した結果・確認できた事実")
            learning = st.text_area("学んだこと・改善点")
            next_step = st.text_area("次の一歩")
            if st.form_submit_button("検証を記録"):
                if result.strip():
                    add_row(issue,"reviews",date=when.isoformat(),result=result,learning=learning,next=next_step)
                else:
                    st.warning("結果を入力してください。")
        for row in sorted(issue["reviews"],key=lambda r:r["date"],reverse=True):
            with st.expander(row["date"],expanded=True):
                st.write(row["result"])
                st.markdown("**学び・改善点**")
                st.write(row["learning"] or "未記入")
                st.markdown("**次の一歩**")
                st.write(row["next"] or "未記入")
                row_delete(issue,"reviews",row)
        status = st.selectbox("検証後の状態",STATUSES,index=STATUSES.index(issue["status"]),key="review-status-"+issue["id"])
        if st.button("状態を更新"):
            issue["status"] = status
            commit()

elif page == "解決事例集":
    st.title("🏆 解決事例集")
    keyword = st.text_input("事例を検索")
    solved = [i for i in issues if i["status"]=="解決済み" and keyword.lower() in
              (i["title"]+" "+i["detail"]+" "+i["goal"]+" "+" ".join(r["learning"]+" "+r["result"] for r in i["reviews"])).lower()]
    if not solved:
        st.info("解決済みの課題がここに蓄積されます。")
    for i in solved:
        with st.expander(i["title"]+" ｜ "+i["category"]):
            st.write("課題："+i["detail"])
            st.write("解決基準："+i["goal"])
            for r in i["causes"]:
                st.write("原因の仮説："+r["hypothesis"])
            for r in i["solutions"]:
                st.write("解決策候補："+r["title"])
            for r in i["actions"]:
                if r["done"]:
                    st.write("完了した行動："+r["title"])
            for r in i["reviews"]:
                st.write("結果："+r["result"])
                st.write("学び："+r["learning"])

elif page == "分析レポート":
    st.title("📈 分析レポート")
    if not issues:
        st.info("課題を登録すると分析が表示されます。")
    else:
        frame=issue_table(issues)
        c1,c2=st.columns(2)
        states=frame["状況"].value_counts().rename_axis("状態").reset_index(name="件数")
        cats=frame["分類"].value_counts().rename_axis("分類").reset_index(name="件数")
        c1.plotly_chart(px.pie(states,names="状態",values="件数",title="課題の状態",hole=.5),use_container_width=True)
        c2.plotly_chart(px.bar(cats,x="分類",y="件数",title="分類別の課題",color_discrete_sequence=["#248c81"]),use_container_width=True)
        bycat=frame.assign(解決済み=frame["状況"].eq("解決済み")).groupby("分類",as_index=False)["解決済み"].mean()
        st.plotly_chart(px.bar(bycat,x="分類",y="解決済み",title="分類別解決率",range_y=[0,1],color_discrete_sequence=["#248c81"]).update_yaxes(tickformat=".0%"),use_container_width=True)
        st.caption("解決率は解決済みの課題数 ÷ 登録課題数（保留を含む）です。個人の能力を評価する指標ではありません。")

else:
    st.title("⚙️ データ管理")
    st.caption("データは端末内のJSONファイルに保存されます。個人情報や機密情報は入力・共有時にご注意ください。")
    st.download_button("JSONバックアップをダウンロード",dumps(data),"solution_lab_backup.json","application/json")
    def safe_cell(value):
        if isinstance(value,str) and value.lstrip().startswith(("=","+","-","@","\t","\r")):
            return "'"+value
        return value
    def csv_bytes(rows, columns):
        frame=pd.DataFrame(rows,columns=columns)
        for col in frame.columns:
            frame[col]=frame[col].map(safe_cell)
        return frame.to_csv(index=False).encode("utf-8-sig")
    buffer=BytesIO()
    with ZipFile(buffer,"w",ZIP_DEFLATED) as archive:
        cols=["id","title","category","importance","urgency","detail","goal","status","created"]
        archive.writestr("issues.csv",csv_bytes(issues,cols))
        fields={"causes":["question","hypothesis","evidence"],
                "solutions":["title","detail","impact","effort","feasibility"],
                "actions":["title","due","done","note"],"reviews":["date","result","learning","next"]}
        for group,columns in fields.items():
            rows=[{"issue_id":i["id"],**r} for i in issues for r in i[group]]
            archive.writestr(group+".csv",csv_bytes(rows,["issue_id","id"]+columns))
    st.download_button("全データをCSV ZIPで出力",buffer.getvalue(),"solution_lab_csv.zip","application/zip")
    st.subheader("バックアップの復元")
    uploaded=st.file_uploader("JSONファイルを選択",type=["json"])
    if uploaded:
        try:
            candidate=loads(uploaded.getvalue())
            st.write(f"復元対象: {len(candidate['issues'])} 件")
            confirm=st.checkbox("現在のデータをすべて置き換えることを確認しました")
            if st.button("復元する",disabled=not confirm):
                data.clear()
                data.update(deepcopy(candidate))
                commit()
        except (ValueError,TypeError) as exc:
            st.error(f"復元できません: {exc}")
