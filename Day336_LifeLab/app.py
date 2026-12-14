import json, uuid, io, zipfile
from pathlib import Path
from datetime import date
import pandas as pd
import streamlit as st
import plotly.express as px

st.set_page_config(page_title='人生の研究開発部', page_icon='🔬', layout='wide')
PATH = Path(__file__).parent / 'data' / 'research.json'
SCHEMA = {
 'themes': [('title','研究テーマ','text'),('category','分野',['学習','仕事','事業','生活','運動','人間関係','その他']),('question','疑問・背景','area')],
 'hypotheses': [('title','仮説名','text'),('theme','研究テーマ','@themes'),('claim','仮説','area'),('criterion','検証条件','area')],
 'experiments': [('title','実験名','text'),('hypothesis','仮説','@hypotheses'),('start','開始日','date'),('end','終了日','date'),('method','実験方法','area'),('metric','測定指標・単位','text'),('status','状態',['計画中','実施中','完了','中止'])],
 'observations': [('title','記録名','text'),('experiment','実験','@experiments'),('day','観察日','date'),('phase','測定区分',['実験前','実験中','実験後']),('value','測定値','number'),('note','観察・気づき','area')],
 'results': [('title','考察名','text'),('experiment','実験','@experiments'),('verdict','判定',['支持された','部分的に支持された','支持されなかった','判断保留']),('analysis','考察・交絡要因','area'),('next','次の検証','area')],
 'knowledge': [('title','発見・知見','text'),('result','関連考察','@results'),('lesson','自分に合った方法','area'),('limits','適用条件・注意点','area'),('action','次の行動','area')]
}
def empty(): return {k:[] for k in SCHEMA}
def validate(d):
 if not isinstance(d,dict) or set(d)!=set(SCHEMA): raise ValueError('データ構造が異なります')
 ids={}
 for k,fields in SCHEMA.items():
  if not isinstance(d[k],list): raise ValueError('一覧形式が不正です')
  ids[k]=set()
  for r in d[k]:
   if not isinstance(r,dict) or not isinstance(r.get('id'),str) or r['id'] in ids[k]: raise ValueError('IDが不正または重複しています')
   ids[k].add(r['id'])
   for f,_,t in fields:
    v=r.get(f)
    if t=='number':
     import math
     if type(v) not in (int,float) or not math.isfinite(v): raise ValueError('測定値が不正です')
    elif not isinstance(v,str): raise ValueError('文字列が必要です')
    elif isinstance(t,list) and v not in t: raise ValueError('選択値が不正です')
    elif t=='date': date.fromisoformat(v)
   if not r['title'].strip(): raise ValueError('名前が空です')
   if k=='experiments' and r['start']>r['end']: raise ValueError('終了日は開始日以降にしてください')
 for k,fields in SCHEMA.items():
  for r in d[k]:
   for f,_,t in fields:
    if isinstance(t,str) and t.startswith('@') and r[f] not in ids[t[1:]]: raise ValueError('関連データが存在しません')
 return d

def save(d):
 validate(d); PATH.parent.mkdir(parents=True,exist_ok=True)
 tmp=PATH.with_suffix('.tmp'); tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8'); tmp.replace(PATH)

def label(k,id): return next((r['title'] for r in data[k] if r['id']==id),id)
try: data=validate(json.loads(PATH.read_text(encoding='utf-8'))) if PATH.exists() else empty()
except Exception as e: st.error(f'保存データを読み込めません: {e}'); st.stop()

def table(k, rows=None):
 rows=data[k] if rows is None else rows
 out=[]
 for r in rows:
  out.append({l:label(t[1:],r[f]) if isinstance(t,str) and t.startswith('@') else r[f] for f,l,t in SCHEMA[k]})
 if out: st.dataframe(pd.DataFrame(out),hide_index=True,use_container_width=True)
 else: st.info('まだ記録がありません。')

def editor(k):
 fields=SCHEMA[k]
 for f,l,t in fields:
  if isinstance(t,str) and t.startswith('@') and not data[t[1:]]:
   st.info(f'先に「{l}」を登録してください。'); return
 choice=st.selectbox('編集対象（新規登録も可能）',[None]+[r['id'] for r in data[k]],format_func=lambda x: '新規登録' if x is None else label(k,x),key=k+'choice')
 old=next((r for r in data[k] if r['id']==choice),{})
 with st.form(k+str(choice)):
  r={'id':choice or uuid.uuid4().hex}
  for f,l,t in fields:
   v=old.get(f)
   if isinstance(t,list): r[f]=st.selectbox(l,t,index=t.index(v) if v in t else 0)
   elif t.startswith('@'):
    target=t[1:]; opts=[x['id'] for x in data[target]]; r[f]=st.selectbox(l,opts,index=opts.index(v) if v in opts else 0,format_func=lambda x,target=target:label(target,x))
   elif t=='date': r[f]=st.date_input(l,date.fromisoformat(v) if v else date.today()).isoformat()
   elif t=='number': r[f]=st.number_input(l,value=float(v or 0))
   elif t=='area': r[f]=st.text_area(l,v or '')
   else: r[f]=st.text_input(l,v or '')
  if st.form_submit_button('保存'):
   candidate={**data,k:[x for x in data[k] if x['id']!=choice]+[r]}
   try: save(candidate)
   except Exception as e: st.error(str(e))
   else: st.rerun()
 if choice and st.checkbox('削除を確認',key=k+'confirm') and st.button('削除',key=k+'delete'):
  try: save({**data,k:[x for x in data[k] if x['id']!=choice]})
  except Exception as e: st.error(f'削除できません: {e}')
  else: st.rerun()
 table(k)

st.title('🔬 人生の研究開発部')
st.caption('LIFE R&D LAB — 仮説を立て、小さく試し、学びを蓄積する。')
tabs=st.tabs(['🏠 研究司令室','💡 研究テーマ','🧠 仮説研究室','🧪 実験管理','📝 観察記録','📊 結果分析','📚 人生研究図鑑','⚙️ データ管理'])
with tabs[0]:
 for c,(k,n) in zip(st.columns(4),[('themes','研究テーマ'),('experiments','実験'),('observations','観察'),('knowledge','知見')]): c.metric(n,len(data[k]))
 st.subheader('進行中の実験'); table('experiments',[r for r in data['experiments'] if r['status']=='実施中'])
 st.info('小さく安全に試しましょう。個人の観察結果は因果関係や一般的な効果を証明するものではありません。')
for i,k in [(1,'themes'),(2,'hypotheses'),(3,'experiments'),(4,'observations'),(6,'knowledge')]:
 with tabs[i]: editor(k)
with tabs[5]:
 if data['experiments']:
  eid=st.selectbox('分析対象',[r['id'] for r in data['experiments']],format_func=lambda x:label('experiments',x),key='analysis')
  exp=next(r for r in data['experiments'] if r['id']==eid); st.caption('測定指標: '+exp['metric'])
  obs=[r for r in data['observations'] if r['experiment']==eid]
  if obs:
   df=pd.DataFrame(obs).sort_values('day'); st.plotly_chart(px.scatter(df,x='day',y='value',color='phase',hover_data=['title']),use_container_width=True)
   means=df.groupby('phase')['value'].agg(['mean','count']); st.dataframe(means)
   if {'実験前','実験後'}.issubset(means.index): st.metric('前後の平均値の差',round(means.loc['実験後','mean']-means.loc['実験前','mean'],3))
  else: st.info('観察記録を追加すると分析できます。')
 st.caption('平均値の差は記述統計です。測定条件や他の要因も考察してください。')
 editor('results')
with tabs[7]:
 st.download_button('JSONバックアップ',json.dumps(data,ensure_ascii=False,indent=2),'research.json','application/json')
 buf=io.BytesIO()
 with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
  for k in SCHEMA: z.writestr(k+'.csv',pd.DataFrame(data[k],columns=['id']+[f for f,_,_ in SCHEMA[k]]).to_csv(index=False).encode('utf-8-sig'))
 st.download_button('CSV一括出力',buf.getvalue(),'research_csv.zip','application/zip')
 report=['# 人生研究レポート']
 for k,fields in SCHEMA.items():
  report.append('## '+k)
  for r in data[k]:
   report.append('### '+r['title'])
   for f,l,t in fields: report.append(f'- {l}: '+str(label(t[1:],r[f]) if isinstance(t,str) and t.startswith('@') else r[f]))
 st.download_button('Markdownレポート','\n\n'.join(report),'research.md','text/markdown')
 uploaded=st.file_uploader('JSON復元（現在のデータを置換）',type=['json'])
 if uploaded and st.checkbox('バックアップを取得し、置換に同意する') and st.button('復元'):
  try: save(validate(json.loads(uploaded.getvalue())))
  except Exception as e: st.error(str(e))
  else: st.rerun()
 st.caption('ローカル平文保存。単一利用者向けです。')
