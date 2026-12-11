import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import json, uuid, io, zipfile, os
from pathlib import Path
from datetime import date

st.set_page_config(page_title='運を育てる研究所', page_icon='🍀', layout='wide')
CATS=['金運','仕事運','事業運','対人運','健康運','チャンス運','成長運','充実感']
KEYS=['assessments','lucky_events','quests','quest_logs','research','knowledge']
PATH=Path(__file__).parent/'data'/'luck.json'
TODAY=date.today().isoformat()
DEFAULTS=[('新しい知識を一つ身につける',10),('誰かに感謝を伝える',10),('新しいチャンスにつながる行動をする',20),('身の回りを整理する',10),('身体を大切にする',15),('今日あった良いことを記録する',10),('未来のために小さな挑戦をする',25)]
RANKS=[(1,'幸運の種'),(5,'幸運の探求者'),(10,'チャンスの発見者'),(20,'幸運の開拓者'),(30,'可能性の創造者'),(50,'強運の研究者'),(100,'運命の創造者')]
def uid(): return uuid.uuid4().hex
def initial():
    d={k:[] for k in KEYS}; d['settings']={}; d['quests']=[dict(id=uid(),title=t,xp=x,active=True) for t,x in DEFAULTS]; return d

def validate(d):
    assert isinstance(d,dict) and isinstance(d.get('settings'),dict)
    for k in KEYS:
        assert isinstance(d.get(k),list)
        assert all(isinstance(r,dict) and isinstance(r.get('id'),str) for r in d[k])
        assert len({r['id'] for r in d[k]})==len(d[k])
    for k in ['assessments','lucky_events','quest_logs']:
        for r in d[k]: date.fromisoformat(r['date'])
    for r in d['assessments']:
        assert set(r['scores'])==set(CATS) and all(type(v)==int and 0<=v<=100 for v in r['scores'].values())
    for r in d['lucky_events']: assert r['category'] in CATS and isinstance(r['title'],str) and 1<=r['rating']<=5
    for r in d['quests']: assert isinstance(r['title'],str) and type(r['xp'])==int and 1<=r['xp']<=1000 and type(r['active'])==bool
    ids={r['id'] for r in d['quests']}; pairs=set()
    for r in d['quest_logs']:
        pair=(r['quest_id'],r['date']); assert pair not in pairs and pair[0] in ids and type(r['xp'])==int and 1<=r['xp']<=1000; pairs.add(pair)
    for k in ['research','knowledge']:
        for r in d[k]: assert isinstance(r['title'],str)
    return d

def save(d):
    validate(d); PATH.parent.mkdir(parents=True,exist_ok=True); tmp=PATH.with_suffix('.tmp'); tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8'); os.replace(tmp,PATH)
try:
    d=validate(json.loads(PATH.read_text(encoding='utf-8'))) if PATH.exists() else initial()
    if not PATH.exists(): save(d)
except Exception as e:
    st.error(f'データを読み込めません。元ファイルを保持しました: {e}'); st.stop()
def commit(): save(d); st.rerun()
def score(r): return sum(r['scores'].values())/8

def editor(key,fields):
    rows=d[key]; q=st.text_input('検索',key=key+'search'); visible=[r for r in rows if q.lower() in json.dumps(r,ensure_ascii=False).lower()]
    options=['']+[r['id'] for r in visible]; lookup={r['id']:r for r in rows}
    chosen=st.selectbox('新規登録 / 編集',options,format_func=lambda x:lookup[x].get('title',lookup[x].get('date',x)) if x else '新規登録',key=key+'select'); old=lookup.get(chosen,{})
    with st.form(key+'form'+chosen):
        values={}
        for name,label,kind,default in fields:
            v=old.get(name,default)
            if kind=='text': values[name]=st.text_input(label,str(v))
            elif kind=='area': values[name]=st.text_area(label,str(v))
            elif kind=='date': values[name]=st.date_input(label,date.fromisoformat(v)).isoformat()
            elif kind=='bool': values[name]=st.checkbox(label,bool(v))
            elif kind=='rating': values[name]=st.slider(label,1,5,int(v))
            elif kind=='xp': values[name]=st.number_input(label,1,1000,int(v))
            elif kind=='multi':
                opts={r['id']:r['title'] for r in d['lucky_events']}; values[name]=st.multiselect(label,list(opts),default=[x for x in v if x in opts],format_func=lambda x:opts[x])
            else: values[name]=st.selectbox(label,kind,index=kind.index(v) if v in kind else 0)
        submitted=st.form_submit_button('保存')
    if submitted:
        if not values.get('title','').strip(): st.warning('名称を入力してください')
        elif key=='research' and values['start']>values['end']: st.warning('終了日は開始日以降にしてください')
        else:
            record=dict(old,**values,id=chosen or uid()); rows[:]=[r for r in rows if r['id']!=chosen]+[record]; commit()
    if chosen:
        confirm=st.checkbox('削除を確認',key=key+'confirm'+chosen)
        if st.button('削除',key=key+'delete'+chosen,disabled=not confirm):
            if key=='quests' and any(r['quest_id']==chosen for r in d['quest_logs']): st.warning('達成履歴があるため削除できません。無効化してください。')
            else:
                rows[:]=[r for r in rows if r['id']!=chosen]
                if key=='lucky_events':
                    for r in d['research']: r['events']=[x for x in r.get('events',[]) if x!=chosen]
                commit()
    if visible: st.dataframe(pd.DataFrame(visible).drop(columns=['id']),hide_index=True,use_container_width=True)
    else: st.info('記録はありません。')

st.title('🍀 運を育てる研究所')
st.caption('運勢は本人の実感、XPは行動のゲーム内指標です。未来予測や実際の運気の測定ではありません。')
tabs=st.tabs(['🏠 ホーム','🔮 運勢ステータス','💎 幸運コレクション','⚔️ 開運クエスト','👑 レベル・称号','🔬 幸運法則研究所','📚 開運知識図鑑','📊 分析・管理'])
ass=sorted(d['assessments'],key=lambda r:r['date']); logs=d['quest_logs']; xp=sum(r['xp'] for r in logs); level=xp//100+1; rank=[n for l,n in RANKS if l<=level][-1]
active=[r for r in d['quests'] if r['active']]
with tabs[0]:
    cols=st.columns(4); cols[0].metric('最新自己評価',f'{score(ass[-1]):.1f}' if ass else '未評価'); cols[1].metric('レベル',level); cols[2].metric('累計XP',xp); cols[3].metric('今月の幸運',sum(r['date'][:7]==TODAY[:7] for r in d['lucky_events']))
    st.subheader(rank); st.progress((xp%100)/100); st.write('今日の達成',sum(any(l['quest_id']==q['id'] and l['date']==TODAY for l in logs) for q in active),'/',len(active)); st.info('今日のヒント：小さな良い出来事や、新しい機会に目を向けてみよう。')
    for r in sorted(d['lucky_events'],key=lambda r:r['date'],reverse=True)[:5]: st.write(r['date'],r['title'])
with tabs[1]:
    selected=st.selectbox('評価を選択',['']+[r['id'] for r in ass],format_func=lambda x:next((r['date'] for r in ass if r['id']==x),'新規評価')); old=next((r for r in ass if r['id']==selected),{})
    with st.form('assessment'+selected):
        day=st.date_input('評価日',date.fromisoformat(old.get('date',TODAY))).isoformat(); scores={c:st.slider(c,0,100,old.get('scores',{}).get(c,50),key='score'+c+selected) for c in CATS}; reason=st.text_area('評価理由',old.get('reason','')); submit=st.form_submit_button('評価を保存')
    if submit:
        d['assessments']=[r for r in ass if r['id']!=selected]+[dict(id=selected or uid(),date=day,scores=scores,reason=reason)]; commit()
    if selected and st.button('選択した評価を削除'):
        d['assessments']=[r for r in ass if r['id']!=selected]; commit()
    fig=go.Figure()
    for r in ass[-2:]: fig.add_trace(go.Scatterpolar(r=[r['scores'][c] for c in CATS+[CATS[0]]],theta=CATS+[CATS[0]],fill='toself',name=r['date']))
    if ass:
        fig.update_layout(polar=dict(radialaxis=dict(range=[0,100]))); st.plotly_chart(fig,use_container_width=True); st.dataframe(pd.DataFrame([dict(日付=r['date'],総合=score(r),理由=r.get('reason',''),**r['scores']) for r in ass]))
with tabs[2]: editor('lucky_events',[('title','出来事','text',''),('date','発生日','date',TODAY),('category','分類',CATS,CATS[0]),('rating','幸運の実感','rating',3),('trigger','きっかけ','area',''),('action','自分の行動','area',''),('gratitude','感謝したいこと','area','')])
with tabs[3]:
    day=st.date_input('達成日',date.today(),max_value=date.today()).isoformat()
    for q in d['quests']:
        existing=next((r for r in logs if r['quest_id']==q['id'] and r['date']==day),None)
        if not q['active'] and not existing: continue
        checked=st.checkbox(f"{q['title']} (+{existing['xp'] if existing else q['xp']} XP)",value=bool(existing),key=q['id']+day)
        if checked!=bool(existing):
            if checked: logs.append(dict(id=uid(),quest_id=q['id'],date=day,xp=q['xp']))
            else: logs.remove(existing)
            commit()
    st.metric('選択日のXP',sum(r['xp'] for r in logs if r['date']==day))
    st.subheader('クエスト設定'); editor('quests',[('title','名称','text',''),('xp','経験値','xp',10),('active','有効','bool',True)])
with tabs[4]:
    st.metric('LEVEL',level); st.header(rank); st.progress((xp%100)/100); st.write(f'次のレベルまで {100-xp%100} XP')
    for l,n in RANKS: st.write(('🏆' if level>=l else '🔒')+f' Lv.{l} — {n}')
with tabs[5]: editor('research',[('title','研究テーマ','text',''),('hypothesis','仮説','area',''),('start','開始日','date',TODAY),('end','終了日','date',TODAY),('action','実践行動','area',''),('result','観察結果','area',''),('events','関連する幸運','multi',[]),('reflection','考察・次の行動','area','')]); st.caption('関連性だけでは因果関係を証明できません。')
with tabs[6]: editor('knowledge',[('title','知識の名称','text',''),('source','出典','text',''),('kind','種類',['科学的知見','経験則','占い','文化的習慣','個人的な考え方'],'経験則'),('content','内容','area',''),('interpretation','自分の解釈','area',''),('practice','実践方法','area',''),('reflection','実践後の感想','area',''),('favorite','お気に入り','bool',False)])
with tabs[7]:
    if ass: st.plotly_chart(px.line(pd.DataFrame([dict(日付=r['date'],スコア=score(r)) for r in ass]),x='日付',y='スコア',markers=True,range_y=[0,100]),use_container_width=True)
    if d['lucky_events']:
        df=pd.DataFrame(d['lucky_events']); st.bar_chart(df['category'].value_counts().reindex(CATS,fill_value=0)); st.bar_chart(pd.to_datetime(df['date']).dt.day_name().value_counts()); st.dataframe(df.groupby(df['date'].str[:7]).size().rename('月間幸運数'))
    if logs:
        daily=pd.DataFrame(logs).groupby('date')['xp'].sum().sort_index(); st.line_chart(daily.cumsum()); st.dataframe(pd.DataFrame(logs).groupby('quest_id').size().rename('達成回数').rename(index={q['id']:q['title'] for q in d['quests']}))
    st.caption('過去の有効クエスト数は保存していないため、過去の達成率は算出しません。')
    st.download_button('JSONバックアップ',json.dumps(d,ensure_ascii=False,indent=2),'luck_backup.json','application/json')
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        for k in KEYS: z.writestr(k+'.csv',pd.DataFrame(d[k]).to_csv(index=False).encode('utf-8-sig'))
    st.download_button('CSV一括出力',buf.getvalue(),'luck_csv.zip','application/zip')
    report=f'# 開運レポート\n\n日付: {TODAY}\n\nレベル: {level} ({rank})\n\n累計XP: {xp}\n\n最新自己評価: {score(ass[-1]) if ass else "未評価"}\n\n## 幸運記録\n'+ '\n'.join(f"- {r['date']} {r['title']}" for r in d['lucky_events'])+'\n\n## 研究\n'+'\n'.join(f"- {r['title']}: {r.get('reflection','')}" for r in d['research'])
    st.download_button('Markdownレポート',report,'luck_report.md','text/markdown')
    uploaded=st.file_uploader('JSON復元',type=['json']); confirm=st.checkbox('現在のデータを置き換えることを確認')
    if st.button('復元',disabled=not(uploaded and confirm)):
        try: restored=validate(json.loads(uploaded.getvalue())); save(restored)
        except Exception as e: st.error(f'復元できません: {e}')
        else: st.rerun()
