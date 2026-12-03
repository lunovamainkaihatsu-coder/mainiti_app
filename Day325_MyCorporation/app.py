import streamlit as st
import pandas as pd
import json, uuid, math
from pathlib import Path
from datetime import date

st.set_page_config(page_title='自分株式会社', page_icon='🏢', layout='wide')
PATH=Path(__file__).parent/'data'/'company.json'
DEPTS=['研究開発部','事業開発部','営業・キャリア部','財務部','健康管理部','広報・渉外部','生活環境部','経営企画部']
SCHEMAS={
'assets': [('名称','text'),('分類',['知的','技術','金融','身体','関係','時間','経験','創造']),('自己評価','rating'),('現状・実績','area'),('強化方針','area')],
'swot':[('分類',['S 強み','W 弱み','O 機会','T 脅威','SO 戦略','WO 戦略','ST 戦略','WT 戦略']),('内容','area'),('行動戦略','area')],
'departments':[('名称','text'),('目標','area'),('課題','area'),('月間予算（円）','positive')],
'activities':[('日付','date'),('部門','dept'),('活動','text'),('自己評価','rating'),('メモ','area')],
'kpis':[('名称','text'),('部門','dept'),('期間',['月間','四半期','年間']),('期限','date'),('単位','text'),('方向',['増加','減少']),('開始値','number'),('目標値','number'),('実績値','number')],
'investments':[('日付','date'),('部門','dept'),('内容','text'),('時間（分）','positive'),('金額（円）','positive'),('成果・学び','area')],
'allocations':[('週の開始日','date'),('部門','dept'),('予定時間（時間）','positive'),('予定金額（円）','positive')],
'meetings':[('日付','date'),('今月の成果','area'),('経営上の課題','area'),('各部門の評価','area'),('投資の振り返り','area'),('経営判断','area'),('来月の経営方針','area')]
}
LABELS=dict(zip(SCHEMAS,['経営資源','SWOT','部門','活動','KPI','自己投資','週間配分','経営会議']))
def fresh():
    d={k:[] for k in SCHEMAS}; d['profile']={'会社名':'自分株式会社','設立日':str(date.today()),'経営理念':'','長期ビジョン':'','行動指針':'','今年度の経営方針':''}
    d['departments']=[{'id':uuid.uuid4().hex,'名称':n,'目標':'','課題':'','月間予算（円）':0} for n in DEPTS]; return d

def validate(d):
    if not isinstance(d,dict) or not isinstance(d.get('profile'),dict): raise ValueError('会社概要がありません')
    for k,v in fresh()['profile'].items():
        if not isinstance(d['profile'].get(k),str): raise ValueError('会社概要の形式が不正です')
    date.fromisoformat(d['profile']['設立日'])
    for k,fields in SCHEMAS.items():
        rows=d.get(k)
        if not isinstance(rows,list): raise ValueError(k+' の形式が不正です')
        ids=set()
        for r in rows:
            if not isinstance(r,dict) or not isinstance(r.get('id'),str) or r['id'] in ids: raise ValueError('IDが不正です')
            ids.add(r['id'])
            for name,typ in fields:
                v=r.get(name)
                if typ in ('number','positive','rating'):
                    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or (typ=='positive' and v<0) or (typ=='rating' and (v not in range(1,6))): raise ValueError(name+' の数値が不正です')
                elif not isinstance(v,str): raise ValueError(name+' の形式が不正です')
                elif typ=='date': date.fromisoformat(v)
                elif isinstance(typ,list) and v not in typ: raise ValueError(name+' の選択肢が不正です')
            if k=='kpis' and not valid_kpi(r): raise ValueError('KPIの方向と目標値が一致しません')
    return d

def valid_kpi(r): return r['目標値']>r['開始値'] if r['方向']=='増加' else r['目標値']<r['開始値']
def progress(r): return (r['実績値']-r['開始値'])/(r['目標値']-r['開始値'])*100

def save(d):
    validate(d); PATH.parent.mkdir(parents=True,exist_ok=True); tmp=PATH.with_suffix('.tmp'); tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8'); tmp.replace(PATH)

def load(): return validate(json.loads(PATH.read_text(encoding='utf-8'))) if PATH.exists() else fresh()

def main():
    try: d=load()
    except Exception as e: st.error(f'保存データを読み込めません: {e}'); st.stop()
    st.title('🏢 自分株式会社'); st.caption('人生のCEOは、自分自身だ。')
    tabs=st.tabs(['🏢 CEOルーム','💎 経営資源','🔍 SWOT分析','🏗️ 部門管理','🎯 KPI管理','💰 自己投資','📝 経営会議','📊 分析・管理'])
    def table(k,rows=None):
        rows=d[k] if rows is None else rows
        if rows: st.dataframe(pd.DataFrame(rows).drop(columns=['id'],errors='ignore'),hide_index=True,use_container_width=True)
        else: st.info('まだ記録がありません。')
    def editor(k, prefix, existing=None):
        r=existing or {}; values={}
        with st.form(prefix):
            for name,typ in SCHEMAS[k]:
                v=r.get(name); key=prefix+name
                if typ=='text': values[name]=st.text_input(name,value=v or '',key=key)
                elif typ=='area': values[name]=st.text_area(name,value=v or '',key=key)
                elif typ=='date': values[name]=str(st.date_input(name,value=date.fromisoformat(v) if v else date.today(),key=key))
                elif typ=='rating': values[name]=st.slider(name,1,5,int(v or 3),key=key)
                elif typ in ('number','positive'): values[name]=st.number_input(name,value=float(v or 0),min_value=0.0 if typ=='positive' else None,key=key)
                else:
                    opts=typ if isinstance(typ,list) else list(dict.fromkeys([x['名称'] for x in d['departments']]+([v] if v else []))) or ['未分類']
                    values[name]=st.selectbox(name,opts,index=opts.index(v) if v in opts else 0,key=key)
            if st.form_submit_button('保存'):
                if any(not values[n].strip() for n,t in SCHEMAS[k] if t=='text'): st.error('名称などの短い入力欄を記入してください。'); return
                if k=='kpis' and not valid_kpi(values): st.error('開始値と目標値を方向に合わせて設定してください。'); return
                if k=='departments' and any(x['名称']==values['名称'] and x['id']!=r.get('id') for x in d[k]): st.error('同名の部門があります。'); return
                if existing:
                    if k=='departments' and r['名称']!=values['名称']:
                        for group in ('activities','kpis','investments','allocations'):
                            for x in d[group]:
                                if x['部門']==r['名称']: x['部門']=values['名称']
                    existing.update(values)
                else: d[k].append(dict(values,id=uuid.uuid4().hex))
                save(d); st.rerun()
    def metrics():
        cols=st.columns(4); cols[0].metric('部門数',len(d['departments'])); cols[1].metric('達成KPI',f"{sum(progress(r)>=100 for r in d['kpis'])}/{len(d['kpis'])}"); cols[2].metric('自己投資時間',f"{sum(r['時間（分）'] for r in d['investments'])/60:.1f} 時間"); cols[3].metric('自己投資額',f"¥{sum(r['金額（円）'] for r in d['investments']):,.0f}")
    with tabs[0]:
        st.header(d['profile']['会社名']); metrics()
        with st.form('profile'):
            p={}
            for k,v in d['profile'].items(): p[k]=str(st.date_input(k,date.fromisoformat(v))) if k=='設立日' else st.text_input(k,v) if k=='会社名' else st.text_area(k,v)
            if st.form_submit_button('経営理念を保存'):
                if not p['会社名'].strip(): st.error('会社名を入力してください')
                else: d['profile']=p; save(d); st.rerun()
    with tabs[1]:
        st.header('経営資源の棚卸し'); editor('assets','newasset'); table('assets')
    with tabs[2]:
        st.header('SWOT・クロスSWOT'); editor('swot','newswot')
        for cat in SCHEMAS['swot'][0][1]:
            st.subheader(cat); table('swot',[r for r in d['swot'] if r['分類']==cat])
    with tabs[3]:
        st.header('部門管理'); editor('departments','newdept'); table('departments'); st.subheader('活動記録'); editor('activities','newactivity'); table('activities')
    with tabs[4]:
        st.header('KPI管理'); editor('kpis','newkpi'); period=st.selectbox('期間で絞り込み',['すべて','月間','四半期','年間'])
        for r in d['kpis']:
            if period!='すべて' and r['期間']!=period: continue
            p=progress(r); st.write(f"**{r['名称']}** ｜ {r['部門']} ｜ 期限 {r['期限']}"); st.progress(max(0.,min(1.,p/100)),text=f"{p:.1f}% ｜ {r['実績値']:g} / {r['目標値']:g} {r['単位']}")
    with tabs[5]:
        st.header('自己投資'); editor('investments','newinvest'); table('investments'); st.subheader('週間資源配分'); editor('allocations','newallocation'); table('allocations')
        if d['allocations']:
            df=pd.DataFrame(d['allocations']); week=st.selectbox('集計する週',sorted(df['週の開始日'].unique(),reverse=True)); subset=df[df['週の開始日']==week]; st.metric('予定時間合計',f"{subset['予定時間（時間）'].sum():g} 時間"); st.metric('予定金額合計',f"¥{subset['予定金額（円）'].sum():,.0f}")
    with tabs[6]:
        st.header('月次経営会議'); editor('meetings','newmeeting'); table('meetings')
    with tabs[7]:
        st.header('経営分析'); metrics()
        if d['investments']:
            df=pd.DataFrame(d['investments']); st.subheader('部門別投資時間（分）'); st.bar_chart(df.groupby('部門')['時間（分）'].sum()); st.subheader('部門別投資額（円）'); st.bar_chart(df.groupby('部門')['金額（円）'].sum())
        if d['activities']:
            df=pd.DataFrame(d['activities']); st.subheader('部門別自己評価推移'); st.line_chart(df.pivot_table(index='日付',columns='部門',values='自己評価',aggfunc='mean').sort_index())
        if d['kpis']: st.metric('KPI平均進捗（0〜100%に制限）',f"{sum(max(0,min(100,progress(r))) for r in d['kpis'])/len(d['kpis']):.1f}%")
        st.subheader('編集・削除'); k=st.selectbox('データ種類',list(SCHEMAS),format_func=lambda x:LABELS[x]); table(k)
        if d[k]:
            ids={r['id']:r for r in d[k]}; rid=st.selectbox('対象',list(ids),format_func=lambda i: ' / '.join(str(v)[:50] for n,v in ids[i].items() if n!='id')[:120]); r=ids[rid]; editor(k,'edit'+k+rid,r)
            confirm=st.checkbox('選択した記録を削除する',key='delete'+rid)
            if st.button('削除',disabled=not confirm):
                if k=='departments' and any(x['部門']==r['名称'] for group in ('activities','kpis','investments','allocations') for x in d[group]): st.error('関連記録がある部門は削除できません。')
                else: d[k].remove(r); save(d); st.rerun()
        st.download_button('選択データをCSV出力',pd.DataFrame(d[k]).to_csv(index=False).encode('utf-8-sig'),file_name=k+'.csv',mime='text/csv')
        st.download_button('JSONバックアップ',json.dumps(d,ensure_ascii=False,indent=2),file_name='company.json',mime='application/json')
        upload=st.file_uploader('JSON復元（現在のデータを置換）',type=['json']); ok=st.checkbox('現在のデータを上書きすることを確認')
        if st.button('復元',disabled=not(upload and ok)):
            try: save(validate(json.loads(upload.getvalue()))); st.success('復元しました'); st.rerun()
            except Exception as e: st.error(f'復元できません: {e}')
    st.caption('個人用のローカルアプリです。評価は人間としての価値を示すものではありません。')

if __name__=='__main__': main()
