import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import networkx as nx
import json, uuid, io, zipfile, copy, os
from pathlib import Path
from datetime import date

st.set_page_config(page_title='人生のスキルツリー',page_icon='🌳',layout='wide')
P=Path(__file__).parent/'data'/'skills.json'
TABLES=['skills','skill_dependencies','skill_reviews','learning_logs','quests','quest_logs','jobs','roadmaps','skill_fusions']
CATS=['技術・IT','経営・ビジネス','財務・金融','創造・デザイン','コミュニケーション','知識・教養','身体・健康','精神・自己管理','語学・国際','その他']
def uid(): return uuid.uuid4().hex
def fresh(): return {**{k:[] for k in TABLES},'profile':{},'settings':{}}
def graph(d):
    g=nx.DiGraph(); g.add_nodes_from(s['id'] for s in d['skills'])
    g.add_edges_from((r['prerequisite'],r['skill']) for r in d['skill_dependencies']); return g
def validate(d):
    if not isinstance(d,dict) or any(not isinstance(d.get(k),list) for k in TABLES): raise ValueError('データ構造が不正です')
    for k in TABLES:
        ids=[r['id'] for r in d[k]]
        if len(ids)!=len(set(ids)): raise ValueError('ID重複')
    ids={s['id'] for s in d['skills']}; qs={q['id'] for q in d['quests']}
    for s in d['skills']:
        if not 0<=s['level']<=5 or not 1<=s['target']<=5: raise ValueError('習熟度が不正')
    for r in d['skill_dependencies']:
        if not {r['skill'],r['prerequisite']}<=ids or not 1<=r['required']<=5: raise ValueError('前提条件が不正')
    if not nx.is_directed_acyclic_graph(graph(d)): raise ValueError('循環参照は禁止です')
    for k in ['skill_reviews','learning_logs','roadmaps']:
        if any(r['skill'] not in ids for r in d[k]): raise ValueError('スキル参照が不正')
    for k in ['jobs','skill_fusions']:
        if any(not set(r['skills'])<=ids for r in d[k]): raise ValueError('スキル参照が不正')
    pairs=[(r['quest'],r['date']) for r in d['quest_logs']]
    if len(pairs)!=len(set(pairs)) or any(r['quest'] not in qs for r in d['quest_logs']): raise ValueError('クエスト履歴が不正')
    for k in ['learning_logs','quest_logs','skill_reviews']:
        for r in d[k]:
            date.fromisoformat(r['date'])
            if not isinstance(r['xp'],int) or r['xp']<0: raise ValueError('XPが不正')
    if any(r['minutes']<1 or r['xp']!=r['minutes']//10*5 for r in d['learning_logs']): raise ValueError('学習時間が不正')
    bonuses=[r['skill'] for r in d['skill_reviews'] if r['xp']]
    if len(bonuses)!=len(set(bonuses)) or any(r['xp'] not in (0,50) for r in d['skill_reviews']): raise ValueError('習得報酬が不正')
    return d
def save(d):
    validate(d); P.parent.mkdir(exist_ok=True); tmp=P.with_suffix('.tmp'); tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8'); os.replace(tmp,P)
try: d=validate(json.loads(P.read_text(encoding='utf-8'))) if P.exists() else fresh()
except Exception as e: st.error(f'保存データを読み込めません: {e}'); st.stop()
def commit(new):
    try: save(new)
    except Exception as e: st.error(str(e)); return
    st.rerun()
def put(k,r):
    new=copy.deepcopy(d); new[k]=[x for x in new[k] if x['id']!=r['id']]+[r]; commit(new)
def remove(k,i):
    new=copy.deepcopy(d); new[k]=[x for x in new[k] if x['id']!=i]; commit(new)
S={s['id']:s for s in d['skills']}; names=lambda i:S[i]['name']
def ready(i): return all(S[r['prerequisite']]['level']>=r['required'] for r in d['skill_dependencies'] if r['skill']==i)
def mastered(s): return s['level']>=s['target']
def state(i): return '習得済み' if mastered(S[i]) else '習得可能' if ready(i) else '未解放'
def progress(s): return min(1,s['level']/s['target'])
def choose(k,label):
    options=['']+[r['id'] for r in d[k]]; lookup={r['id']:r.get('name',r.get('date','')+' '+r.get('content','')[:30]) for r in d[k]}
    i=st.selectbox(label,options,format_func=lambda x:lookup.get(x,'新規登録'),key=k+'_pick'); return next((r for r in d[k] if r['id']==i),{})
def delete(k,r):
    if r and st.button('削除',key=k+'_delete'): remove(k,r['id'])
def table(rows):
    if rows: st.dataframe(pd.DataFrame(rows),hide_index=True,use_container_width=True)
    else: st.info('まだ記録がありません。')
def sel(label,default,key): return st.multiselect(label,list(S),default=default,format_func=names,key=key)
def xp_total(): return sum(r['xp'] for k in ['learning_logs','quest_logs','skill_reviews'] for r in d[k])
st.title('🌳 人生のスキルツリー'); st.caption('UNLOCK YOUR POTENTIAL｜習熟度は自己評価、XPはゲーム内指標です。')
tabs=st.tabs(['🏠 ホーム','📚 スキル図鑑','🌳 スキルツリー','⚔️ 学習クエスト','👑 ジョブ','🗺️ ロードマップ','🧬 スキル融合','📊 分析・管理'])
with tabs[0]:
    xp=xp_total(); lv=xp//100+1
    st.header(f'Lv.{lv} — {d["profile"].get("name","冒険者")}'); st.progress((xp%100)/100,text=f'{xp} XP / 次のレベルまで {100-xp%100} XP')
    for c,(label,v) in zip(st.columns(4),[('登録スキル',len(S)),('習得済み',sum(map(mastered,S.values()))),('習得可能',sum(state(i)=='習得可能' for i in S)),('学習時間',f'{sum(r["minutes"] for r in d["learning_logs"])/60:.1f} h')]): c.metric(label,v)
    for s in sorted(S.values(),key=lambda s:-s['importance']):
        if not mastered(s): st.progress(progress(s),text=f'{s["name"]}｜{state(s["id"])}')
    with st.form('profile'):
        n=st.text_input('キャラクター名',d['profile'].get('name','冒険者'))
        if st.form_submit_button('プロフィール保存'):
            new=copy.deepcopy(d); new['profile']={'name':n}; commit(new)
with tabs[1]:
    r=choose('skills','編集するスキル'); i=r.get('id',uid())
    with st.form('skill'):
        n=st.text_input('スキル名',r.get('name','')); cat=st.selectbox('分類',CATS,index=CATS.index(r.get('category',CATS[0])))
        desc=st.text_area('説明・目的',r.get('description','')); diff=st.slider('難易度',1,5,r.get('difficulty',3)); imp=st.slider('重要度',1,5,r.get('importance',3))
        level=st.slider('現在の習熟度',0,5,r.get('level',0)); target=st.slider('目標習熟度',1,5,r.get('target',3)); criteria=st.text_area('習得条件・実践の証拠',r.get('criteria','')); material=st.text_area('参考教材',r.get('material','')); deadline=st.date_input('期限',date.fromisoformat(r['deadline']) if r.get('deadline') else None)
        if st.form_submit_button('保存'):
            if not n.strip(): st.error('名前を入力してください')
            else:
                new=copy.deepcopy(d); s=dict(id=i,name=n,category=cat,description=desc,difficulty=diff,importance=imp,level=level,target=target,criteria=criteria,material=material,deadline=str(deadline) if deadline else '')
                new['skills']=[x for x in new['skills'] if x['id']!=i]+[s]
                if not r or level!=r['level'] or target!=r['target']:
                    bonus=50 if mastered(s) and not any(x['skill']==i and x['xp'] for x in d['skill_reviews']) else 0
                    new['skill_reviews'].append(dict(id=uid(),skill=i,date=str(date.today()),level=level,target=target,xp=bonus))
                commit(new)
    if r and st.button('スキル削除'):
        new=copy.deepcopy(d); new['skills']=[x for x in new['skills'] if x['id']!=i]; new['skill_reviews']=[x for x in new['skill_reviews'] if x['skill']!=i]; commit(new)
    q=st.text_input('スキル検索'); table([{'名前':s['name'],'分類':s['category'],'習熟度':s['level'],'目標':s['target'],'状態':state(s['id'])} for s in S.values() if q.lower() in s['name'].lower()])
with tabs[2]:
    if S:
        with st.form('dependency'):
            a=st.selectbox('対象スキル',list(S),format_func=names); b=st.selectbox('前提スキル',list(S),format_func=names); req=st.slider('必要習熟度',1,5,3)
            if st.form_submit_button('前提条件を保存'):
                new=copy.deepcopy(d); new['skill_dependencies']=[r for r in new['skill_dependencies'] if (r['skill'],r['prerequisite'])!=(a,b)]+[dict(id=uid(),skill=a,prerequisite=b,required=req)]; commit(new)
        for r in d['skill_dependencies']:
            c,b=st.columns([4,1]); c.write(f'{names(r["prerequisite"])} Lv.{r["required"]} → {names(r["skill"])}');
            if b.button('解除',key=r['id']): remove('skill_dependencies',r['id'])
        g=graph(d); pos={}
        for y,layer in enumerate(nx.topological_generations(g)):
            for x,i in enumerate(layer): pos[i]=(x-(len(layer)-1)/2,-y)
        fig=go.Figure()
        for a,b in g.edges:
            fig.add_annotation(x=pos[b][0],y=pos[b][1],ax=pos[a][0],ay=pos[a][1],xref='x',yref='y',axref='x',ayref='y',showarrow=True,arrowhead=2,arrowsize=1,opacity=.5)
        for status,color in [('習得済み','#16a34a'),('習得可能','#ca8a04'),('未解放','#888888')]:
            ids=[i for i in S if state(i)==status]; fig.add_trace(go.Scatter(x=[pos[i][0] for i in ids],y=[pos[i][1] for i in ids],text=[names(i) for i in ids],mode='markers+text',textposition='top center',marker=dict(size=25,color=color),name=status))
        fig.update_layout(height=max(400,130*len(list(nx.topological_generations(g)))),xaxis=dict(visible=False),yaxis=dict(visible=False),margin=dict(t=40,b=40)); st.plotly_chart(fig,use_container_width=True)
    else: st.info('スキル図鑑で登録してください。')
with tabs[3]:
    if S:
        r=choose('learning_logs','学習記録の編集')
        with st.form('learning'):
            i=st.selectbox('対象スキル',list(S),index=list(S).index(r.get('skill',next(iter(S)))),format_func=names); day=st.date_input('学習日',date.fromisoformat(r.get('date',str(date.today())))); mins=st.number_input('学習時間（分）',1,1440,r.get('minutes',10)); content=st.text_area('学習内容',r.get('content','')); understanding=st.slider('理解度',1,5,r.get('understanding',3)); result=st.text_area('実践結果・次回課題',r.get('result',''))
            if st.form_submit_button('学習記録保存'): put('learning_logs',dict(id=r.get('id',uid()),skill=i,date=str(day),minutes=mins,content=content,understanding=understanding,result=result,xp=mins//10*5))
        delete('learning_logs',r)
    r=choose('quests','クエスト編集')
    with st.form('quest'):
        n=st.text_input('クエスト名',r.get('name','')); reward=st.number_input('報酬XP',1,1000,r.get('xp',10))
        if st.form_submit_button('クエスト保存') and n.strip(): put('quests',dict(id=r.get('id',uid()),name=n,xp=reward))
    delete('quests',r); day=str(st.date_input('達成日',date.today(),key='questday'))
    for q in d['quests']:
        log=next((r for r in d['quest_logs'] if r['quest']==q['id'] and r['date']==day),None); c,b=st.columns([4,1]); c.write(f'{q["name"]}｜{log["xp"] if log else q["xp"]} XP')
        if b.button('取消' if log else '達成',key='quest'+q['id']):
            if log: remove('quest_logs',log['id'])
            else: put('quest_logs',dict(id=uid(),quest=q['id'],date=day,xp=q['xp']))
with tabs[4]:
    r=choose('jobs','ジョブ編集')
    with st.form('job'):
        n=st.text_input('ジョブ名',r.get('name','')); ids=sel('必要スキル',r.get('skills',[]),'jobskills')
        if st.form_submit_button('保存') and n.strip() and ids: put('jobs',dict(id=r.get('id',uid()),name=n,skills=ids))
    delete('jobs',r)
    for j in d['jobs']:
        st.subheader(j['name']); st.progress(sum(progress(S[i]) for i in j['skills'])/len(j['skills']),text='総合到達度')
        for i in j['skills']: st.progress(progress(S[i]),text=names(i))
with tabs[5]:
    if S:
        r=choose('roadmaps','ロードマップ編集')
        with st.form('roadmap'):
            n=st.text_input('目標名',r.get('name','')); i=st.selectbox('目標スキル',list(S),index=list(S).index(r.get('skill',next(iter(S)))),format_func=names); deadline=st.date_input('期限',date.fromisoformat(r.get('deadline',str(date.today())))); plan=st.text_area('教材・実践課題',r.get('plan',''))
            if st.form_submit_button('保存') and n.strip(): put('roadmaps',dict(id=r.get('id',uid()),name=n,skill=i,deadline=str(deadline),plan=plan))
        delete('roadmaps',r)
        g=graph(d)
        for r in d['roadmaps']:
            st.subheader(r['name']); st.caption(r['deadline']); st.write(r['plan']); ids=nx.ancestors(g,r['skill'])|{r['skill']}
            for i in nx.topological_sort(g):
                if i in ids: st.progress(progress(S[i]),text=f'{names(i)}｜{state(i)}')
with tabs[6]:
    r=choose('skill_fusions','融合アイデア編集')
    with st.form('fusion'):
        n=st.text_input('アイデア名',r.get('name','')); ids=sel('組み合わせるスキル',r.get('skills',[]),'fusionids'); value=st.text_area('生み出す価値',r.get('value',''))
        if st.form_submit_button('保存'):
            if n.strip() and len(ids)>=2: put('skill_fusions',dict(id=r.get('id',uid()),name=n,skills=ids,value=value))
            else: st.error('名前と2つ以上のスキルが必要です')
    delete('skill_fusions',r)
    for r in d['skill_fusions']: st.subheader(r['name']); st.write(' × '.join(map(names,r['skills']))); st.write(r['value'])
with tabs[7]:
    if S:
        df=pd.DataFrame([dict(category=s['category'],total=1,learned=int(mastered(s))) for s in S.values()]); st.bar_chart(df.groupby('category').sum())
    if d['learning_logs']:
        df=pd.DataFrame(d['learning_logs']); df['month']=df.date.str[:7]; st.bar_chart(df.groupby('month').minutes.sum()/60)
    logs=[r for k in ['learning_logs','quest_logs','skill_reviews'] for r in d[k]]
    if logs: st.line_chart(pd.DataFrame(logs).groupby('date').xp.sum().sort_index().cumsum())
    st.subheader('習熟度履歴'); table([{**r,'skill':names(r['skill'])} for r in d['skill_reviews']])
    st.download_button('JSONバックアップ',json.dumps(d,ensure_ascii=False,indent=2),'skills.json')
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        for k in TABLES: z.writestr(k+'.csv',pd.DataFrame(d[k]).to_csv(index=False).encode('utf-8-sig'))
    st.download_button('CSV一括出力',buf.getvalue(),'skills_csv.zip')
    md='# スキルシート\n\n'+'\n'.join(f'- {s["name"]}: Lv.{s["level"]}/{s["target"]} — {s["criteria"]}' for s in S.values()); st.download_button('Markdownスキルシート',md,'skills.md')
    f=st.file_uploader('JSON復元',type='json'); confirm=st.checkbox('現在のデータを置き換えることに同意')
    if st.button('復元',disabled=not(f and confirm)):
        try: commit(validate(json.loads(f.getvalue())))
        except Exception as e: st.error(str(e))
