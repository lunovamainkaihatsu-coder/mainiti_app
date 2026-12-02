import streamlit as st
import pandas as pd
import json, uuid, math
from datetime import date, timedelta
from pathlib import Path

st.set_page_config(page_title='365日後の自分へ', page_icon='🔥', layout='wide')
PATH=Path(__file__).parent/'data'/'project365.json'
CATS=['学習・技術','身体・健康','仕事・キャリア','事業・開発','知識・教養','資産・経済','精神・人間性','家族・生活','休息','その他']
DEFAULT={'project':{'name':'人生を変える365日','start':'2026-12-01','pledge':'さらに高みへ。さらに上へ。','vision':'','reason':'','values':''},'goals':[],'actions':[],'measurements':[],'reflections':[],'letters':[]}
SCHEMA={'goals':{'id':str,'name':str,'category':str,'baseline':(int,float),'target':(int,float),'unit':str,'deadline':str,'condition':str},'actions':{'id':str,'date':str,'name':str,'category':str,'minutes':int,'achievement':int,'motivation':int,'health':int,'learned':str,'tomorrow':str},'measurements':{'id':str,'goal_id':str,'date':str,'value':(int,float)},'reflections':{'id':str,'day':int,'date':str,'results':str,'changes':str,'plan':str},'letters':{'id':str,'title':str,'body':str,'open_date':str}}
def validate(d):
    if not isinstance(d,dict) or set(d)!=set(DEFAULT): raise ValueError('データ構造が違います')
    if not isinstance(d['project'],dict) or any(not isinstance(d['project'].get(k),str) for k in DEFAULT['project']): raise ValueError('挑戦設定が不正です')
    date.fromisoformat(d['project']['start'])
    for key,fields in SCHEMA.items():
        if not isinstance(d[key],list): raise ValueError(key)
        ids=set()
        for r in d[key]:
            if not isinstance(r,dict) or any(not isinstance(r.get(k),t) for k,t in fields.items()): raise ValueError(key+' の項目が不正です')
            if r['id'] in ids: raise ValueError('ID重複')
            ids.add(r['id'])
            for k,v in r.items():
                if k in ('date','deadline','open_date'): date.fromisoformat(v)
                if isinstance(v,(int,float)) and not math.isfinite(v): raise ValueError('不正な数値')
            if key=='actions' and (r['minutes']<0 or any(not 1<=r[k]<=5 for k in ('achievement','motivation','health'))): raise ValueError('活動記録の範囲が不正です')
    if any(r['goal_id'] not in {g['id'] for g in d['goals']} for r in d['measurements']): raise ValueError('存在しない目標への測定値')
    return d

def save(d):
    validate(d); PATH.parent.mkdir(parents=True,exist_ok=True)
    tmp=PATH.with_suffix('.tmp'); tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8'); tmp.replace(PATH)
def load():
    return validate(json.loads(PATH.read_text(encoding='utf-8'))) if PATH.exists() else json.loads(json.dumps(DEFAULT))
def uid(): return uuid.uuid4().hex
try: d=load()
except Exception as e: st.error(f'保存データを読み込めません。元ファイルを保護するため停止します: {e}'); st.stop()
p=d['project']; start=date.fromisoformat(p['start']); today=date.today(); end=start+timedelta(days=364); anniversary=end+timedelta(days=1)
def in_period(r): return start.isoformat()<=r['date']<=end.isoformat()
actions=[r for r in d['actions'] if in_period(r)]
def commit(): save(d); st.rerun()
def current(g):
    rows=[r for r in d['measurements'] if r['goal_id']==g['id'] and in_period(r)]
    return sorted(rows,key=lambda r:r['date'])[-1]['value'] if rows else g['baseline']
def progress(g):
    a,b,c=g['baseline'],g['target'],current(g)
    return float(c==b) if a==b else max(0,min(1,(c-a)/(b-a)))
def choose(rows,label,key,field='name'):
    return st.selectbox(label,rows,format_func=lambda r:f"{r.get(field,'')} | {r.get('date','')} | {r['id'][:6]}",key=key) if rows else None
st.title('🔥 365日後の自分へ'); st.caption('Day324 · PROJECT 365')
tabs=st.tabs(['🏠 ホーム','🎯 年間目標','📝 毎日の記録','📅 カレンダー','📈 成長記録','🏁 振り返り','💌 未来への手紙','📊 分析・管理'])
with tabs[0]:
    st.header(p['name']); elapsed=max(0,min(365,(today-start).days+1)); st.progress(elapsed/365); st.caption(f'挑戦 {elapsed}/365日｜最終記録日 {end}｜365日後 {anniversary}')
    cols=st.columns(3); cols[0].metric('活動日数',len({r['date'] for r in actions})); cols[1].metric('活動時間',f"{sum(r['minutes'] for r in actions)/60:.1f} 時間"); cols[2].metric('達成目標',sum(progress(g)>=1 for g in d['goals']))
    st.write(p['pledge']); st.write(p['vision'])
    with st.form('project'):
        name=st.text_input('挑戦名',p['name']); s=st.date_input('開始日',start); pledge=st.text_area('決意',p['pledge']); vision=st.text_area('理想の自分',p['vision']); reason=st.text_area('変わりたい理由',p['reason']); values=st.text_area('価値観',p['values'])
        if st.form_submit_button('挑戦設定を保存'):
            if name.strip(): d['project']=dict(name=name,start=str(s),pledge=pledge,vision=vision,reason=reason,values=values); commit()
with tabs[1]:
    st.header('年間目標')
    with st.form('goal'):
        name=st.text_input('目標名'); cat=st.selectbox('分野',CATS); base=st.number_input('開始値',value=0.0); target=st.number_input('目標値',value=100.0); unit=st.text_input('単位'); deadline=st.date_input('期限',end); condition=st.text_area('達成条件')
        if st.form_submit_button('目標追加'):
            if name.strip(): d['goals'].append(dict(id=uid(),name=name,category=cat,baseline=base,target=target,unit=unit,deadline=str(deadline),condition=condition)); commit()
    for g in d['goals']:
        st.subheader(g['name']); st.progress(progress(g)); st.caption(f"{g['category']}｜{current(g)} / {g['target']} {g['unit']}｜期限 {g['deadline']}"); st.write(g['condition'])
with tabs[2]:
    st.header('毎日の行動'); st.caption('休息も記録できます。1日に複数の活動を登録できます。')
    with st.form('action'):
        day=st.date_input('日付',today); name=st.text_input('行動・習慣'); cat=st.selectbox('分野',CATS); mins=st.number_input('活動時間（分）',0,1440,30); achievement=st.slider('達成度',1,5,3); motivation=st.slider('モチベーション',1,5,3); health=st.slider('体調',1,5,3); learned=st.text_area('学んだこと・感想'); tomorrow=st.text_area('明日の目標')
        if st.form_submit_button('行動を保存'):
            if not name.strip(): st.error('行動名を入力してください')
            elif not start<=day<=min(today,end): st.error('挑戦期間内の過去または今日を選択してください')
            else: d['actions'].append(dict(id=uid(),date=str(day),name=name,category=cat,minutes=mins,achievement=achievement,motivation=motivation,health=health,learned=learned,tomorrow=tomorrow)); commit()
    if actions: st.dataframe(pd.DataFrame(actions).drop(columns='id'),hide_index=True)
with tabs[3]:
    st.header('365日の足跡'); totals={}
    for r in actions: totals[r['date']]=totals.get(r['date'],0)+r['minutes']
    active=set(totals); streak=0; cursor=min(today,end)
    while str(cursor) in active: streak+=1; cursor-=timedelta(days=1)
    st.metric('現在の連続記録日数',streak); st.metric('累計記録日数',len(active))
    cells=[]
    for i in range(365):
        dt=start+timedelta(days=i); m=totals.get(str(dt),0); color='#e5e7eb' if str(dt) not in active else '#86efac' if m<30 else '#22c55e' if m<90 else '#15803d'; cells.append(f'<rect x="{(i//7)*15+2}" y="{(i%7)*15+2}" width="12" height="12" rx="2" fill="{color}"><title>{dt}: {m}分</title></rect>')
    st.markdown('<svg viewBox="0 0 800 110" width="100%">'+''.join(cells)+'</svg>',unsafe_allow_html=True); st.caption('灰色：記録なし／緑：記録あり（濃いほど活動時間が多い）')
    selected=st.date_input('日別記録',today,key='calendar'); rows=[r for r in actions if r['date']==str(selected)]; st.dataframe(pd.DataFrame(rows),hide_index=True) if rows else st.info('記録なし')
with tabs[4]:
    st.header('成長記録'); g=choose(d['goals'],'測定する目標','measure_goal')
    if g:
        with st.form('measure'):
            dt=st.date_input('測定日',today); val=st.number_input(f"測定値 ({g['unit']})",value=float(current(g)))
            if st.form_submit_button('測定値を保存'):
                if start<=dt<=min(today,end): d['measurements'].append(dict(id=uid(),goal_id=g['id'],date=str(dt),value=val)); commit()
                else: st.error('挑戦期間内の日付を選択してください')
        rows=[{'date':str(start),'value':g['baseline']}]+[r for r in d['measurements'] if r['goal_id']==g['id'] and in_period(r)]; frame=pd.DataFrame(rows).sort_values('date',kind='stable'); st.line_chart(frame.groupby('date')['value'].last()); st.metric('開始からの変化',f"{current(g)-g['baseline']:+g} {g['unit']}")
    else: st.info('年間目標を先に登録してください。')
with tabs[5]:
    st.header('節目の振り返り')
    for n in [1,30,90,180,270,365]: st.write(f'DAY {n}｜{start+timedelta(days=n-1)}')
    with st.form('reflection'):
        n=st.selectbox('節目',[1,30,90,180,270,365]); results=st.text_area('成果'); changes=st.text_area('変化・改善点'); plan=st.text_area('次の計画')
        if st.form_submit_button('振り返り保存'): d['reflections'].append(dict(id=uid(),day=n,date=str(today),results=results,changes=changes,plan=plan)); commit()
    for r in reversed(d['reflections']):
        with st.expander(f"DAY {r['day']} | {r['date']}"): st.write(r['results'],r['changes'],r['plan'])
with tabs[6]:
    st.header('未来への手紙'); st.caption('開封制限は画面上のみです。JSONは暗号化されません。')
    with st.form('letter'):
        title=st.text_input('タイトル'); body=st.text_area('手紙'); opening=st.date_input('開封日',max(today,anniversary))
        if st.form_submit_button('手紙を保存'):
            if title.strip() and body.strip(): d['letters'].append(dict(id=uid(),title=title,body=body,open_date=str(opening))); commit()
    for r in d['letters']:
        with st.expander(f"{'🔒' if str(today)<r['open_date'] else '💌'} {r['title']} | {r['open_date']}"):
            if str(today)>=r['open_date']: st.write(r['body'])
            else: st.info('開封日までお待ちください。')
with tabs[7]:
    st.header('成長分析')
    if actions:
        df=pd.DataFrame(actions); st.bar_chart(df.groupby('category')['minutes'].sum()); daily=df.groupby('date').agg(minutes=('minutes','sum'),motivation=('motivation','mean')); st.line_chart(daily['motivation']); weekly=df.assign(week=pd.to_datetime(df['date']).dt.to_period('W').astype(str)); st.bar_chart(weekly.groupby('week')['minutes'].sum()); monthly=df.assign(month=df['date'].str[:7]); st.bar_chart(monthly.groupby('month')['minutes'].sum()); st.download_button('活動CSV',df.to_csv(index=False).encode('utf-8-sig'),'actions.csv')
    st.subheader('記録の編集・削除'); kind=st.selectbox('記録種類',list(SCHEMA)); rows=d[kind]; r=choose(rows,'対象','manage_'+kind,{'letters':'title','reflections':'day','measurements':'value'}.get(kind,'name'))
    if r:
        locked=kind=='letters' and str(today)<r['open_date']
        with st.form('edit_'+kind):
            edited=dict(r)
            if locked: st.info('未開封の手紙は編集できません。削除のみ可能です。')
            else:
                for k,t in SCHEMA[kind].items():
                    if k=='id': continue
                    v=r[k]
                    if k=='goal_id': edited[k]=v
                    elif k in ('date','deadline','open_date'): edited[k]=str(st.date_input(k,date.fromisoformat(v)))
                    elif k=='category': edited[k]=st.selectbox(k,CATS,index=CATS.index(v) if v in CATS else 0)
                    elif t==int: edited[k]=st.number_input(k,value=int(v))
                    elif t==(int,float): edited[k]=st.number_input(k,value=float(v))
                    else: edited[k]=st.text_area(k,v)
            if st.form_submit_button('変更保存',disabled=locked):
                try: rows[rows.index(r)]=edited; commit()
                except ValueError as e: st.error(str(e))
        confirm=st.checkbox('削除を確認（目標の場合は関連測定値も削除）',key='delete_'+kind)
        if st.button('削除',disabled=not confirm):
            d[kind]=[x for x in rows if x['id']!=r['id']]
            if kind=='goals': d['measurements']=[x for x in d['measurements'] if x['goal_id']!=r['id']]
            commit()
    st.subheader('バックアップ・復元'); st.download_button('JSONバックアップ（手紙本文を含む）',json.dumps(d,ensure_ascii=False,indent=2),'project365.json','application/json'); upload=st.file_uploader('JSON復元',type=['json']); confirmed=st.checkbox('現在のデータを上書きする')
    if st.button('復元',disabled=not(upload and confirmed)):
        try: save(validate(json.loads(upload.getvalue()))); st.rerun()
        except Exception as e: st.error(f'復元失敗: {e}')
