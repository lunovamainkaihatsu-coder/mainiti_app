import json, uuid, io, zipfile
from pathlib import Path
from datetime import date, datetime
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title='自分の価値、いくらある？', page_icon='💎', layout='wide')
CATS=['知識','技術','経験','関係','信用','創造','身体','内面']
PATH=Path(__file__).parent/'data'/'assets.json'
# field: label, type, default/options
SCHEMAS={
'assets':{'title':('資産名','text',''),'category':('分類','select',CATS),'date':('取得日','date',None),'level':('習熟度','rating',5),'usage':('活用方法','area',''),'evidence':('具体的な根拠','area',''),'goal':('成長目標','area',''),'tags':('タグ','text','')},
'assessments':{'date':('評価日','date',None),**{c: (c+'資産','rating',5) for c in CATS},'note':('評価の根拠','area','')},
'investments':{'title':('投資内容','text',''),'date':('日付','date',None),'category':('分類','select',CATS),'hours':('時間（h）','number',0.0),'yen':('金額（円）','integer',0),'asset_ids':('関連資産','links',[]),'purpose':('目的','area',''),'result':('成果','area','')},
'value_logs':{'title':('成果・経験','text',''),'date':('日付','date',None),'asset_ids':('活用した資産','links',[]),'result':('生み出した価値','area',''),'feedback':('評価・感想','area','')},
'combinations':{'title':('組み合わせ名','text',''),'date':('日付','date',None),'asset_ids':('組み合わせる資産','links',[]),'value':('期待する価値','area',''),'audience':('対象者','text',''),'method':('実現方法','area',''),'missing':('追加で必要な資産','area',''),'result':('検証結果','area','')},
'growth_goals':{'title':('目標','text',''),'category':('分類','select',CATS),'asset_ids':('関連資産','links',[]),'date':('期限','date',None),'action':('具体的な行動','area',''),'priority':('優先度','select',['高','中','低']),'criteria':('達成条件','area',''),'progress':('進捗率','percent',0),'status':('状態','select',['計画中','進行中','達成','保留','見直し'])}}
LABELS=dict(zip(SCHEMAS,['資産','自己評価','自己投資','価値創造ログ','組み合わせ','成長目標']))
def empty(): return {**{k:[] for k in SCHEMAS},'settings':{}}
def validate(d):
    if not isinstance(d,dict) or set(d)!=set(empty()) or not isinstance(d['settings'],dict): raise ValueError('データ構造が不正です')
    ids=set()
    for k,schema in SCHEMAS.items():
        if not isinstance(d[k],list): raise ValueError(k)
        for r in d[k]:
            if not isinstance(r,dict) or not isinstance(r.get('id'),str) or not r['id'] or r['id'] in ids: raise ValueError('IDが不正です')
            ids.add(r['id'])
            for f,(_,t,opt) in schema.items():
                v=r[f]
                if t in ('text','area','date','select') and not isinstance(v,str): raise ValueError(f)
                if t=='date': date.fromisoformat(v)
                if t=='select' and v not in opt: raise ValueError(f)
                if t in ('rating','percent','integer') and (type(v)!=int or v<0 or (t=='rating' and v>10) or (t=='percent' and v>100)): raise ValueError(f)
                if t=='number' and (type(v) not in (int,float) or not 0<=v<=1e9): raise ValueError(f)
                if t=='links' and (not isinstance(v,list) or any(not isinstance(x,str) for x in v) or len(v)!=len(set(v))): raise ValueError(f)
            if 'title' in schema and not r['title'].strip(): raise ValueError('名称が空です')
    assets={r['id'] for r in d['assets']}
    for k in SCHEMAS:
        for r in d[k]:
            if not set(r.get('asset_ids',[]))<=assets: raise ValueError('関連資産が存在しません')
    return d

def save(d):
    validate(d); PATH.parent.mkdir(exist_ok=True)
    tmp=PATH.with_suffix('.tmp'); tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8'); tmp.replace(PATH)
def score(r): return sum(r[c] for c in CATS)/80*100

def main():
    try: d=validate(json.loads(PATH.read_text(encoding='utf-8'))) if PATH.exists() else empty()
    except Exception as e: st.error(f'保存データを読み込めません。元ファイルを保護するため停止します: {e}'); st.stop()
    names={r['id']:r['title'] for r in d['assets']}
    def label(r): return r.get('title',r.get('date',''))+' / '+r['id'][:8]
    def editor(k):
        schema=SCHEMAS[k]; rows=d[k]; st.subheader(LABELS[k]+'の登録・編集')
        query=st.text_input('検索',key=k+'search')
        matches=[r for r in rows if query.casefold() in json.dumps(r,ensure_ascii=False).casefold()]
        selected=st.selectbox('編集する記録',[None]+[r['id'] for r in matches],format_func=lambda x:'新規登録' if x is None else label(next(r for r in rows if r['id']==x)),key=k+'pick')
        old=next((r for r in rows if r['id']==selected),{})
        with st.form(k+str(selected)):
            new={}
            for f,(title,t,opt) in schema.items():
                v=old.get(f,opt); key=k+str(selected)+f
                if t=='text': new[f]=st.text_input(title,value=v,key=key)
                elif t=='area': new[f]=st.text_area(title,value=v,key=key)
                elif t=='date': new[f]=st.date_input(title,value=date.fromisoformat(v) if v else date.today(),key=key).isoformat()
                elif t=='select': new[f]=st.selectbox(title,opt,index=opt.index(v) if v in opt else 0,key=key)
                elif t in ('rating','percent'): new[f]=st.slider(title,0,10 if t=='rating' else 100,v,key=key)
                elif t=='links': new[f]=st.multiselect(title,list(names),default=v,format_func=lambda x:names[x],key=key)
                else: new[f]=st.number_input(title,min_value=0 if t=='integer' else 0.0,value=v,key=key)
            if st.form_submit_button('保存'):
                if 'title' in new and not new['title'].strip(): st.error('名称を入力してください')
                else:
                    new['id']=selected or str(uuid.uuid4()); new['created_at']=old.get('created_at',datetime.now().isoformat()); new['updated_at']=datetime.now().isoformat()
                    if selected: rows[rows.index(old)]=new
                    else: rows.append(new)
                    save(d); st.rerun()
        if selected:
            confirm=st.checkbox('削除を確認（関連記録は残します）',key=k+str(selected)+'confirm')
            if st.button('削除',disabled=not confirm,key=k+'delete'):
                rows.remove(old)
                if k=='assets':
                    for records in (d[x] for x in SCHEMAS):
                        for r in records:
                            if selected in r.get('asset_ids',[]): r['asset_ids'].remove(selected)
                save(d); st.rerun()
        if matches:
            st.dataframe(pd.DataFrame([{**{f:r[f] for f in schema if f!='asset_ids'},**({'関連資産':', '.join(names[x] for x in r['asset_ids'])} if 'asset_ids' in r else {})} for r in matches]),hide_index=True,use_container_width=True)
        else: st.info('該当する記録はありません。')
    st.title('💎 自分の価値、いくらある？')
    st.caption('Day331 | 自分という財産を育てよう。スコアは自己評価であり、人間の価値や市場価値ではありません。')
    tabs=st.tabs(['🏠 ホーム','💎 資産','🔮 資産評価','💰 自己投資','✨ 価値創造','🧪 組み合わせ','🌱 成長計画','📊 分析・管理'])
    assessments=sorted(d['assessments'],key=lambda r:(r['date'],r.get('updated_at','')))
    latest=assessments[-1] if assessments else None
    with tabs[0]:
        cols=st.columns(4)
        for col,title,value in zip(cols,['保有資産','自己評価スコア','累計投資時間','価値創造ログ'],[len(names),f'{score(latest):.1f}/100' if latest else '未評価',f"{sum(r['hours'] for r in d['investments']):.1f} h",len(d['value_logs'])]): col.metric(title,value)
        st.subheader('最近の資産')
        for r in sorted(d['assets'],key=lambda r:r['date'],reverse=True)[:5]: st.write(r['title']+' — '+r['category'])
        if not names: st.info('資産タブから最初の資産を登録しましょう。')
    with tabs[1]: editor('assets')
    with tabs[2]:
        editor('assessments')
        if latest:
            fig=go.Figure()
            for r in assessments[-2:]: fig.add_trace(go.Scatterpolar(r=[r[c] for c in CATS]+[r[CATS[0]]],theta=CATS+[CATS[0]],fill='toself',name=r['date']))
            fig.update_layout(polar=dict(radialaxis=dict(range=[0,10])),title='最新2回の評価比較'); st.plotly_chart(fig,use_container_width=True)
    with tabs[3]:
        editor('investments'); month=date.today().isoformat()[:7]; current=[r for r in d['investments'] if r['date'][:7]==month]
        a,b=st.columns(2); a.metric('今月の投資時間',f"{sum(r['hours'] for r in current):.1f} h"); b.metric('今月の投資額',f"¥{sum(r['yen'] for r in current):,}")
        if current:
            df=pd.DataFrame(current).groupby('category',as_index=False)[['hours','yen']].sum()
            for f,t in [('hours','時間'),('yen','金額')]:
                if df[f].sum()>0: st.plotly_chart(px.pie(df,names='category',values=f,title='今月の投資'+t),use_container_width=True)
    with tabs[4]: editor('value_logs')
    with tabs[5]: editor('combinations')
    with tabs[6]:
        editor('growth_goals')
        for r in d['growth_goals']:
            st.write(f"{r['title']} | {r['status']} | 期限 {r['date']}"); st.progress(r['progress']/100)
    with tabs[7]:
        if assessments:
            df=pd.DataFrame([{'日付':r['date'],'スコア':score(r)} for r in assessments]); st.plotly_chart(px.line(df,x='日付',y='スコア',markers=True,range_y=[0,100]),use_container_width=True)
        df=pd.DataFrame({'分類':CATS,'資産数':[sum(r['category']==c for r in d['assets']) for c in CATS]}); st.plotly_chart(px.bar(df,x='分類',y='資産数'),use_container_width=True)
        if d['investments']:
            df=pd.DataFrame(d['investments']); df['月']=df['date'].str[:7]; df=df.groupby('月',as_index=False)[['hours','yen']].sum()
            for f,t in [('hours','投資時間（h）'),('yen','投資額（円）')]: st.plotly_chart(px.bar(df,x='月',y=f,title=t),use_container_width=True)
        st.download_button('JSONバックアップ',json.dumps(d,ensure_ascii=False,indent=2),'assets.json','application/json')
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
            for k,schema in SCHEMAS.items(): z.writestr(k+'.csv',pd.DataFrame(d[k],columns=['id']+list(schema)).to_csv(index=False).encode('utf-8-sig'))
        st.download_button('CSV一括出力',buf.getvalue(),'assets_csv.zip','application/zip')
        report=['# 自分資産レポート','自己評価は人間の価値を測るものではありません。',f'最新スコア: {score(latest):.1f}/100' if latest else '未評価']
        for k,schema in SCHEMAS.items():
            report.append('## '+LABELS[k])
            for r in d[k]:
                report.append('### '+r.get('title',r.get('date','')))
                for f,(title,t,_) in schema.items(): report.append('- '+title+': '+(', '.join(names[x] for x in r[f]) if t=='links' else str(r[f])))
        st.download_button('Markdownレポート','\n\n'.join(report),'personal_assets.md','text/markdown')
        upload=st.file_uploader('JSON復元（現在のデータを置換）',type='json'); confirm=st.checkbox('現在のデータを上書きすることを確認')
        if st.button('復元',disabled=not(upload and confirm)):
            try: restored=validate(json.loads(upload.getvalue())); save(restored); st.rerun()
            except Exception as e: st.error(f'復元できません: {e}')

if __name__=='__main__': main()
