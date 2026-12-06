import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from pathlib import Path
from datetime import date, timedelta
import json, uuid, zipfile, io

st.set_page_config(page_title='理想の自分なら、どうする？', page_icon='👑', layout='wide')
PATH=Path(__file__).parent/'data'/'ideal.json'
AREAS=['仕事','事業','身体','知性','精神','人間関係','経済','暮らし']
KEYS=['principles','consultations','assessments','habits','habit_logs','actions','milestones']
def empty(): return {'profile':{}, **{k:[] for k in KEYS}}
def save():
    PATH.parent.mkdir(exist_ok=True)
    tmp=PATH.with_suffix('.tmp'); tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8'); tmp.replace(PATH)
def add(k,**values):
    d[k].append({'id':uuid.uuid4().hex,**values}); save()
def validate(x):
    if not isinstance(x,dict) or not isinstance(x.get('profile'),dict): raise ValueError('形式が違います')
    for k in KEYS:
        if not isinstance(x.get(k),list) or any(not isinstance(r,dict) or not isinstance(r.get('id'),str) for r in x[k]): raise ValueError(k+' の形式が違います')
    return x
try: d=validate(json.loads(PATH.read_text(encoding='utf-8'))) if PATH.exists() else empty()
except Exception as e: st.error(f'保存データを読み込めません: {e}'); st.stop()
today=date.today()
def table(rows):
    if rows: st.dataframe(pd.DataFrame(rows).drop(columns=['id'],errors='ignore'),use_container_width=True,hide_index=True)
    else: st.info('まだ記録がありません。')
def score(r):
    return 100*sum(min(r['current'][a]/r['target'][a],1)*r['weight'][a] for a in AREAS)/sum(r['weight'].values())
def due(h,day): return day.isoformat()>=h['start'] and day.weekday() in h['days']
def rate(h,start,end):
    days=[start+timedelta(days=i) for i in range((end-start).days+1)]
    eligible={x.isoformat() for x in days if due(h,x)}
    done={r['date'] for r in d['habit_logs'] if r['habit_id']==h['id'] and r['done']}
    return len(eligible & done),len(eligible)
st.title('👑 理想の自分なら、どうする？')
st.caption('Day328 · 憧れの自分を、今日から生きる。')
tabs=st.tabs(['🏠 ホーム','👑 理想の自分','🪞 相談室','📊 ギャップ分析','🔥 理想の習慣','⚖️ 行動記録','🌌 ロードマップ','📈 分析・管理'])
with tabs[0]:
    p=d['profile']; st.header(p.get('name') or '未来の自分を描こう'); st.write(p.get('vision','理想の自分タブから始めよう。')); st.info(p.get('message') or '小さな一歩も大切に。')
    c=st.columns(4); c[0].metric('相談記録',len(d['consultations'])); c[1].metric('行動原則',len(d['principles'])); c[2].metric('達成目標',sum(r['progress']==100 for r in d['milestones'])); c[3].metric('最新自己評価',f"{score(d['assessments'][-1]):.1f}%" if d['assessments'] else '未評価')
    st.subheader('今日の習慣'); table([{'習慣':h['name'],'完了':any(r['habit_id']==h['id'] and r['date']==today.isoformat() and r['done'] for r in d['habit_logs'])} for h in d['habits'] if due(h,today)])
with tabs[1]:
    with st.form('profile'):
        p=d['profile']; name=st.text_input('理想の人物像',p.get('name','')); vision=st.text_area('ビジョン',p.get('vision','')); values=st.text_area('価値観・座右の銘',p.get('values','')); message=st.text_area('未来の自分からのメッセージ',p.get('message','')); target=st.date_input('目標日',date.fromisoformat(p.get('target',(today+timedelta(days=365)).isoformat())))
        if st.form_submit_button('プロフィール保存'): d['profile']=dict(name=name,vision=vision,values=values,message=message,target=target.isoformat()); save(); st.rerun()
    with st.form('principle'):
        rule=st.text_input('行動原則'); area=st.selectbox('分野',AREAS)
        if st.form_submit_button('原則追加') and rule.strip(): add('principles',rule=rule,area=area); st.rerun()
    table(d['principles'])
with tabs[2]:
    st.caption('AIの自動回答ではなく、自分で考える相談室です。')
    with st.form('consult'):
        situation=st.text_area('迷っていること'); feeling=st.text_area('現在の気持ち'); ideal=st.text_area('理想の自分ならどうする？'); action=st.text_area('選ぶ行動')
        if st.form_submit_button('相談を保存') and situation.strip(): add('consultations',date=today.isoformat(),situation=situation,feeling=feeling,ideal=ideal,action=action); st.rerun()
    table(d['consultations'])
with tabs[3]:
    st.caption('自己評価は人間としての価値を測るものではありません。')
    last=d['assessments'][-1] if d['assessments'] else {}
    with st.form('assessment'):
        day=st.date_input('評価日',today); current={}; target={}; weight={}
        for a in AREAS:
            c=st.columns(3); current[a]=c[0].slider(a+' 現在',0,10,last.get('current',{}).get(a,5)); target[a]=c[1].slider(a+' 理想',1,10,last.get('target',{}).get(a,10)); weight[a]=c[2].slider(a+' 重要度',1,5,last.get('weight',{}).get(a,3))
        if st.form_submit_button('評価保存'): add('assessments',date=day.isoformat(),current=current,target=target,weight=weight); st.rerun()
    if last:
        fig=go.Figure()
        for k,n in [('current','現在'),('target','理想')]:
            vals=[last[k][a] for a in AREAS]; fig.add_trace(go.Scatterpolar(r=vals+vals[:1],theta=AREAS+AREAS[:1],fill='toself',name=n))
        fig.update_layout(polar=dict(radialaxis=dict(range=[0,10]))); st.plotly_chart(fig,use_container_width=True); st.metric('加重達成度',f'{score(last):.1f}%'); table([{'分野':a,'不足':max(0,last['target'][a]-last['current'][a]),'優先度':max(0,last['target'][a]-last['current'][a])*last['weight'][a]} for a in AREAS])
with tabs[4]:
    with st.form('habit'):
        name=st.text_input('習慣名'); area=st.selectbox('分野',AREAS); freq=st.selectbox('頻度',['毎日','曜日指定','週1回（曜日指定）']); days=st.multiselect('実行曜日（0=月曜、6=日曜）',list(range(7)),default=[0]); start=st.date_input('開始日',today)
        if st.form_submit_button('習慣追加'):
            if name.strip() and (freq=='毎日' or days) and (freq!='週1回（曜日指定）' or len(days)==1): add('habits',name=name,area=area,days=list(range(7)) if freq=='毎日' else days,start=start.isoformat()); st.rerun()
            else: st.warning('名前と頻度に合う曜日を入力してください。')
    day=st.date_input('実行記録日',today,max_value=today,key='habit_day')
    with st.form('habit_check'):
        checks={}
        for h in d['habits']:
            if due(h,day): checks[h['id']]=st.checkbox(h['name'],value=any(r['habit_id']==h['id'] and r['date']==day.isoformat() and r['done'] for r in d['habit_logs']),key='check'+h['id']+day.isoformat())
        if st.form_submit_button('実行記録保存'):
            d['habit_logs']=[r for r in d['habit_logs'] if not(r['date']==day.isoformat() and r['habit_id'] in checks)]
            for hid,done in checks.items(): d['habit_logs'].append(dict(id=uuid.uuid4().hex,habit_id=hid,date=day.isoformat(),done=done))
            save(); st.rerun()
    table([{'習慣':h['name'],'分野':h['area'],'直近30日達成率':f'{a/b:.0%}' if b else '対象なし'} for h in d['habits'] for a,b in [rate(h,today-timedelta(days=29),today)]])
with tabs[5]:
    with st.form('action'):
        day=st.date_input('日付',today); area=st.selectbox('分野',AREAS); situation=st.text_area('場面'); ideal=st.text_area('理想の行動'); actual=st.text_area('実際の行動'); alignment=st.slider('一致度',1,5,3); note=st.text_area('学び・次の一歩')
        if st.form_submit_button('行動保存') and situation.strip(): add('actions',date=day.isoformat(),area=area,situation=situation,ideal=ideal,actual=actual,alignment=alignment,note=note); st.rerun()
    table(d['actions'])
with tabs[6]:
    with st.form('milestone'):
        name=st.text_input('目標'); area=st.selectbox('分野',AREAS); deadline=st.date_input('期限',today+timedelta(days=30)); plan=st.text_area('具体的な行動'); condition=st.text_area('達成条件')
        if st.form_submit_button('目標追加') and name.strip(): add('milestones',name=name,area=area,deadline=deadline.isoformat(),plan=plan,condition=condition,progress=0); st.rerun()
    for r in sorted(d['milestones'],key=lambda r:r['deadline']):
        with st.expander(r['name']+' / '+r['deadline']):
            st.write(r['plan']); st.caption(r['condition']); st.progress(r['progress']/100); v=st.slider('進捗率',0,100,r['progress'],key='p'+r['id'])
            if st.button('進捗更新',key='m'+r['id']): r['progress']=v; save(); st.rerun()
with tabs[7]:
    if d['assessments']:
        df=pd.DataFrame([{'日付':r['date'],'達成度':score(r)} for r in d['assessments']]); st.line_chart(df.groupby('日付')['達成度'].last())
    period=st.radio('集計期間',['直近7日','直近30日'],horizontal=True); start=today-timedelta(days=6 if period=='直近7日' else 29)
    rows=[r for r in d['actions'] if start.isoformat()<=r['date']<=today.isoformat()]
    if rows: st.metric('平均行動一致度',f"{sum(r['alignment'] for r in rows)/len(rows):.2f}/5"); st.bar_chart(pd.DataFrame(rows).groupby('area')['alignment'].mean())
    stats=[]
    for a in AREAS:
        pairs=[rate(h,start,today) for h in d['habits'] if h['area']==a]; n=sum(x[1] for x in pairs)
        if n: stats.append({'分野':a,'達成率':100*sum(x[0] for x in pairs)/n})
    if stats: st.bar_chart(pd.DataFrame(stats).set_index('分野'))
    st.subheader('記録管理'); k=st.selectbox('データ種類',KEYS); table(d[k])
    if d[k]:
        ids={r['id']:r for r in d[k]}; rid=st.selectbox('対象記録',list(ids),format_func=lambda i:str(next((ids[i][f] for f in ['name','rule','situation','date'] if f in ids[i]),i))+' / '+i[:6]); r=ids[rid]
        with st.form('edit'+rid):
            edited={}
            for field,value in r.items():
                if field=='id' or isinstance(value,(dict,list,bool)) or field=='habit_id': continue
                edited[field]=st.number_input(field,value=value,step=1) if isinstance(value,int) else st.text_area(field,str(value))
            if st.form_submit_button('編集保存'):
                candidate={**r,**edited}
                try:
                    for f in ['date','deadline','start']:
                        if f in candidate: date.fromisoformat(candidate[f])
                    if 'alignment' in candidate and not 1<=candidate['alignment']<=5: raise ValueError('一致度は1〜5')
                    if 'progress' in candidate and not 0<=candidate['progress']<=100: raise ValueError('進捗は0〜100')
                    if 'area' in candidate and candidate['area'] not in AREAS: raise ValueError('分野が不正です')
                    r.update(edited); save(); st.rerun()
                except ValueError as e: st.error(str(e))
        if st.checkbox('削除を確認',key='delconfirm'+rid) and st.button('削除',key='del'+rid):
            d[k]=[x for x in d[k] if x['id']!=rid]
            if k=='habits': d['habit_logs']=[x for x in d['habit_logs'] if x['habit_id']!=rid]
            save(); st.rerun()
    st.download_button('JSONバックアップ',json.dumps(d,ensure_ascii=False,indent=2),'ideal.json','application/json')
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        for k in KEYS: z.writestr(k+'.csv',pd.DataFrame(d[k]).to_csv(index=False).encode('utf-8-sig'))
    st.download_button('CSV一括出力',buf.getvalue(),'ideal_csv.zip','application/zip')
    upload=st.file_uploader('JSON復元',type=['json']); confirm=st.checkbox('現在のデータを上書きする')
    if upload and confirm and st.button('復元実行'):
        try: d=validate(json.load(upload)); save(); st.rerun()
        except Exception as e: st.error(str(e))
