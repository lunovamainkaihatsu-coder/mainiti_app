# 365日後の自分へ — Day324
Python 3.10以上。`pip install -r requirements.txt` の後、`streamlit run app.py`。
データは data/project365.json に保存。単一ユーザー向け。外部API不要。
開始日から365日分（開始日をDay1とする）を集計。365日後は最終記録日の翌日。
目標の進捗は最新測定値から計算し、減少目標にも対応。測定値は累計値の場合も手動入力。
手紙は画面上のみ開封制限。JSONやバックアップは暗号化されません。
