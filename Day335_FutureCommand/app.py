import json, uuid, io, zipfile, copy, os
from pathlib import Path
from datetime import date
import streamlit as st
import pandas as pd
import plotly.express as px

P=Path(__file__).parent/'data'/'future.json'
TODAY=date.today().isoformat()
AREAS=['仕事','事業','経済','身体','知識','人間関係','精神','生活']
RANKS=dict(zip(['E','D','C','B','A','S','SS'],[5,10,25,50,100,200,500]))
DAYS=['月','火','水','木','金','土','日']
TITLES={1:'未来の観測者',5:'未来への旅人',10:'時間の開拓者',20:'未来の設計者',30:'可能性の創造者',50:'未来の建築家',100:'未来の創造主'}
SCHEMA={
'future_profiles':{'name':'','year':2036,'age':45,'vision':''},
'future_goals':{'name':'','profile':'','area':'仕事','progress':0,'deadline':TODAY,'note':''},
'directives':{'name':'','goal':'','rank':'C','deadline':TODAY,'condition':'','progress':0,'reflection':''},
'missions':{'name':'','directive':'','area':'知識','xp':20,'repeat':'毎日','weekday':'月','start':TODAY,'active':True},
'letters':{'name':'','direction':'未来から現在','unlock':TODAY,'body':'','favorite':False},
'mission_logs':{'mission':'','date':TODAY,'xp':0,'area':'知識'},
'directive_logs':{'directive':'','date':TODAY,'xp':0},
'progress_logs':{'goal':'','date':TODAY,'progress':0}}

def empty(): return {**{k:[] for k in SCHEMA},'settings':{}}
def validate(d):
    if not isinstance(d,dict) or set(d)!=set(empty()) or not isinstance(d['settings'],dict): raise ValueError('データ構造が不正です')
    ids={}
    for k,fields in SCHEMA.items():
        if not isinstance(d[k],list): raise ValueError(k)
        ids[k]=set()
        for r in d[k]:
            if not isinstance(r,dict) or set(r)!=set(fields)|{'id'} or not isinstance(r['id'],str) or not r['id'] or r['id'] in ids[k]: raise ValueError(k+' ID/項目')
            ids[k].add(r['id'])
            for f,v in fields.items():
                if type(r[f]) is not type(v): raise ValueError(k+' '+f)
                if f in ('date','deadline','unlock','start'): date.fromisoformat(r[f])
                if f=='progress' and not 0<=r[f]<=100: raise ValueError('進捗')
                if f=='xp' and not 0<=r[f]<=10000: raise ValueError('XP')
                if f=='area' and r[f] not in AREAS: raise ValueError('分野')
                if f=='rank' and r[f] not in RANKS: raise ValueError('ランク')
                if f=='repeat' and r[f] not in ['毎日','曜日指定','単発']: raise ValueError('頻度')
                if f=='weekday' and r[f] not in DAYS: raise ValueError('曜日')
                if f=='direction' and r[f] not in ['未来から現在','現在から未来']: raise ValueError('方向')
                if f=='name' and not r[f].strip(): raise ValueError('名称')
    for k,f,target in [('future_goals','profile','future_profiles'),('directives','goal','future_goals'),('missions','directive','directives'),('mission_logs','mission','missions'),('directive_logs','directive','directives'),('progress_logs','goal','future_goals')]:
        for r in d[k]:
            if r[f] not in ids[target] and (r[f] or k.endswith('_logs')): raise ValueError('参照先がありません')
    for k,fs in [('mission_logs',['mission','date']),('directive_logs',['directive']),('progress_logs',['goal','date'])]:
        keys=[tuple(r[f] for f in fs) for r in d[k]]
        if len(keys)!=len(set(keys)): raise ValueError('重複記録')
    return d

def save(d):
    validate(d); P.parent.mkdir(exist_ok=True); tmp=P.with_suffix('.tmp'); tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8'); os.replace(tmp,P)
def add(d,k,r): d[k].append({'id':uuid.uuid4().hex,**r})
def due(m,day):
    return m['active'] and day>=m['start'] and (m['repeat']=='毎日' or m['repeat']=='単発' and day==m['start'] or m['repeat']=='曜日指定' and DAYS[date.fromisoformat(day).weekday()]==m['weekday'])
def xp(d): return sum(r['xp'] for k in ['mission_logs','directive_logs'] for r in d[k])
def complete(d,m,day):
    if due(m,day) and not any(r['mission']==m['id'] and r['date']==day for r in d['mission_logs']): add(d,'mission_logs',dict(mission=m['id'],date=day,xp=m['xp'],area=m['area']))
def main():
    st.set_page_config(page_title='未来の自分からの指令',page_icon='📡',layout='wide')
    st.title('📡 未来の自分からの指令'); st.caption('FUTURE TRANSMISSION / Day335 — 創作上の通信演出')
    try: d=validate(json.loads(P.read_text(encoding='utf-8'))) if P.exists() else empty()
    except Exception as e: st.error(f'保存データを読み込めません: {e}'); st.stop()
    def commit():
        try: save(d)
        except Exception as e: st.error(str(e)); st.stop()
        st.rerun()
    def ref(k): return {'':'未設定',**{r['id']:r['name'] for r in d[k]}}
    def editor(k,label):
        st.subheader(label); rows=d[k]; options={'':'新規登録',**{r['id']:r['name'] for r in rows if k!='letters' or r['unlock']<=TODAY}}
        rid=st.selectbox('対象',list(options),format_func=options.get,key=k+'select'); old=next((r for r in rows if r['id']==rid),None); base=old or SCHEMA[k]; out={}
        with st.form(k+rid):
            for f,v in SCHEMA[k].items():
                val=base[f]; title={'name':'名称','year':'未来の年','age':'年齢','vision':'理想の生活・価値観','profile':'未来プロフィール','area':'分野','progress':'進捗 %','deadline':'期限','note':'メモ','goal':'関連目標','rank':'ランク','condition':'達成条件','reflection':'振り返り','directive':'関連指令','xp':'報酬XP','repeat':'頻度','weekday':'曜日','start':'開始日','active':'有効','direction':'通信方向','unlock':'解放日','body':'本文','favorite':'お気に入り'}[f]
                choices={'profile':ref('future_profiles'),'goal':ref('future_goals'),'directive':ref('directives'),'area':AREAS,'rank':list(RANKS),'repeat':['毎日','曜日指定','単発'],'weekday':DAYS,'direction':['未来から現在','現在から未来']}.get(f)
                if choices is not None: out[f]=st.selectbox(title,list(choices),index=list(choices).index(val),format_func=choices.get if isinstance(choices,dict) else str)
                elif f in ['deadline','start','unlock']: out[f]=st.date_input(title,date.fromisoformat(val)).isoformat()
                elif isinstance(v,bool): out[f]=st.checkbox(title,val)
                elif isinstance(v,int): out[f]=int(st.number_input(title,min_value=0,max_value=100 if f=='progress' else 10000,value=val,step=1))
                elif f=='name': out[f]=st.text_input(title,val)
                else: out[f]=st.text_area(title,val)
            submitted=st.form_submit_button('保存')
        if submitted:
            if not out['name'].strip(): st.error('名称を入力してください'); return
            if old: old.update(out); item=old
            else: add(d,k,out); item=d[k][-1]
            if k=='future_goals':
                d['progress_logs']=[r for r in d['progress_logs'] if not(r['goal']==item['id'] and r['date']==TODAY)]; add(d,'progress_logs',dict(goal=item['id'],date=TODAY,progress=item['progress']))
            if k=='directives':
                logs=d['directive_logs']; exists=any(r['directive']==item['id'] for r in logs)
                if item['progress']==100 and not exists: add(d,'directive_logs',dict(directive=item['id'],date=TODAY,xp=RANKS[item['rank']]))
                elif item['progress']<100: d['directive_logs']=[r for r in logs if r['directive']!=item['id']]
            commit()
        if old and st.checkbox('削除を確認',key=k+'confirm') and st.button('削除',key=k+'delete'):
            d[k]=[r for r in rows if r['id']!=rid]; commit()
        visible=[{f:v for f,v in r.items() if f!='id' and not(k=='letters' and f=='body')} for r in rows]
        if visible: st.dataframe(pd.DataFrame(visible),hide_index=True)
    tabs=st.tabs(['🏠 司令室','🌌 未来の自分','📜 指令書','⚔️ ミッション','🔮 ステータス','👑 レベル','💌 時空通信','📊 分析・管理'])
    total=xp(d); level=total//100+1; today_m=[m for m in d['missions'] if due(m,TODAY)]; done={r['mission'] for r in d['mission_logs'] if r['date']==TODAY}
    with tabs[0]:
        st.info('● CONNECTION ESTABLISHED — 今日の小さな行動が未来につながる。休息も大切なミッションです。')
        a,b,c,e=st.columns(4); a.metric('レベル',level); b.metric('累計XP',total); c.metric('指令達成',len(d['directive_logs'])); e.metric('今日の達成',f'{sum(m["id"] in done for m in today_m)}/{len(today_m)}')
        for m in today_m: st.write(('✅ ' if m['id'] in done else '◻️ ')+m['name'])
    with tabs[1]: editor('future_profiles','未来プロフィール'); editor('future_goals','未来目標')
    with tabs[2]: editor('directives','未来からの指令書'); st.write(RANKS)
    with tabs[3]:
        editor('missions','ミッション設定'); day=st.date_input('実行日',date.today(),max_value=date.today()).isoformat()
        for m in d['missions']:
            log=next((r for r in d['mission_logs'] if r['mission']==m['id'] and r['date']==day),None)
            if due(m,day) or log:
                a,b=st.columns([3,1]); a.write(f'{m["name"]} / {m["xp"]} XP')
                if b.button('取り消す' if log else '達成',key='do'+m['id']+day):
                    if log: d['mission_logs'].remove(log)
                    else: complete(d,m,day)
                    commit()
        if d['mission_logs']: st.dataframe(pd.DataFrame(d['mission_logs']))
    with tabs[4]:
        profile=st.selectbox('プロフィールで絞り込み',['すべて',*ref('future_profiles')],format_func=lambda x:ref('future_profiles').get(x,x)); goals=[g for g in d['future_goals'] if profile=='すべて' or g['profile']==profile]; values=[(a,sum(g['progress'] for g in goals if g['area']==a)/len([g for g in goals if g['area']==a])) for a in AREAS if any(g['area']==a for g in goals)]
        if values:
            st.metric('設定済み分野の平均進捗',f'{sum(v for _,v in values)/len(values):.1f}%'); st.plotly_chart(px.line_polar(pd.DataFrame(values,columns=['分野','進捗']),r='進捗',theta='分野',line_close=True,range_r=[0,100]))
        st.caption('未設定: '+', '.join(a for a in AREAS if a not in dict(values))); st.caption('自己評価による進捗であり、未来の実現確率ではありません。')
    with tabs[5]:
        st.metric('未来構築レベル',level); st.subheader(TITLES[max(l for l in TITLES if l<=level)]); st.progress(total%100/100); st.write(f'次のレベルまで {100-total%100} XP')
        for l,t in TITLES.items(): st.write(f'{"🏆" if level>=l else "🔒"} Lv.{l} {t}')
    with tabs[6]:
        editor('letters','時空通信'); st.caption('封印は画面上の制限のみ。JSONには平文で保存されます。')
        for r in d['letters']:
            with st.expander(('🔒 ' if r['unlock']>TODAY else '💌 ')+r['name']):
                if r['unlock']>TODAY: st.write('解放日: '+r['unlock'])
                else: st.write(r['body'])
    with tabs[7]:
        logs=d['mission_logs']+d['directive_logs']
        if logs:
            df=pd.DataFrame(logs); daily=df.groupby('date',as_index=False)['xp'].sum(); daily['累計XP']=daily['xp'].cumsum(); st.plotly_chart(px.line(daily,x='date',y='累計XP')); st.plotly_chart(px.bar(df.assign(month=df.date.str[:7]).groupby('month',as_index=False).xp.sum(),x='month',y='xp'))
        if d['mission_logs']: st.plotly_chart(px.bar(pd.DataFrame(d['mission_logs']).groupby('area').size().reset_index(name='件数'),x='area',y='件数'))
        if d['progress_logs']: st.plotly_chart(px.line(pd.DataFrame(d['progress_logs']).assign(目標=lambda x:x.goal.map(ref('future_goals'))).sort_values('date'),x='date',y='progress',color='目標'))
        st.download_button('JSONバックアップ',json.dumps(d,ensure_ascii=False,indent=2),'future.json')
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
            for k in SCHEMA: z.writestr(k+'.csv',pd.DataFrame(d[k],columns=['id',*SCHEMA[k]]).to_csv(index=False).encode('utf-8-sig'))
        st.download_button('CSV一括出力（封印手紙も含む）',buf.getvalue(),'future_csv.zip')
        report='# 未来構築レポート\n'+f'\nLv.{level} / {total} XP\n'+'\n'.join(f'- {g["name"]}: {g["progress"]}%' for g in d['future_goals']); st.download_button('Markdownレポート',report,'report.md')
        upload=st.file_uploader('JSON復元',type='json'); confirm=st.checkbox('現在のデータを置き換える')
        if upload and confirm and st.button('復元する'):
            try: d=validate(json.loads(upload.getvalue())); commit()
            except Exception as e: st.error(str(e))
if __name__=='__main__': main()
