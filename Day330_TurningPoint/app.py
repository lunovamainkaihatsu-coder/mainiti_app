import json, uuid, os, io, zipfile
from pathlib import Path
from datetime import date
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title='人生の転換点をつくる', page_icon='🌌', layout='wide')
PATH=Path(__file__).parent/'data'/'turning_points.json'
CATS=['仕事','事業','経済','技術','身体','精神','人間関係','経験']
STATUS=['アイデア','準備中','挑戦中','検証中','完了','保留','中止・方向転換']
FACTORS=['期待できる変化','新しい可能性','自分の関心','実行可能性','リスクへの対応']
# Field definitions: label, type, default/options
SCHEMAS={
'visions':{'title':('タイトル','text',''),'category':('分野','select',CATS),'current':('現状','area',''),'reason':('変えたい理由','area',''),'ideal':('理想の状態','area',''),'importance':('重要度','rating',3),'satisfaction':('満足度','rating',3)},
'ideas':{'title':('挑戦名','text',''),'vision_id':('関連する未来','ref','visions'),'category':('分野','select',CATS),'change':('期待する変化','area',''),'preparation':('準備','area',''),'cost':('費用（円）','number',0),'hours':('所要時間（時間）','number',0),'risk':('リスク・対策','area',''),'status':('状態','select',STATUS),**{f: (f,'rating',3) for f in FACTORS}},
'experiments':{'title':('実験名','text',''),'idea_id':('関連アイデア','ref','ideas'),'hypothesis':('仮説','area',''),'minimum':('最小限の挑戦','area',''),'start':('開始日','date',''),'end':('終了予定日','date',''),'budget':('予算上限（円）','number',0),'success':('達成条件','area',''),'stop':('中止条件','area','')},
 'tasks':{'title':('タスク','text',''),'experiment_id':('関連実験','ref','experiments'),'due':('期限','date',''),'done':('完了','bool',False)},
 'action_logs':{'title':('行動名','text',''),'idea_id':('関連アイデア','ref','ideas'),'date':('実行日','date',''),'details':('行動・気づき','area',''),'cost':('実費（円）','number',0),'hours':('実時間（時間）','number',0)},
 'outcomes':{'title':('変化のタイトル','text',''),'idea_id':('関連アイデア','ref','ideas'),'date':('振り返り日','date',''),'before':('挑戦前','area',''),'after':('挑戦後','area',''),'result':('成果','area',''),'opportunity':('新しい可能性','area',''),'unexpected':('予想外の変化','area',''),'lesson':('学んだこと','area',''),'next':('次の挑戦','area',''),'type':('変化の種類','select',['新しい知識','新しい能力','新しい機会','新しい人脈','価値観の変化','その他']),'turning':('転換点だと感じる','bool',False)} }
LABELS=dict(zip(SCHEMAS,['変えたい未来','アイデア','実験','タスク','行動ログ','振り返り']))
def empty(): return {**{k:[] for k in SCHEMAS},'settings':{}}
def validate(d):
    if not isinstance(d,dict) or set(d)!=set(empty()) or not isinstance(d['settings'],dict): raise ValueError('データ構造が不正です')
    ids=set()
    for k,schema in SCHEMAS.items():
        if not isinstance(d[k],list): raise ValueError(k)
        for r in d[k]:
            if not isinstance(r,dict) or not isinstance(r.get('id'),str) or r['id'] in ids: raise ValueError('IDが不正です')
            ids.add(r['id']); date.fromisoformat(r['created'])
            for f,(_,t,o) in schema.items():
                v=r[f]
                if t in ('text','area','ref','date','select') and not isinstance(v,str): raise ValueError(f)
                if t=='date': date.fromisoformat(v)
                if t=='select' and v not in o: raise ValueError(f)
                if t=='rating' and (type(v)!=int or not 1<=v<=5): raise ValueError(f)
                if t=='number' and (type(v)!=int or v<0): raise ValueError(f)
                if t=='bool' and type(v)!=bool: raise ValueError(f)
            if not r['title'].strip(): raise ValueError('タイトル必須')
            if k=='experiments' and r['start']>r['end']: raise ValueError('実験期間が不正です')
    for k,schema in SCHEMAS.items():
        for r in d[k]:
            for f,(_,t,o) in schema.items():
                if t=='ref' and r[f] not in ['']+[x['id'] for x in d[o]]: raise ValueError('関連IDが不正です')
    return d
def save(d):
    validate(d); PATH.parent.mkdir(parents=True,exist_ok=True)
    tmp=PATH.with_suffix('.tmp'); tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8'); os.replace(tmp,PATH)
try: D=validate(json.loads(PATH.read_text(encoding='utf-8'))) if PATH.exists() else empty()
except Exception as e: st.error(f'保存データを読み込めません: {e}'); st.stop()
def score(r): return sum(r[f] for f in FACTORS)*4
def name(k,i): return next((r['title'] for r in D[k] if r['id']==i),'未設定')
def editor(k,prefix):
    schema=SCHEMAS[k]; rows=D[k]; options=['']+[r['id'] for r in rows]
    selected=st.selectbox('編集する記録（新規登録も可）',options,format_func=lambda x:name(k,x) if x else '新規登録',key=prefix+'pick')
    old=next((r for r in rows if r['id']==selected),{})
    with st.form(prefix+selected+'form'):
        r={}
        for f,(label,t,o) in schema.items():
            v=old.get(f,o); key=prefix+selected+f
            if t=='text': r[f]=st.text_input(label,v,key=key)
            elif t=='area': r[f]=st.text_area(label,v,key=key)
            elif t=='select': r[f]=st.selectbox(label,o,index=o.index(v) if v in o else 0,key=key)
            elif t=='rating': r[f]=st.slider(label,1,5,v,key=key)
            elif t=='number': r[f]=st.number_input(label,min_value=0,value=v,step=1,key=key)
            elif t=='bool': r[f]=st.checkbox(label,v,key=key)
            elif t=='date': r[f]=st.date_input(label,date.fromisoformat(v) if v else date.today(),key=key).isoformat()
            elif t=='ref':
                opts=['']+[x['id'] for x in D[o]]; r[f]=st.selectbox(label,opts,index=opts.index(v) if v in opts else 0,format_func=lambda x:name(o,x),key=key)
        if st.form_submit_button('保存'):
            r.update(id=selected or str(uuid.uuid4()),created=old.get('created',date.today().isoformat()))
            D[k]=[x for x in rows if x['id']!=selected]+[r]
            try: save(D); st.rerun()
            except ValueError as e: st.error(str(e))
    if selected and st.checkbox('削除を確認',key=prefix+'confirm') and st.button('削除',key=prefix+'delete'):
        D[k]=[x for x in rows if x['id']!=selected]
        for other,fields in SCHEMAS.items():
            for f,(_,t,o) in fields.items():
                if t=='ref' and o==k:
                    for x in D[other]:
                        if x[f]==selected: x[f]=''
        save(D); st.rerun()
def table(k):
    if D[k]:
        rows=[]
        for r in D[k]:
            rows.append({label:name(o,r[f]) if t=='ref' else r[f] for f,(label,t,o) in SCHEMAS[k].items()})
        st.dataframe(pd.DataFrame(rows),hide_index=True,use_container_width=True)
    else: st.info('まだ記録がありません。')
def progress(i):
    ex={x['id'] for x in D['experiments'] if x['idea_id']==i}; ts=[x for x in D['tasks'] if x['experiment_id'] in ex]; return sum(x['done'] for x in ts)/len(ts) if ts else 0
st.title('🌌 人生の転換点をつくる'); st.caption('DAY 330 / 365 — 未来への扉は、自分で開く。')
tabs=st.tabs(['🏠 ホーム','🧭 変えたい未来','💡 アイデア研究所','🔮 ポテンシャル分析','🔬 実験計画','⚔️ 挑戦管理','🌌 転換点タイムライン','📊 分析・管理'])
with tabs[0]:
    for c,(label,v) in zip(st.columns(4),[('候補',len(D['ideas'])),('挑戦中',sum(x['status']=='挑戦中' for x in D['ideas'])),('実行した挑戦',len({x['idea_id'] for x in D['action_logs'] if x['idea_id']})),('実感した転換点',len({x['idea_id'] or x['id'] for x in D['outcomes'] if x['turning']}))]): c.metric(label,v)
    for r in D['ideas']:
        if r['status'] in ['準備中','挑戦中','検証中']: st.progress(progress(r['id']),text=r['title']+' — '+r['status'])
    st.info('小さく試し、結果から学ぼう。休止や方向転換も大切な判断です。')
with tabs[1]: editor('visions','v'); table('visions')
with tabs[2]: editor('ideas','i'); table('ideas')
with tabs[3]:
    st.caption('自己評価の合計÷25×100。成功確率ではありません。評価はアイデア研究所で変更できます。')
    if D['ideas']:
        df=pd.DataFrame([{'挑戦':r['title'],'スコア':score(r),'費用':r['cost'],'リスク':r['risk'],'判断':'優先検討' if score(r)>=80 else '小さく試す' if score(r)>=60 else '準備を見直す'} for r in D['ideas']]).sort_values('スコア',ascending=False)
        st.plotly_chart(px.bar(df,x='挑戦',y='スコア',range_y=[0,100]),use_container_width=True); st.dataframe(df,hide_index=True)
    else: st.info('アイデアを登録してください。')
with tabs[4]: editor('experiments','e'); table('experiments')
with tabs[5]:
    st.subheader('タスク'); editor('tasks','t'); table('tasks')
    for r in D['tasks']:
        if st.checkbox(r['title'],value=r['done'],key='quick'+r['id'])!=r['done']:
            r['done']=not r['done']; save(D); st.rerun()
    st.subheader('行動ログ'); editor('action_logs','a'); table('action_logs')
    st.caption('挑戦の状態はアイデア研究所で更新できます。')
with tabs[6]:
    editor('outcomes','o'); q=st.text_input('タイムライン検索'); only=st.checkbox('転換点のみ')
    for r in sorted(D['outcomes'],key=lambda x:x['date'],reverse=True):
        if (only and not r['turning']) or q.casefold() not in str(r).casefold(): continue
        with st.expander(r['date']+' | '+('🚪 ' if r['turning'] else '')+r['title']):
            for f,(label,t,o) in SCHEMAS['outcomes'].items(): st.write(label+':',name(o,r[f]) if t=='ref' else r[f])
with tabs[7]:
    if D['ideas']:
        df=pd.DataFrame(D['ideas']); st.plotly_chart(px.bar(df.groupby('category').size().reset_index(name='件数'),x='category',y='件数',title='分野別候補数'),use_container_width=True)
    if D['action_logs']:
        df=pd.DataFrame(D['action_logs']); df=df[df.idea_id!=''].sort_values('date').drop_duplicates('idea_id'); counts=df.groupby('date').size().cumsum().reset_index(name='累計'); st.plotly_chart(px.line(counts,x='date',y='累計',title='累計実行挑戦数'),use_container_width=True)
    if D['outcomes']:
        df=pd.DataFrame(D['outcomes']); st.plotly_chart(px.pie(df,names='type',title='変化の種類'),use_container_width=True)
    st.download_button('JSONバックアップ',json.dumps(D,ensure_ascii=False,indent=2),'turning_points.json','application/json')
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        for k in SCHEMAS: z.writestr(k+'.csv',pd.DataFrame(D[k],columns=['id','created',*SCHEMAS[k]]).to_csv(index=False).encode('utf-8-sig'))
    st.download_button('CSV一括出力',buf.getvalue(),'records.zip','application/zip')
    upload=st.file_uploader('JSON復元',type=['json']); confirm=st.checkbox('現在のデータを上書きすることを確認')
    if st.button('復元',disabled=not(upload and confirm)):
        try: save(validate(json.loads(upload.getvalue()))); st.rerun()
        except Exception as e: st.error(f'復元失敗: {e}')
