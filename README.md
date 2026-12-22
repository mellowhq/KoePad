# KoePad

マイクの声をリアルタイムで加工して、効果音も通話に流せる Windows 用ソフト。

## できること
- 声の高さ、電話・トランシーバー・ロボット風
- エコー、響き、ノイズ消し、声量アップ
- mp3 / mp4 などを効果音ボタンにして通話に流す
- 一時停止・効果音のショートカットキー
- テーマ（ダーク・ライト）、アクセントカラー、日本語・English の切り替え

## 使い方
1. [Releases](../../releases/latest) から `KoePad-Setup.exe` を入れる
2. 通話やゲームで使う場合は [VB-CABLE](https://vb-audio.com/Cable/) を入れて、Discordなどのマイクを `CABLE Output` にする（インストーラーで一緒に入れられます。VB-CABLE は VB-Audio 社のドネーションウェアです: www.vb-cable.com）
3. マイクを選んで「開始」を押す

試すだけなら行き先を「自分で試聴」にする（イヤホン必須）。

画面の部品に PySide6（Qt for Python、LGPLv3）を使っている。音声の読み込みには Qt に含まれる FFmpeg（LGPL）を使っている。
