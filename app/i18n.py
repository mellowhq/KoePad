"""画面の言葉。日本語をそのまま見出しにして、英語のときだけ置き換える"""
LANG = "ja"

EN = {
    "マイク": "Microphone", "機器を調べ直す": "Rescan devices", "行き先": "Send to",
    "通話・ゲーム": "Call / game", "自分で試聴": "Just listen", "開始": "Start", "停止": "Stop",
    "設定": "Settings", "戻る": "Back", "編集": "Edit",
    "ふつう": "Normal", "電話": "Phone", "トランシーバー": "Radio", "ロボット": "Robot",
    "エコー": "Echo", "カラオケ": "Karaoke", "ホール": "Hall", "やまびこ": "Canyon", "トンネル": "Tunnel",
    "大きさ": "Level", "間隔": "Delay", "くり返し": "Repeat", "{v}秒": "{v}s",
    "高さ": "Pitch", "響き": "Reverb", "ノイズ消し": "Denoise", "声量": "Boost", "{name}を使う": "Use {name}",
    "効果音": "Sounds", "音声ファイルを追加": "Add audio", "音量": "Volume", "全部止める": "Stop all",
    "通話に流すとき、自分のイヤホンでも聞く": "Also hear sounds in my headphones",
    "声の加工を一時停止": "Pause voice effects", "一時停止のキー": "Pause key",
    "効果音を止めるキー": "Stop-sounds key", "なし": "none", "自分用": "Monitor", "聞く機器": "Output",
    "イヤホンかヘッドホンで聞いてください。スピーカーだとハウリングします。": "Use headphones. Speakers will cause feedback.",
    "通話に流すには無料の「VB-CABLE」が必要です。入れて再起動してから、機器を調べ直してください。":
        "Calls need the free VB-CABLE. Install it, restart your PC, then rescan devices.",
    "Discordやゲームのマイクは「CABLE Output」にします。停止中は声が届きません。":
        "Choose \"CABLE Output\" as the mic in Discord or your game. No voice is sent while stopped.",
    "VB-CABLE の配布ページを開く": "Open the VB-CABLE download page",
    "音の機器を調べられませんでした: {error}": "Could not list audio devices: {error}",
    "調べ直せませんでした: {error}": "Rescan failed: {error}",
    "始められませんでした。別の機器を選ぶか、Windowsの設定でマイクを許可してください。（{error}）":
        "Could not start. Pick another device or allow microphone access in Windows settings. ({error})",
    "機器との接続が切れました。「機器を調べ直す」を押してください。": "Device disconnected. Press \"Rescan devices\".",
    "mp3やmp4をここにドラッグするか、\n「音声ファイルを追加」で選びます。": "Drag mp3 or mp4 files here,\nor press \"Add audio\".",
    "キーを割り当てる": "Assign a key", "名前を変える": "Rename", "一覧から外す（ファイルは残る）": "Remove (file is kept)",
    "ボタンの名前": "Button name", "音声ファイルを選ぶ": "Choose audio files", "音声・動画": "Audio / video",
    "効果音は「開始」を押してから流せます。": "Press Start before playing sounds.",
    "ファイルが見つかりません: {path}": "File not found: {path}", "読み込み中: {name}": "Loading: {name}",
    "読み込めませんでした: {reason}": "Could not load: {reason}",
    "音が入っていないファイルです": "This file has no audio", "読み込めない形式です": "Unsupported format",
    "使いたいキーを押してください（Escでやめる）": "Press the key you want (Esc to cancel)",
    "割り当てを外す": "Clear key", "F12はWindowsが使うので選べません": "F12 is reserved by Windows",
    "CtrlかAltと一緒に押すか、F1〜F11を押してください": "Use it with Ctrl or Alt, or press F1–F11",
    "このキーは使えません": "This key can't be used",
    "他のアプリが使っているため、効かないキーがあります。別のキーにしてください。":
        "Another app is using one of your keys. Please pick a different one.",
    "見た目": "Appearance", "テーマ": "Theme", "Windowsに合わせる": "Match Windows", "ダーク": "Dark", "ライト": "Light",
    "アクセントカラー": "Accent color", "自由に選ぶ": "Custom…", "言語": "Language", "自動": "Auto",
    "動作": "Behavior", "PCの起動と同時に開く": "Open when Windows starts",
    "インストールした版でだけ使えます": "Installed version only",
    "開いたらすぐ開始する": "Start processing on launch", "閉じてもタスクトレイに残す": "Keep in tray when closed",
    "いつも手前に表示する": "Always on top", "音の遅れ": "Audio delay", "速さ優先": "Low delay", "安定優先": "Stable",
    "音がブツブツ切れるときは安定優先にします": "Choose Stable if the sound crackles",
    "更新": "Updates", "開いたときに更新を確認する": "Check for updates on launch",
    "更新を確認": "Check now", "確認中": "Checking", "最新版です": "You're up to date",
    "確認できませんでした（もう一度押す）": "Check failed (press again)", "バージョン {v}": "Version {v}",
    "{v} に更新する": "Update to {v}", "設定を初期状態に戻す": "Reset settings",
    "効果音の一覧は残して、ほかの設定を戻します。よろしいですか？": "Reset all settings except your sound list?",
    "開く": "Open", "終了": "Quit", "タスクトレイで動いています。終了は右クリックから。": "Still running in the tray. Right-click to quit.",
    "更新しています": "Updating", "ダウンロード中 {v}%": "Downloading {v}%", "残り時間を計算中": "Estimating time left",
    "残り 約{n}秒": "About {n}s left", "インストールを始めます。終わると自動で開き直します。":
        "Installing. KoePad will reopen automatically.",
    "更新できませんでした。\n{error}": "Update failed.\n{error}",
    "ダウンロードしたファイルが壊れているか、中身が一致しない": "The downloaded file is damaged or doesn't match",
    "自動起動を変更できませんでした。\n{error}": "Could not change startup setting.\n{error}",
}


def resolve(choice, system_name):
    return choice if choice in ("ja", "en") else ("ja" if system_name.startswith("ja") else "en")


def t(text, **values):
    out = EN.get(text, text) if LANG == "en" else text
    return out.format(**values) if values else out
