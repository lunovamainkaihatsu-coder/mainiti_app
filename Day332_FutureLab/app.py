import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import json, uuid, os, tempfile, zipfile, io
from pathlib import Path
from datetime import date

st.set_page_config(page_title='まだ世界にないもの',page_icon='🌌',layout='wide')
PATH=Path(__file__).parent/'data'/'research.json'
CATS=['AI・テクノロジー','心・孤独','教育','仕事','医療・健康','経済','環境','暮らし','人間関係','その他・未来']
STATUS=['ひらめき','構想中','調査中','仮説検証中','プロトタイプ開発中','テスト・改善中','公開・実用化','保留','中止・方向転換']
FACTORS=['独自性','社会的価値','必要性','技術的実現可能性','事業としての可能性']
# field: label, type, options/default
S={
'problems':[('title','課題名','text'),('category','分野','choice',CATS),('audience','対象者','text'),('frequency','発生頻度','scale'),('severity','深刻度','scale'),('current','現在の解決方法','area'),('facts','観察した事実','area'),('hypothesis','未解決の理由（推測）','area')],
'inventions':[('title','発明名','text'),('category','分野','choice',CATS),('problems','関連課題','multi','problems'),('concept','コンセプト','area'),('audience','対象ユーザー','area'),('value','提供価値','area'),('technologies','必要な技術','multi','technologies'),('revenue','収益化の仮説','area'),('competitors','既存サービス','area'),('url','参考URL','text'),('difference','差別化の仮説','area'),('research','調査状況','choice',['未調査','調査中','調査済み']),('status','ステータス','choice',STATUS)],
 'technologies':[('title','技術・知識名','text'),('notes','説明・参考資料','area')],
 'fusions':[('title','融合アイデア名','text'),('technologies','組み合わせる技術','multi','technologies'),('invention','関連発明','ref','inventions'),('concept','新しい発明の構想','area'),('notes','必要な追加技術・課題','area')],
 'assessments':[('invention','対象発明','ref','inventions'),('date','評価日','date')]+[(f,f,'scale') for f in FACTORS]+[('notes','評価の根拠','area')],
 'experiments':[('title','検証名','text'),('invention','対象発明','ref','inventions'),('hypothesis','仮説','area'),('start','開始日','date'),('end','終了予定日','date'),('method','検証方法','area'),('criteria','成功条件','area'),('budget','予算（円）','number'),('results','実際の結果','area'),('feedback','利用者の反応','area'),('learning','学んだこと','area'),('decision','判定','choice',['判断保留','支持された','部分的に支持された','支持されなかった']),('next','次の行動','area')],
 'prototypes':[('title','プロトタイプ名・バージョン','text'),('invention','対象発明','ref','inventions'),('scope','最小限の機能','area'),('deadline','期限','date'),('url','成果物URL','text'),('complete','完成確認','bool'),('notes','テスト・改善点','area')],
 'tasks':[('title','タスク名','text'),('prototype','対象プロトタイプ','ref','prototypes'),('deadline','期限','date'),('done','完了','bool'),('notes','メモ','area')]
}
LABELS=dict(zip(S,['社会課題','発明','技術','技術融合','評価','仮説検証','プロトタイプ','タスク']))
REQUIRED={'assessments':['invention'],'experiments':['invention'],'prototypes':['invention'],'tasks':['prototype']}
def empty(): return {**{k:[] for k in S},'settings':{}}
def validate(d):
    if not isinstance(d,dict) or set(d)!=set(empty()) or not isinstance(d['settings'],dict): raise ValueError('JSON構造が不正です')
    ids={}
    for k,fields in S.items():
        if not isinstance(d[k],list): raise ValueError(k)
        ids[k]=set()
        for r in d[k]:
            if not isinstance(r,dict) or not isinstance(r.get('id'),str) or r['id'] in ids[k]: raise ValueError('ID不正')
            ids[k].add(r['id']); date.fromisoformat(r['created'])
            for f,_,t,*opt in fields:
                v=r[f]
                if t in ('text','area','ref','date','choice') and not isinstance(v,str): raise ValueError(f)
                if t=='date': date.fromisoformat(v)
                if t=='choice' and v not in opt[0]: raise ValueError(f)
                if t=='scale' and (type(v)!=int or not 1<=v<=5): raise ValueError(f)
                if t=='number' and (type(v)!=int or v<0): raise ValueError(f)
                if t=='bool' and type(v)!=bool: raise ValueError(f)
                if t=='multi' and (not isinstance(v,list) or any(not isinstance(x,str) for x in v) or len(set(v))!=len(v)): raise ValueError(f)
            if 'title' in r and not r['title'].strip(): raise ValueError('名称必須')
            if k=='experiments' and r['start']>r['end']: raise ValueError('期間不正')
            if k=='fusions' and len(r['technologies'])<2: raise ValueError('技術は2件以上')
    for k,fields in S.items():
        for r in d[k]:
            for f,_,t,*opt in fields:
                if t=='ref' and ((r[f] and r[f] not in ids[opt[0]]) or (f in REQUIRED.get(k,[]) and not r[f])): raise ValueError('関連ID不正')
                if t=='multi' and not set(r[f])<=ids[opt[0]]: raise ValueError('関連ID不正')
    return d

def save(d):
    validate(d); PATH.parent.mkdir(parents=True,exist_ok=True)
    fd,p=tempfile.mkstemp(dir=PATH.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f: json.dump(d,f,ensure_ascii=False,indent=2)
        os.replace(p,PATH)
    finally:
        if os.path.exists(p): os.unlink(p)
try: d=validate(json.loads(PATH.read_text(encoding='utf-8'))) if PATH.exists() else empty()
except Exception as e: st.error(f'保存データを読み込めません: {e}'); st.stop()
def name(k,i): return next((r.get('title',i) for r in d[k] if r['id']==i),'未選択')
def label(k,r): return r.get('title',name('inventions',r.get('invention',''))+' / '+r.get('date',''))
def score(r): return sum(r[f] for f in FACTORS)*4
def latest():
    out={}
    for r in sorted(d['assessments'],key=lambda x:x['date']): out[r['invention']]=r
    return out
def progress(i):
    ts=[r for r in d['tasks'] if r['prototype']==i]; return sum(r['done'] for r in ts)/len(ts) if ts else 0

def editor(k):
    st.subheader(LABELS[k]); q=st.text_input('検索',key=k+'q'); rows=[r for r in d[k] if q.lower() in json.dumps(r,ensure_ascii=False).lower()]
    pick=st.selectbox('新規登録・編集',[None]+[r['id'] for r in rows],format_func=lambda i:'＋ 新規登録' if i is None else label(k,next(r for r in rows if r['id']==i)),key=k+'pick')
    old=next((r for r in rows if r['id']==pick),{}); prefix=k+str(pick)
    with st.form(prefix):
        r={}
        for f,l,t,*opt in S[k]:
            v=old.get(f); key=prefix+f
            if t=='text': r[f]=st.text_input(l,v or '',key=key)
            elif t=='area': r[f]=st.text_area(l,v or '',key=key)
            elif t=='choice': r[f]=st.selectbox(l,opt[0],index=opt[0].index(v) if v in opt[0] else 0,key=key)
            elif t=='scale': r[f]=st.slider(l,1,5,v or 3,key=key)
            elif t=='date': r[f]=st.date_input(l,date.fromisoformat(v) if v else date.today(),key=key).isoformat()
            elif t=='number': r[f]=st.number_input(l,min_value=0,value=v or 0,step=1,key=key)
            elif t=='bool': r[f]=st.checkbox(l,value=bool(v),key=key)
            elif t=='multi': r[f]=st.multiselect(l,[x['id'] for x in d[opt[0]]],default=v or [],format_func=lambda i,k2=opt[0]:name(k2,i),key=key)
            elif t=='ref':
                opts=['']+[x['id'] for x in d[opt[0]]]; r[f]=st.selectbox(l,opts,index=opts.index(v) if v in opts else 0,format_func=lambda i,k2=opt[0]:name(k2,i),key=key)
        if st.form_submit_button('保存'):
            r.update(id=pick or str(uuid.uuid4()),created=old.get('created',date.today().isoformat()))
            candidate=json.loads(json.dumps(d)); candidate[k]=[x for x in candidate[k] if x['id']!=pick]+[r]
            try: save(candidate)
            except Exception as e: st.error(f'保存できません: {e}')
            else: st.rerun()
    if pick and st.checkbox('削除を確認',key=prefix+'confirm') and st.button('削除',key=prefix+'delete'):
        candidate=json.loads(json.dumps(d)); candidate[k]=[x for x in candidate[k] if x['id']!=pick]
        try: save(candidate)
        except Exception: st.error('関連記録があるため削除できません。先に関連付けを解除するか関連記録を削除してください。')
        else: st.rerun()
    st.caption(f'{len(rows)} 件')
    for x in rows:
        with st.expander(label(k,x)):
            for f,l,t,*opt in S[k]:
                v=x[f]
                if t=='ref': v=name(opt[0],v)
                if t=='multi': v=' / '.join(name(opt[0],i) for i in v)
                st.write(l+':',v)

def ranking():
    rows=[{'発明':name('inventions',i),'スコア':score(r)} for i,r in latest().items()]
    if rows: st.plotly_chart(px.bar(pd.DataFrame(rows).sort_values('スコア'),x='スコア',y='発明',orientation='h',range_x=[0,100]),use_container_width=True)
    else: st.info('評価はまだありません')

st.title('🌌 まだ世界にないもの'); st.caption('FUTURE INVENTION LAB — まだない未来を、創り出せ。')
tabs=st.tabs(['🏠 ホーム','🌍 課題発見','💡 発明図鑑','🧬 技術融合','🔮 ポテンシャル','🔬 仮説検証','🚀 開発管理','📊 分析・管理'])
with tabs[0]:
    for c,(l,v) in zip(st.columns(4),[('発明',len(d['inventions'])),('社会課題',len(d['problems'])),('研究・検証中',sum(r['status'] in STATUS[2:6] for r in d['inventions'])),('試作品完成',sum(r['complete'] for r in d['prototypes']))]): c.metric(l,v)
    for r in d['prototypes']: st.write(r['title']); st.progress(progress(r['id']))
    ranking()
with tabs[1]: editor('problems')
with tabs[2]: editor('inventions')
with tabs[3]: editor('technologies'); editor('fusions')
with tabs[4]:
    st.caption('自己評価の参考指標。新規性・特許性・事業成功を保証しません。'); editor('assessments'); ranking()
    for i,r in latest().items():
        s=score(r); st.write(name('inventions',i),s,'点', '優先的に研究' if s>=80 else '小さな仮説検証' if s>=60 else '構想を深める' if s>=40 else '課題・仮説の見直し')
        fig=go.Figure(go.Scatterpolar(r=[r[f] for f in FACTORS]+[r[FACTORS[0]]],theta=FACTORS+[FACTORS[0]],fill='toself')); fig.update_layout(polar=dict(radialaxis=dict(range=[0,5]))); st.plotly_chart(fig,key='radar'+i)
        hist=[{'日付':x['date'],'スコア':score(x)} for x in d['assessments'] if x['invention']==i]; st.plotly_chart(px.line(pd.DataFrame(hist).sort_values('日付'),x='日付',y='スコア',markers=True,range_y=[0,100]),key='hist'+i)
    st.write('未評価:', '、'.join(r['title'] for r in d['inventions'] if r['id'] not in latest()) or 'なし')
with tabs[5]: editor('experiments')
with tabs[6]:
    editor('prototypes'); editor('tasks')
    for p in d['prototypes']:
        st.write(p['title']); st.progress(progress(p['id']))
        for t in d['tasks']:
            if t['prototype']==p['id']:
                checked=st.checkbox(t['title'],value=t['done'],key='quick'+t['id'])
                if checked!=t['done']: t['done']=checked; save(d); st.rerun()
with tabs[7]:
    for k,f in [('inventions','category'),('inventions','status'),('experiments','decision')]:
        if d[k]:
            counts=pd.Series([r[f] for r in d[k]]).value_counts().rename_axis(f).reset_index(name='件数'); st.plotly_chart(px.bar(counts,x=f,y='件数'),key='stats'+f)
    if d['inventions']:
        counts=pd.Series([r['created'][:7] for r in d['inventions']]).value_counts().sort_index().cumsum().rename_axis('月').reset_index(name='累計'); st.plotly_chart(px.line(counts,x='月',y='累計',markers=True))
    st.download_button('JSONバックアップ',json.dumps(d,ensure_ascii=False,indent=2),'research.json','application/json')
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        for k in S: z.writestr(k+'.csv',pd.DataFrame(d[k],columns=['id','created']+[f[0] for f in S[k]]).to_csv(index=False).encode('utf-8-sig'))
    st.download_button('CSV一括出力',buf.getvalue(),'research_csv.zip','application/zip')
    if d['inventions']:
        i=st.selectbox('企画書の対象',[r['id'] for r in d['inventions']],format_func=lambda i:name('inventions',i)); r=next(r for r in d['inventions'] if r['id']==i); md='# '+r['title']+'\n'
        for f,l,t,*opt in S['inventions']:
            v=r[f]; v='、'.join(name(opt[0],x) for x in v) if t=='multi' else v; md+=f'\n## {l}\n{v}\n'
        for k in ['assessments','experiments','prototypes']:
            for x in d[k]:
                if x['invention']==i: md+='\n## '+LABELS[k]+'\n'+ '\n'.join(f'- {l}: {x[f]}' for f,l,*_ in S[k] if f!='invention')+'\n'
        st.download_button('発明企画書 Markdown',md,'proposal.md','text/markdown')
    upload=st.file_uploader('JSON復元（現在のデータを置換）',type=['json']); confirm=st.checkbox('置換を確認')
    if st.button('復元',disabled=not(upload and confirm)):
        try: save(json.loads(upload.getvalue()))
        except Exception as e: st.error(f'復元失敗: {e}')
        else: st.rerun()
