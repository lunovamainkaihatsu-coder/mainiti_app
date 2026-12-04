import json
from pathlib import Path
from datetime import date
from uuid import uuid4
import pandas as pd
import streamlit as st
import plotly.graph_objects as go

PATH = Path(__file__).parent / 'data' / 'challenges.json'
CATS = ['技術','仕事','人間関係','事業','身体','体験','創造','精神']
STATUS = ['挑戦予定','挑戦中','完了','再挑戦','保留','中止']
METRICS = ['不安度','期待度','自信度','次の挑戦への意欲']

def validate(data):
    if not isinstance(data, dict) or not all(isinstance(data.get(k), list) for k in ('challenges','discoveries')):
        raise ValueError('データ形式が不正です')
    ids = set()
    for c in data['challenges']:
        if not isinstance(c,dict) or not all(k in c for k in ('id','title','category','level','planned','reason','expected','status','before','after','completed')):
            raise ValueError('挑戦データに不足があります')
        if c['id'] in ids or c['category'] not in CATS or c['status'] not in STATUS or c['level'] not in range(1,6):
            raise ValueError('挑戦データが不正です')
        ids.add(c['id']); date.fromisoformat(c['planned'])
        if c['completed']: date.fromisoformat(c['completed'])
        for key in ('before','after'):
            if not isinstance(c[key],dict): raise ValueError('感情記録が不正です')
            if c[key] and any(not isinstance(c[key].get(m), (int,float)) or not 0 <= c[key][m] <= 100 for m in METRICS): raise ValueError('感情スコアが不正です')
    for d in data['discoveries']:
        if not isinstance(d,dict) or not all(k in d for k in ('id','challenge','title','kind','note','date')) or d['challenge'] not in ids: raise ValueError('発見データが不正です')
        date.fromisoformat(d['date'])
    return data

def save(data):
    validate(data)
    PATH.parent.mkdir(parents=True,exist_ok=True)
    tmp=PATH.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    tmp.replace(PATH)

def load():
    return validate(json.loads(PATH.read_text(encoding='utf-8'))) if PATH.exists() else {'challenges':[],'discoveries':[]}

def radar_values(rows, cutoff=None):
    return [max([c['level'] for c in rows if c['category']==cat and c['status']=='完了' and c['completed'] and (cutoff is None or c['completed']<=cutoff)] or [0]) for cat in CATS]

def main():
    st.set_page_config(page_title='まだ見ぬ自分に会いに行く',page_icon='🌌',layout='wide')
    st.title('🌌 まだ見ぬ自分に会いに行く')
    st.caption('Day326 | Beyond Myself — 小さな一歩から、未知の可能性へ。')
    try: data=load()
    except Exception as e:
        st.error(f'保存データを読み込めません。元ファイルは変更していません: {e}'); st.stop()
    rows=data['challenges']; discoveries=data['discoveries']; lookup={c['id']:c for c in rows}
    def commit():
        save(data); st.rerun()
    def pick(key):
        if not rows:
            st.info('まず未知の自分リストで挑戦を登録してください。'); return None
        return lookup[st.selectbox('挑戦を選択',list(lookup),format_func=lambda x:lookup[x]['title'],key=key)]
    done=[c for c in rows if c['status']=='完了']
    paired=[c for c in rows if c['before'] and c['after']]
    tabs=st.tabs(['🏠 ホーム','🚪 未知の自分リスト','🧠 挑戦前','⚔️ チャレンジ管理','📈 挑戦後','💎 自分発見図鑑','🌌 拡張マップ','📊 分析・管理'])
    with tabs[0]:
        for col,label,value in zip(st.columns(4),['登録数','完了数','発見数','経験分野'],[len(rows),len(done),len(discoveries),len({c['category'] for c in done})]): col.metric(label,value)
        st.subheader('次の小さな一歩')
        for c in sorted([c for c in rows if c['status'] in STATUS[:2]+['再挑戦']],key=lambda c:c['planned']):
            st.write(f"**{c['title']}** ｜ Lv.{c['level']} ｜ {c['planned']}")
            st.caption(c['before'].get('step','挑戦前の記録で最初の一歩を決めよう'))
        st.info('休止や中止も選択肢。難易度は自分の感覚で決めましょう。')
    with tabs[1]:
        st.subheader('挑戦の登録・編集')
        edit=st.selectbox('登録方法',['新規']+list(lookup),format_func=lambda x:'新規登録' if x=='新規' else lookup[x]['title'])
        c=lookup.get(edit,{})
        with st.form('challenge_'+edit):
            title=st.text_input('挑戦名',c.get('title','')); cat=st.selectbox('分野',CATS,index=CATS.index(c.get('category',CATS[0])))
            level=st.slider('難易度（1:小さな一歩〜5:大きな転機）',1,5,c.get('level',1))
            planned=st.date_input('予定日',date.fromisoformat(c.get('planned',date.today().isoformat())))
            reason=st.text_area('挑戦する理由',c.get('reason','')); expected=st.text_area('期待する変化',c.get('expected',''))
            if st.form_submit_button('保存'):
                if not title.strip(): st.error('挑戦名を入力してください')
                else:
                    fields=dict(title=title.strip(),category=cat,level=level,planned=planned.isoformat(),reason=reason,expected=expected)
                    if edit=='新規': rows.append(dict(id=uuid4().hex,status=STATUS[0],before={},after={},completed='',**fields))
                    else: c.update(fields)
                    commit()
        if rows: st.dataframe(pd.DataFrame(rows)[['title','category','level','planned','status']],hide_index=True)
    with tabs[2]:
        c=pick('before_pick')
        if c:
            b=c['before']
            with st.form('before_'+c['id']):
                scores={m:st.slider(m,0,100,int(b.get(m,50)),key='b'+m) for m in METRICS}
                fear=st.text_area('不安の原因・想像する失敗',b.get('fear','')); hope=st.text_area('期待する結果',b.get('hope','')); step=st.text_area('最初の小さな一歩',b.get('step',''))
                if st.form_submit_button('挑戦前を保存'):
                    c['before']=dict(scores,fear=fear,hope=hope,step=step,date=date.today().isoformat()); commit()
    with tabs[3]:
        c=pick('status_pick')
        if c:
            with st.form('status_'+c['id']):
                status=st.selectbox('進捗',STATUS,index=STATUS.index(c['status']))
                completed=st.date_input('完了日（完了時のみ使用）',date.fromisoformat(c['completed']) if c['completed'] else date.today())
                note=st.text_area('進捗・保留や中止の理由',c.get('progress_note',''))
                if st.form_submit_button('進捗を更新'):
                    c.update(status=status,completed=completed.isoformat() if status=='完了' else '',progress_note=note); commit()
        for status in STATUS:
            with st.expander(f'{status}（{sum(c["status"]==status for c in rows)}件）'):
                for c in rows:
                    if c['status']==status: st.write(f"Lv.{c['level']} | {c['title']}")
    with tabs[4]:
        c=pick('after_pick')
        if c:
            a=c['after']
            with st.form('after_'+c['id']):
                scores={m:st.slider(m,0,100,int(a.get(m,50)),key='a'+m) for m in METRICS}
                result=st.text_area('実際に起きたこと',a.get('result','')); lesson=st.text_area('学び・発見',a.get('lesson','')); next_step=st.text_area('次の一歩',a.get('next_step',''))
                satisfaction=st.slider('経験への満足度',0,100,int(a.get('satisfaction',50)))
                if st.form_submit_button('振り返りを保存'):
                    c['after']=dict(scores,result=result,lesson=lesson,next_step=next_step,satisfaction=satisfaction,date=date.today().isoformat()); commit()
            if c['before'] and a: st.bar_chart(pd.DataFrame({'挑戦前':[c['before'][m] for m in METRICS],'挑戦後':[a[m] for m in METRICS]},index=METRICS))
    with tabs[5]:
        c=pick('discovery_pick')
        if c:
            options=['新規']+[d['id'] for d in discoveries if d['challenge']==c['id']]; dl={d['id']:d for d in discoveries}
            choice=st.selectbox('発見の編集',options,format_func=lambda x:'新規' if x=='新規' else dl[x]['title']); d=dl.get(choice,{})
            kinds=['強み','能力','価値観','興味','苦手意識の変化','その他']
            with st.form('discovery_'+choice):
                title=st.text_input('発見した自分',d.get('title','')); kind=st.selectbox('種類',kinds,index=kinds.index(d.get('kind',kinds[0])) if d.get('kind',kinds[0]) in kinds else 0); note=st.text_area('具体的な気づき',d.get('note',''))
                if st.form_submit_button('発見を保存'):
                    if not title.strip(): st.error('発見名を入力してください')
                    else:
                        fields=dict(challenge=c['id'],title=title.strip(),kind=kind,note=note,date=date.today().isoformat())
                        if choice=='新規': discoveries.append(dict(id=uuid4().hex,**fields))
                        else: d.update(fields)
                        commit()
        for d in discoveries:
            with st.expander('💎 '+d['title']):
                st.caption(f"{d['kind']} | {lookup[d['challenge']]['title']} | {d['date']}"); st.write(d['note'])
    with tabs[6]:
        cutoff=st.date_input('比較する過去の日付',date.today().replace(day=1))
        fig=go.Figure()
        for label,values in [('過去',radar_values(rows,cutoff.isoformat())),('現在',radar_values(rows,date.today().isoformat()))]:
            fig.add_trace(go.Scatterpolar(r=values+values[:1],theta=CATS+CATS[:1],fill='toself',name=label))
        fig.update_layout(polar=dict(radialaxis=dict(visible=True,range=[0,5],dtick=1)))
        st.plotly_chart(fig,use_container_width=True); st.caption('完了した挑戦の最高難易度。能力や人間としての価値を測る指標ではありません。')
        if done:
            monthly=pd.Series([c['completed'][:7] for c in done if c['completed']],dtype=str).value_counts().sort_index()
            if not monthly.empty: st.bar_chart(monthly); st.line_chart(monthly.cumsum())
    with tabs[7]:
        st.subheader('挑戦分析')
        st.metric('平均不安度の減少（前後記録あり）',f"{sum(c['before']['不安度']-c['after']['不安度'] for c in paired)/len(paired):.1f} pt" if paired else '未記録')
        if rows:
            st.bar_chart(pd.Series([c['category'] for c in rows]).value_counts()); st.bar_chart(pd.Series([c['level'] for c in rows]).value_counts().sort_index())
        st.download_button('JSONバックアップ',json.dumps(data,ensure_ascii=False,indent=2),'challenges.json','application/json')
        for key in ('challenges','discoveries'):
            st.download_button(key+' CSV出力',pd.json_normalize(data[key]).to_csv(index=False).encode('utf-8-sig'),key+'.csv','text/csv',key='csv_'+key)
        upload=st.file_uploader('JSON復元（現在のデータを置換）',type=['json']); confirm=st.checkbox('バックアップを確認し、置換に同意する')
        if st.button('復元',disabled=not(upload and confirm)):
            try: save(validate(json.loads(upload.getvalue().decode('utf-8-sig')))); st.success('復元しました'); st.rerun()
            except Exception as e: st.error(str(e))
        c=pick('delete_pick')
        if c:
            confirm_delete=st.checkbox('関連する発見も含めて削除する',key='delete_confirm')
            if st.button('挑戦を削除',disabled=not confirm_delete):
                data['challenges']=[x for x in rows if x['id']!=c['id']]; data['discoveries']=[d for d in discoveries if d['challenge']!=c['id']]; commit()
        if discoveries:
            did=st.selectbox('削除する発見',[d['id'] for d in discoveries],format_func=lambda x:next(d['title'] for d in discoveries if d['id']==x)); dc=st.checkbox('発見の削除を確認')
            if st.button('発見を削除',disabled=not dc): data['discoveries']=[d for d in discoveries if d['id']!=did]; commit()

if __name__=='__main__': main()
