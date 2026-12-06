import json, uuid
from pathlib import Path
from datetime import date
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import networkx as nx

PATH = Path(__file__).parent / 'data' / 'life.json'
KEYS = ['events','reviews','links','assets','seeds']
CATS = ['仕事','学習','挫折','出会い','挑戦','成功','気づき','転機','その他']
STATUS = ['未回収','探索中','一部回収','伏線回収','新たな伏線','保留']

def empty(): return {k: [] for k in KEYS}
def save(data):
    PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = PATH.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(PATH)
def validate(d):
    if not isinstance(d, dict) or set(d) != set(KEYS): raise ValueError('データ形式が異なります')
    required = {'events': {'title','when','category','status','detail','emotion','impact','tags','rating'}, 'reviews': {'event','day','rating','meaning','value'}, 'links': {'source','target','kind','note','certainty'}, 'assets': {'event','title','kind','current','future'}, 'seeds': {'title','day','review','action','hope','result','status'}}
    for k in KEYS:
        if not isinstance(d[k], list) or any(not isinstance(r,dict) or not required[k].union({'id'}).issubset(r) or not isinstance(r['id'],str) for r in d[k]): raise ValueError(k+' の形式が不正です')
        if len({r['id'] for r in d[k]}) != len(d[k]): raise ValueError('ID重複')
    ids={r['id'] for r in d['events']}
    for k in ['reviews','assets','links']:
        for r in d[k]:
            if any(r[f] not in ids for f in (['source','target'] if k=='links' else ['event'])): raise ValueError('関連する出来事がありません')
    for r in d['events']:
        if r['category'] not in CATS or r['status'] not in STATUS or not isinstance(r['rating'],int) or not -5<=r['rating']<=5: raise ValueError('出来事の値が不正です')
    for r in d['reviews']:
        if not isinstance(r['rating'],int) or not -5<=r['rating']<=5: raise ValueError('評価が不正です')
    return d

def load(): return validate(json.loads(PATH.read_text(encoding='utf-8'))) if PATH.exists() else empty()
def remove(d,k,i):
    d[k]=[r for r in d[k] if r['id']!=i]
    if k=='events':
        for t in ['reviews','assets']: d[t]=[r for r in d[t] if r['event']!=i]
        d['links']=[r for r in d['links'] if i not in (r['source'],r['target'])]

def main():
    st.set_page_config(page_title='人生の伏線回収',page_icon='🧩',layout='wide')
    st.title('🧩 人生の伏線回収')
    st.caption('あの日の経験が、今日の自分につながっている。Day327')
    try: d=load()
    except Exception as e: st.error(f'保存データを読み込めません: {e}'); st.stop()
    events={r['id']:r for r in d['events']}
    def name(i): return events.get(i,{}).get('title','不明')
    def commit(): save(d); st.rerun()
    def add(k,**fields): d[k].append(dict(id=uuid.uuid4().hex,**fields)); commit()
    def choose(k,label='編集対象'):
        return st.selectbox(label,['']+[r['id'] for r in d[k]],format_func=lambda i: next((r.get('title',r.get('day',r.get('kind',i)))+' / '+i[:6] for r in d[k] if r['id']==i),'新規登録'),key='choose_'+k)
    def event_select(label,key): return st.selectbox(label,list(events),format_func=lambda i:name(i)+' / '+i[:6],key=key)
    def table(k):
        if d[k]: st.dataframe(pd.DataFrame(d[k]).drop(columns='id'),use_container_width=True,hide_index=True)
        else: st.info('まだ記録がありません。')
    tabs=st.tabs(['🏠 ホーム','📖 人生の出来事','🕰️ 解釈の変化','🔗 伏線回収マップ','💎 財産図鑑','🌌 タイムライン','🌱 未来への伏線','📊 分析・管理'])
    with tabs[0]:
        for c,(label,v) in zip(st.columns(5), [('経験',len(events)),('伏線回収',sum(r['status']=='伏線回収' for r in events.values())),('つながり',len(d['links'])),('財産',len(d['assets'])),('未来の伏線',len(d['seeds']))]): c.metric(label,v)
        st.info('すべての経験に意味を見つける必要はありません。自分のペースで記録しましょう。')
        st.subheader('振り返り予定日を迎えた伏線')
        for r in d['seeds']:
            if r['review']<=date.today().isoformat() and r['status']!='振り返り済み': st.write(r['review'],r['title'])
    with tabs[1]:
        i=choose('events'); r=events.get(i,{})
        with st.form('event_'+i):
            title=st.text_input('出来事',r.get('title','')); when=st.text_input('発生時期（YYYY / YYYY-MM / YYYY-MM-DD）',r.get('when',date.today().isoformat()))
            cat=st.selectbox('分類',CATS,index=CATS.index(r.get('category',CATS[0]))); status=st.selectbox('状態',STATUS,index=STATUS.index(r.get('status',STATUS[0])))
            detail=st.text_area('詳細',r.get('detail','')); emotion=st.text_area('当時の感情',r.get('emotion','')); impact=st.slider('影響度',1,5,r.get('impact',3)); rating=st.slider('当時の評価',-5,5,r.get('rating',0)); tags=st.text_input('タグ（カンマ区切り）',r.get('tags',''))
            if st.form_submit_button('保存'):
                try:
                    import re
                    if not re.fullmatch(r'\d{4}(-\d{2}){0,2}',when): raise ValueError()
                    date.fromisoformat(when+('-01-01' if len(when)==4 else '-01' if len(when)==7 else ''))
                    if not title.strip(): raise ValueError()
                except ValueError: st.error('名称と正しい発生時期を入力してください。')
                else:
                    fields=dict(title=title,when=when,category=cat,status=status,detail=detail,emotion=emotion,impact=impact,rating=rating,tags=tags)
                    if i: r.update(fields); commit()
                    else: add('events',**fields)
        table('events')
    with tabs[2]:
        if events:
            e=event_select('出来事','review_event'); r=events[e]; st.write('当時の感情：',r['emotion']); st.metric('当時の評価',r['rating'])
            with st.form('review'):
                day=st.date_input('振り返り日'); rating=st.slider('現在の評価',-5,5,0); meaning=st.text_area('現在の解釈'); value=st.text_area('発見した価値')
                if st.form_submit_button('解釈を追加'): add('reviews',event=e,day=str(day),rating=rating,meaning=meaning,value=value)
            rows=sorted([x for x in d['reviews'] if x['event']==e],key=lambda x:x['day'])
            if rows:
                st.metric('最新評価',rows[-1]['rating'],rows[-1]['rating']-r['rating']); st.line_chart(pd.DataFrame(rows).set_index('day')['rating']); st.dataframe(pd.DataFrame(rows).drop(columns=['id','event']))
        else: st.info('先に出来事を登録してください。')
    with tabs[3]:
        if len(events)>=2:
            with st.form('link'):
                a=event_select('起点','source'); b=event_select('接続先','target'); kind=st.selectbox('関連タイプ',['きっかけ','知識の活用','能力の形成','価値観の変化','人との縁','経験の融合']); certainty=st.selectbox('確かさ',['仮説・可能性','偶然の一致','具体的な根拠あり']); note=st.text_area('つながりの説明・根拠')
                if st.form_submit_button('接続する'):
                    if a==b: st.error('異なる出来事を選択してください。')
                    else: add('links',source=a,target=b,kind=kind,note=note,certainty=certainty)
        if events:
            g=nx.DiGraph(); g.add_nodes_from(events); g.add_edges_from((r['source'],r['target']) for r in d['links']); pos=nx.spring_layout(g,seed=327); fig=go.Figure()
            for r in d['links']:
                a,b=pos[r['source']],pos[r['target']]; fig.add_annotation(x=b[0],y=b[1],ax=a[0],ay=a[1],xref='x',yref='y',axref='x',ayref='y',showarrow=True,arrowhead=2,arrowsize=1,opacity=.6,text='')
            fig.add_trace(go.Scatter(x=[pos[i][0] for i in events],y=[pos[i][1] for i in events],text=[name(i) for i in events],mode='markers+text',textposition='top center',marker=dict(size=16,color='#8b5cf6'))); fig.update_layout(showlegend=False,xaxis=dict(visible=False),yaxis=dict(visible=False),height=500); st.plotly_chart(fig,use_container_width=True)
        for r in d['links']: st.write(f"{name(r['source'])} → {name(r['target'])} | {r['kind']} | {r['certainty']}",r['note'])
    with tabs[4]:
        if events:
            with st.form('asset'):
                e=event_select('元になった経験','asset_event'); title=st.text_input('財産名'); kind=st.selectbox('種類',['知識','技術','精神力','人間関係','価値観','創造力','判断力','可能性']); current=st.text_area('現在の活用'); future=st.text_area('今後の活用')
                if st.form_submit_button('財産を登録'):
                    if title.strip(): add('assets',event=e,title=title,kind=kind,current=current,future=future)
                    else: st.error('財産名を入力してください。')
        for r in d['assets']:
            with st.expander(r['title']+'｜'+r['kind']): st.write('元の経験：',name(r['event'])); st.write('現在：',r['current']); st.write('未来：',r['future'])
    with tabs[5]:
        cats=st.multiselect('分類',CATS,default=CATS); statuses=st.multiselect('状態',STATUS,default=STATUS); year=st.text_input('年代・年の先頭一致（例：202）'); query=st.text_input('キーワード')
        for r in sorted(events.values(),key=lambda x:x['when']):
            if r['category'] in cats and r['status'] in statuses and r['when'].startswith(year) and query.casefold() in (r['title']+' '+r['detail']+' '+r['tags']).casefold():
                st.subheader(r['when']+'｜'+r['title']); st.caption(r['category']+' / '+r['status']); st.write(r['detail']); st.divider()
    with tabs[6]:
        i=choose('seeds'); r=next((x for x in d['seeds'] if x['id']==i),{})
        with st.form('seed_'+i):
            title=st.text_input('未来への伏線',r.get('title','')); day=st.date_input('開始日',date.fromisoformat(r.get('day',str(date.today())))); review=st.date_input('振り返り予定日',date.fromisoformat(r.get('review',str(date.today())))); action=st.text_area('具体的な行動',r.get('action','')); hope=st.text_area('期待する可能性',r.get('hope','')); result=st.text_area('実際の結果',r.get('result','')); options=['予定','実行中','振り返り済み','保留']; status=st.selectbox('状態',options,index=options.index(r.get('status','予定')))
            if st.form_submit_button('保存'):
                if not title.strip() or review<day: st.error('名称と日付を確認してください。')
                else:
                    fields=dict(title=title,day=str(day),review=str(review),action=action,hope=hope,result=result,status=status)
                    if i: r.update(fields); commit()
                    else: add('seeds',**fields)
        table('seeds')
    with tabs[7]:
        for k,col in [('events','status'),('events','category'),('assets','kind')]:
            if d[k]: st.bar_chart(pd.DataFrame(d[k])[col].value_counts())
        st.subheader('データ管理'); k=st.selectbox('対象データ',KEYS); table(k)
        st.download_button('CSV出力',pd.DataFrame(d[k]).to_csv(index=False).encode('utf-8-sig'),k+'.csv','text/csv'); st.download_button('JSONバックアップ',json.dumps(d,ensure_ascii=False,indent=2),'life_backup.json','application/json')
        if d[k]:
            i=st.selectbox('削除対象',[r['id'] for r in d[k]],format_func=lambda i:next(str(r.get('title',r.get('day',r.get('kind',''))))+' / '+i[:6] for r in d[k] if r['id']==i)); confirm=st.checkbox('削除を確認（出来事の削除は関連記録も削除）')
            if st.button('削除',disabled=not confirm): remove(d,k,i); commit()
        f=st.file_uploader('JSON復元（全データ置換）',type='json'); ok=st.checkbox('現在のデータを置き換えることに同意')
        if st.button('復元',disabled=not(f and ok)):
            try: restored=validate(json.loads(f.getvalue())); save(restored)
            except Exception as e: st.error(str(e))
            else: st.rerun()
        st.caption('ローカルJSONは暗号化されていません。バックアップは安全な場所に保管してください。')

if __name__=='__main__': main()
