import json, os, uuid, tempfile
from pathlib import Path
from datetime import date
from collections import Counter
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title='人生の攻略本', page_icon='📖', layout='wide')
PATH=Path(__file__).parent/'data'/'guide.json'
CATS=['仕事','学習','お金','身体','精神','人間関係','挑戦','行動・習慣']
OUT=['成功','部分成功','効果なし']
SCHEMAS={
'experiences': [('title','タイトル','short'),('date','発生日','date'),('category','分類',CATS),('situation','状況','long'),('cause','原因','long'),('action','取った行動','long'),('result','結果','long'),('lesson','教訓','long'),('difficulty','難易度','rating')],
'strategies':[('title','攻略法名','short'),('date','登録日','date'),('category','分類',CATS),('problem','問題','long'),('method','攻略方法','long'),('steps','攻略手順','long'),('lesson','教訓','long'),('tags','タグ（カンマ区切り）','short'),('favorite','お気に入り','bool'),('experience_id','関連経験','experience')],
'personal_traits':[('title','特徴','short'),('category','種類',['強み','弱み','集中条件','動機','ストレス要因','回復方法','注意事項']),('detail','詳細','long'),('response','活用・対処方法','long')],
'avoid_actions':[('title','避けたい行動','short'),('category','分類',CATS),('situation','発生しやすい状況','long'),('impact','悪影響','long'),('alternative','代替行動','long')],
'verifications':[('strategy_id','攻略法','strategy'),('date','検証日','date'),('outcome','結果',OUT),('situation','状況・条件','long'),('note','結果の詳細・改善点','long')]}

def empty(): return {**{k:[] for k in SCHEMAS},'settings':{}}
def validate(d):
    if not isinstance(d,dict) or not isinstance(d.get('settings'),dict): raise ValueError('形式が不正です')
    for k,fields in SCHEMAS.items():
        rows=d.get(k)
        if not isinstance(rows,list): raise ValueError(k)
        ids=set()
        for r in rows:
            if not isinstance(r,dict) or not isinstance(r.get('id'),str) or not r['id'] or r['id'] in ids: raise ValueError('ID不正: '+k)
            ids.add(r['id'])
            for f,_,t in fields:
                v=r.get(f)
                if t=='bool': ok=type(v) is bool
                elif t=='rating': ok=type(v) is int and 1<=v<=5
                elif isinstance(t,list): ok=v in t
                else: ok=isinstance(v,str)
                if not ok: raise ValueError('項目不正: '+f)
                if t=='date': date.fromisoformat(v)
            if 'title' in r and not r['title'].strip(): raise ValueError('タイトルが空です')
    e={r['id'] for r in d['experiences']}; s={r['id'] for r in d['strategies']}
    if any(r['experience_id'] and r['experience_id'] not in e for r in d['strategies']) or any(r['strategy_id'] not in s for r in d['verifications']): raise ValueError('関連IDが不正です')
    return d

def save(d):
    validate(d); PATH.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=PATH.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f: json.dump(d,f,ensure_ascii=False,indent=2)
        os.replace(tmp,PATH)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def score(rows):
    n=len(rows); v=sum({'成功':1,'部分成功':.5,'効果なし':0}[r['outcome']] for r in rows)/n*100 if n else None
    return n,v,('未検証' if not n else '検証中' if n<5 else '有力な攻略法' if v>=80 else '状況に応じて有効' if v>=60 else '見直し候補')

try: d=validate(json.loads(PATH.read_text(encoding='utf-8'))) if PATH.exists() else empty()
except Exception as e: st.error(f'保存データを読み込めません。上書きを防止しました: {e}'); st.stop()

def stats(sid): return score([r for r in d['verifications'] if r['strategy_id']==sid])
def label(k,r): return r.get('title',r.get('date','')+' / '+r.get('outcome',''))
def editor(k):
    rows=d[k]; opts=['']+[r['id'] for r in rows]; names={r['id']:label(k,r) for r in rows}
    selected=st.selectbox('新規登録 / 編集',opts,format_func=lambda x:names.get(x,'新規登録'),key=k+'select')
    old=next((r for r in rows if r['id']==selected),{})
    if k=='verifications' and not d['strategies']: st.info('先に攻略法を登録してください。'); return
    with st.form(k+'form'+selected):
        r={}
        for f,l,t in SCHEMAS[k]:
            v=old.get(f)
            if isinstance(t,list): r[f]=st.selectbox(l,t,index=t.index(v) if v in t else 0)
            elif t=='date': r[f]=st.date_input(l,date.fromisoformat(v) if v else date.today(),min_value=date(1900,1,1),max_value=date(2200,12,31)).isoformat()
            elif t=='rating': r[f]=st.slider(l,1,5,v or 3)
            elif t=='bool': r[f]=st.checkbox(l,value=bool(v))
            elif t in ('experience','strategy'):
                source=d['experiences' if t=='experience' else 'strategies']; labels={x['id']:x['title'] for x in source}; choices=([''] if t=='experience' else [])+list(labels)
                r[f]=st.selectbox(l,choices,index=choices.index(v) if v in choices else 0,format_func=lambda x:labels.get(x,'関連なし'))
            elif t=='long': r[f]=st.text_area(l,v or '')
            else: r[f]=st.text_input(l,v or '')
        if st.form_submit_button('保存'):
            r['id']=selected or str(uuid.uuid4())
            try:
                d[k]=[x for x in rows if x['id']!=r['id']]+[r]; save(d); st.rerun()
            except ValueError as e: st.error(str(e))
    if selected:
        confirm=st.checkbox('削除を確認（関連検証は削除、関連経験は解除）',key=k+'confirm'+selected)
        if st.button('削除',key=k+'delete'+selected,disabled=not confirm):
            d[k]=[r for r in rows if r['id']!=selected]
            if k=='strategies': d['verifications']=[r for r in d['verifications'] if r['strategy_id']!=selected]
            if k=='experiences':
                for r in d['strategies']:
                    if r['experience_id']==selected:r['experience_id']=''
            save(d); st.rerun()
    if rows: st.dataframe(pd.DataFrame(rows).drop(columns=['id']),hide_index=True)

def guide():
    lines=['# 人生の攻略本','経験する。学ぶ。試す。改善する。']
    for i,c in enumerate(CATS,1):
        lines.append(f'\n## 第{i}章 {c}')
        for r in d['strategies']:
            if r['category']!=c: continue
            n,v,status=stats(r['id']); lines.extend([f"\n### {r['title']}",f'評価: {status} / {n}回 / '+(f'{v:.1f}%' if v is not None else '未検証')]+[f"**{l}**\n\n{r[f]}" for f,l in [('problem','問題'),('method','攻略方法'),('steps','手順'),('lesson','教訓'),('tags','タグ')]])
    for k,title in [('personal_traits','自分の取扱説明書'),('avoid_actions','NG行動図鑑')]:
        lines.append('\n## '+title)
        for r in d[k]: lines.extend(['\n### '+r['title']]+[f'{l}: {r[f]}' for f,l,t in SCHEMAS[k] if f!='title'])
    return '\n\n'.join(lines)

st.title('📖 人生の攻略本'); st.caption('経験するたび、攻略本は厚くなる。')
tabs=st.tabs(['🏠 ホーム','🗂️ 経験','⚔️ 攻略法','🧠 取扱説明書','🚧 NG行動','🔬 検証','📚 ライブラリ','📊 分析・管理'])
with tabs[0]:
    cols=st.columns(4)
    for col,l,v in zip(cols,['経験','攻略法','検証済み攻略法','弱み'],[len(d['experiences']),len(d['strategies']),sum(stats(r['id'])[0]>0 for r in d['strategies']),sum(r['category']=='弱み' for r in d['personal_traits'])]): col.metric(l,v)
    st.subheader('最近の攻略法')
    for r in sorted(d['strategies'],key=lambda r:r['date'],reverse=True)[:5]: st.write(r['title'], '｜',stats(r['id'])[2])
    if not d['strategies']: st.info('経験を登録し、最初の攻略法を作ってみよう！')
for tab,k in zip(tabs[1:6],SCHEMAS):
    with tab: editor(k)
with tabs[5]:
    st.subheader('攻略スコア'); st.caption('成功=1、部分成功=0.5、効果なし=0。5回未満は検証中。将来の成功確率ではありません。')
    for r in d['strategies']:
        n,v,status=stats(r['id']); st.write(r['title'],f'｜{status}｜{n}回');
        if v is not None: st.progress(v/100,text=f'{v:.1f}%')
with tabs[6]:
    q=st.text_input('キーワード・タグ検索'); cat=st.selectbox('章',['すべて']+CATS); fav=st.checkbox('お気に入りのみ'); order=st.selectbox('並び順',['登録日順','攻略スコア順'])
    rows=[r for r in d['strategies'] if (cat=='すべて' or r['category']==cat) and (not fav or r['favorite']) and q.casefold() in ' '.join(str(v) for v in r.values()).casefold()]
    rows.sort(key=lambda r:r['date'] if order=='登録日順' else (stats(r['id'])[1] if stats(r['id'])[1] is not None else -1),reverse=True)
    for r in rows:
        with st.expander(r['category']+' ｜ '+r['title']+' ｜ '+stats(r['id'])[2]):
            for f,l,t in SCHEMAS['strategies']:
                if f not in ('experience_id','favorite'): st.write(l+':',r[f])
    g=guide(); st.download_button('攻略本 Markdown',g,'life_guide.md'); st.download_button('攻略本 テキスト',g.replace('**','').replace('### ','').replace('## ','').replace('# ',''),'life_guide.txt')
with tabs[7]:
    if d['strategies']:
        df=pd.DataFrame(d['strategies']); counts=df['category'].value_counts().rename_axis('分類').reset_index(name='件数'); st.plotly_chart(px.bar(counts,x='分類',y='件数'),use_container_width=True)
        monthly=df.groupby(df['date'].str[:7]).size().sort_index().cumsum().rename('累計').reset_index(name='累計'); monthly.columns=['月','累計']; st.plotly_chart(px.line(monthly,x='月',y='累計',markers=True),use_container_width=True)
        counts=Counter(stats(r['id'])[2] for r in d['strategies']); st.plotly_chart(px.pie(names=list(counts),values=list(counts.values())),use_container_width=True)
    else: st.info('攻略法の登録後にグラフが表示されます。')
    st.download_button('JSONバックアップ',json.dumps(d,ensure_ascii=False,indent=2),'guide.json')
    for k in SCHEMAS: st.download_button(k+' CSV',pd.DataFrame(d[k]).to_csv(index=False).encode('utf-8-sig'),k+'.csv',key='csv'+k)
    upload=st.file_uploader('JSON復元',type=['json']); confirm=st.checkbox('現在のデータを置き換えることを確認')
    if st.button('復元',disabled=not(upload and confirm)):
        try: save(validate(json.loads(upload.getvalue().decode('utf-8-sig')))); st.rerun()
        except Exception as e: st.error(f'復元できません: {e}')
    st.caption('データはローカルに暗号化せず保存します。定期的にバックアップしてください。')
